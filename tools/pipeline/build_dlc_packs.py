#!/usr/bin/env python3
"""Asset-Only Modular .pck DLC Pack Builder & Validator for Bus Simulator Viet Nam.

Implements ADR-0002 / ADR-0007 / Contract 5 (docs/studio/contracts/dlc_store.md):
- Scans assets/packs/<pack_id>/ or an explicit --pack-dir directory.
- Enforces the Asset-Only DLC Gate (zero code/shader/binary extensions).
- Enforces the < 1,932,735,283 byte (1.8 GiB) hard pack size cap.
- Builds deterministic Godot 4.7.2 .pck v2 binary archives (GDPC magic, aligned
  directory table, per-entry MD5, 32-byte aligned payloads) using Python stdlib
  only, or invokes guarded Godot PCKPacker via --use-godot.
- Computes 1 MiB chunked SHA-256 digests and exact byte sizes.
- Supports --dry-run, --validate-only, --verify-pck, and atomic --update-manifest.
"""

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_PACKS_ROOT = os.path.join(REPO_ROOT, "assets", "packs")
DEFAULT_MANIFEST_PATH = os.path.join(REPO_ROOT, "dlc_manifest.json")
DEFAULT_OUT_DIR = os.path.join(REPO_ROOT, "dist", "dlc")
GUARDED_GODOT_PS1 = os.path.join(REPO_ROOT, "tools", "ci", "run_godot_guarded.ps1")

PCK_MAGIC = b"GDPC"
PCK_FORMAT_VERSION = 2
SUPPORTED_PCK_VERSIONS = (2, 3, 4)
PCK_FLAG_DIR_ENCRYPTED = 1 << 0
PCK_FLAG_REL_FILEBASE = 1 << 1
ENGINE_MAJOR = 4
ENGINE_MINOR = 7
ENGINE_PATCH = 2
PCK_ALIGNMENT = 32

MAX_PACK_BYTES = 1932735283  # 1.8 GiB hard cap (strictly < MAX_PACK_BYTES)
STREAM_CHUNK_BYTES = 65536   # 64 KiB
HASH_CHUNK_BYTES = 1048576   # 1 MiB

FORBIDDEN_DLC_EXTS = (
    ".gd", ".gdc", ".gde", ".gdshader", ".gdextension", ".cs",
    ".dylib", ".so", ".dll", ".exe", ".py", ".sh", ".ps1",
)
SKIP_FILENAMES = {".gdignore", ".gitkeep", ".ds_store", "thumbs.db"}
SKIP_DIRS = {".git", ".godot", "__pycache__"}
RESERVED_MOUNT_PREFIXES = ("core/", "gameplay/", "world/", "ui/", "scenes/", "shaders/")
VALID_KINDS = ("route", "fleet", "media")

PC_ONLY_CTEX_EXTS = (".s3tc.ctex", ".bptc.ctex")
RAW_TEX_EXTS = (".jpg", ".jpeg", ".png")
ROUTE_PCK_BUILDER_RES = "res://tools/pipeline/build_rt01_dlc_pck.gd"
VALID_MODES = ("mobile", "desktop-qa")

PACK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
ROUTE_PREFIX_RE = re.compile(r"(?:^|_)(rt\d+)(?:_|$)", re.IGNORECASE)

DEFAULT_ORIGIN_SLUG = "Nguyen-Thong-Dev/BusSimulatorVietNam"
PROJECT_VERSION_RE = re.compile(r'^config/version="([^"]+)"')
GITHUB_REMOTE_URL_RE = re.compile(
    r"^(?:https?://(?:www\.)?github\.com/|ssh://git@github\.com/|git@github\.com:)([^/\s]+)/([^/\s]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)
GITHUB_RELEASE_URL_RE = re.compile(
    r"^https?://(?:www\.)?github\.com/([^/\s]+)/([^/\s]+)/(.*)$",
    re.IGNORECASE,
)
GITHUB_RELEASE_TAG_RE = re.compile(r"^releases/download/v([^/\s]+)/", re.IGNORECASE)


def _read_project_version_opt(repo_root: str = REPO_ROOT) -> str:
    """Return config/version from project.godot, or empty string if absent."""
    pg_path = os.path.join(repo_root, "project.godot")
    if not os.path.isfile(pg_path):
        return ""
    try:
        with open(pg_path, "r", encoding="utf-8") as f:
            for raw_line in f:
                m = PROJECT_VERSION_RE.match(raw_line.strip())
                if m:
                    return m.group(1).strip()
    except OSError:
        return ""
    return ""


def read_project_version(repo_root: str = REPO_ROOT) -> str:
    """Parse config/version from project.godot (fallback '0.1.0' only if missing)."""
    return _read_project_version_opt(repo_root) or "0.1.0"


def is_invalid_placeholder_github_url(url: str) -> bool:
    """Return True if a GitHub URL uses the invalid placeholder owner/repo slug."""
    m = GITHUB_RELEASE_URL_RE.match((url or "").strip())
    if not m:
        return False
    return m.group(1).lower() == "bussimulatorvietnam" and m.group(2).lower() == "bussimulatorvietnam"


def _extract_github_slug(raw_url: str) -> str:
    m = GITHUB_REMOTE_URL_RE.match((raw_url or "").strip())
    if not m:
        return ""
    owner, repo = m.group(1).strip(), m.group(2).strip()
    if owner.lower() == "bussimulatorvietnam" and repo.lower() == "bussimulatorvietnam":
        return ""
    return f"{owner}/{repo}"


def _read_git_config_origin_url(repo_root: str) -> str:
    git_entry = os.path.join(repo_root, ".git")
    cfg_path = ""
    if os.path.isdir(git_entry):
        cfg_path = os.path.join(git_entry, "config")
    elif os.path.isfile(git_entry):
        try:
            first = open(git_entry, "r", encoding="utf-8").read().strip()
            if first.lower().startswith("gitdir:"):
                gdir = first.split(":", 1)[1].strip()
                if not os.path.isabs(gdir):
                    gdir = os.path.join(repo_root, gdir)
                cfg_path = os.path.join(gdir, "config")
        except OSError:
            return ""
    if not cfg_path or not os.path.isfile(cfg_path):
        return ""
    in_origin = False
    try:
        with open(cfg_path, "r", encoding="utf-8") as cf:
            for raw_line in cf:
                s = raw_line.strip()
                if not s or s.startswith("#") or s.startswith(";"):
                    continue
                if s.startswith("[") and s.endswith("]"):
                    in_origin = s.lower() == '[remote "origin"]'
                    continue
                if in_origin and "=" in s:
                    k, v = s.split("=", 1)
                    if k.strip().lower() == "url":
                        return v.strip()
    except OSError:
        return ""
    return ""


def read_git_origin_slug(repo_root: str = REPO_ROOT) -> str:
    """Resolve GitHub '<owner>/<repo>' from git remote origin (fallback Nguyen-Thong-Dev/BusSimulatorVietNam)."""
    if os.path.exists(os.path.join(repo_root, ".git")):
        try:
            proc = subprocess.run(
                ["git", "-C", repo_root, "remote", "get-url", "origin"],
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                slug = _extract_github_slug(proc.stdout.strip())
                if slug:
                    return slug
        except Exception:
            pass
        cfg_url = _read_git_config_origin_url(repo_root)
        if cfg_url:
            slug = _extract_github_slug(cfg_url)
            if slug:
                return slug
    return DEFAULT_ORIGIN_SLUG


def build_default_stage_a_url(pack_id: str, version: str, repo_slug: str = "") -> str:
    """Build canonical Stage A GitHub Release download URL for a pack."""
    slug = (repo_slug or "").strip() or DEFAULT_ORIGIN_SLUG
    ver = str(version or "").strip().lstrip("vV") or "0.1.0"
    return f"https://github.com/{slug}/releases/download/v{ver}/{pack_id}.pck"


def resolve_stage_a_url(
    pack_id: str,
    resolved_version: str,
    explicit_url,
    prev_url: str,
    origin_slug: str,
) -> str:
    """Resolve url_stage_a: validate explicit URLs, refresh GitHub release URLs, preserve custom CDNs."""
    if explicit_url is not None:
        clean_exp = str(explicit_url).strip()
        if is_invalid_placeholder_github_url(clean_exp):
            raise ValueError(
                f"Invalid url_stage_a for pack '{pack_id}': placeholder repo slug is forbidden ({clean_exp!r})"
            )
        return clean_exp

    clean_prev = str(prev_url or "").strip()
    if not clean_prev or is_invalid_placeholder_github_url(clean_prev):
        return build_default_stage_a_url(pack_id, resolved_version, origin_slug)

    m = GITHUB_RELEASE_URL_RE.match(clean_prev)
    if m:
        prev_slug = f"{m.group(1)}/{m.group(2)}"
        rest = m.group(3)
        if prev_slug.lower() != origin_slug.lower():
            return build_default_stage_a_url(pack_id, resolved_version, origin_slug)
        m_tag = GITHUB_RELEASE_TAG_RE.match(rest)
        if m_tag and m_tag.group(1) != resolved_version.lstrip("vV"):
            return build_default_stage_a_url(pack_id, resolved_version, origin_slug)
        return clean_prev

    return clean_prev


def is_world_vn_asset_path(low_norm_path: str) -> bool:
    return low_norm_path.startswith("assets/world_vn/") or low_norm_path.startswith("assets/world_vn_")


def normalize_depends_on(raw_deps, self_pack_id: str = "") -> list:
    """Validate and deduplicate a depends_on pack-ID list, rejecting invalid IDs or self-dependency."""
    if not isinstance(raw_deps, list):
        raise ValueError("depends_on must be a list of pack IDs")
    clean = []
    seen = set()
    for item in raw_deps:
        if not isinstance(item, str):
            raise ValueError(f"depends_on entry must be a string, got {type(item).__name__}")
        dep_id = validate_pack_id(item)
        if dep_id != item:
            raise ValueError(f"depends_on entry has leading/trailing whitespace: {item!r}")
        if self_pack_id and dep_id == self_pack_id:
            raise ValueError(f"Pack '{self_pack_id}' cannot depend on itself")
        if dep_id not in seen:
            seen.add(dep_id)
            clean.append(dep_id)
    return clean


def parse_depends_on_arg(raw_arg, self_pack_id: str = ""):
    """Parse optional CLI --depends-on comma-separated string. Returns None when omitted."""
    if raw_arg is None:
        return None
    stripped = raw_arg.strip()
    if not stripped:
        return []
    tokens = [tok.strip() for tok in stripped.split(",")]
    return normalize_depends_on(tokens, self_pack_id=self_pack_id)


def normalize_pck_vpath(vpath: str) -> str:
    clean = (vpath or "").replace("\\", "/").strip()
    if clean.lower().startswith("res://"):
        clean = clean[6:]
    return clean.lstrip("/")


def is_pc_only_ctex(vpath: str) -> bool:
    low = normalize_pck_vpath(vpath).lower()
    return any(low.endswith(ext) for ext in PC_ONLY_CTEX_EXTS)


def classify_pck_entry(vpath: str) -> str:
    low = normalize_pck_vpath(vpath).lower()
    if is_pc_only_ctex(low):
        return "pc_ctex"
    if low.endswith(".ctex"):
        return "mobile_ctex"
    if low.startswith("assets/routes_baked/") and low.endswith(".scn"):
        return "baked_scn"
    if low.startswith(".godot/imported/") and low.endswith(".scn"):
        return "imported_scn"
    if low.endswith(".import"):
        return "import_meta"
    if low.startswith("data/") and low.endswith(".json"):
        return "data_json"
    if low.endswith(".glb"):
        return "raw_glb"
    if is_world_vn_asset_path(low) and any(low.endswith(ext) for ext in RAW_TEX_EXTS):
        return "raw_tex"
    return "other"


def format_pck_breakdown(info: dict) -> str:
    bd = info.get("breakdown") or {}
    parts = []
    for cat in (
        "mobile_ctex", "pc_ctex", "baked_scn", "imported_scn",
        "import_meta", "data_json", "raw_glb", "raw_tex", "other",
    ):
        rec = bd.get(cat) or {"files": 0, "bytes": 0}
        if rec["files"] > 0 or cat in ("mobile_ctex", "pc_ctex", "baked_scn", "imported_scn"):
            parts.append(f"{cat}={rec['bytes'] / 1048576.0:.2f}MB({rec['files']})")
    return " | ".join(parts)


def align_up(value: int, alignment: int) -> int:
    rem = value % alignment
    return value if rem == 0 else value + (alignment - rem)


def is_forbidden_asset_path(rel_posix: str) -> bool:
    lower = rel_posix.lower()
    return any(lower.endswith(ext) for ext in FORBIDDEN_DLC_EXTS)


def validate_pack_id(pack_id: str) -> str:
    clean = (pack_id or "").strip()
    if not PACK_ID_RE.match(clean):
        raise ValueError(
            f"Invalid pack_id '{pack_id}': must match {PACK_ID_RE.pattern} with no path traversal"
        )
    return clean


def validate_mount_prefix(mount_prefix: str) -> str:
    clean = (mount_prefix or "").replace("\\", "/").strip("/")
    if not clean:
        raise ValueError("mount_prefix must be non-empty")
    if clean.lower().startswith("res://") or clean.lower().startswith("user://"):
        clean = clean.split("://", 1)[1].strip("/")
    parts = [p for p in clean.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Unsafe mount_prefix '{mount_prefix}'")
    normalized = "/".join(parts)
    low_slash = normalized.lower() + "/"
    if any(low_slash.startswith(prefix) for prefix in RESERVED_MOUNT_PREFIXES):
        raise ValueError(
            f"Forbidden mount_prefix '{normalized}': DLC packs cannot mount into Base code directories"
        )
    return normalized


def infer_pack_kind(pack_id: str) -> str:
    low = pack_id.lower()
    if "rt" in low or "route" in low:
        return "route"
    if "fleet" in low or "bus" in low or "coach" in low:
        return "fleet"
    return "media"


def compute_file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(HASH_CHUNK_BYTES)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def compute_file_md5(path: str) -> bytes:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(HASH_CHUNK_BYTES)
            if not chunk:
                break
            h.update(chunk)
    return h.digest()


def scan_pack_directory(pack_dir: str, pack_id: str, mount_prefix: str) -> tuple:
    """Scan a pack directory, enforcing Asset-Only DLC Gate and size cap."""
    errors = []
    entries = []
    abs_root = os.path.abspath(pack_dir)
    if not os.path.isdir(abs_root):
        return [], [f"[DLC] Pack directory does not exist: {pack_dir}"]

    total_raw_bytes = 0
    for root, dirs, files in os.walk(abs_root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        files.sort()
        for fname in files:
            abs_fp = os.path.join(root, fname)
            rel_native = os.path.relpath(abs_fp, abs_root)
            rel_posix = rel_native.replace("\\", "/")

            if fname.lower() in SKIP_FILENAMES:
                continue

            if os.path.islink(abs_fp):
                real_fp = os.path.realpath(abs_fp)
                if not real_fp.startswith(os.path.realpath(abs_root) + os.sep):
                    errors.append(f"[DLC] Symlink escapes pack directory ({pack_id}): {rel_posix}")
                    continue

            if is_forbidden_asset_path(rel_posix):
                errors.append(
                    f"[DLC] Asset-Only violation in pack '{pack_id}': forbidden file '{rel_posix}'"
                )
                continue

            parts = rel_posix.split("/")
            if any(p in ("", ".", "..") for p in parts):
                errors.append(f"[DLC] Unsafe relative path in pack '{pack_id}': {rel_posix}")
                continue

            try:
                sz = os.path.getsize(abs_fp)
            except OSError as exc:
                errors.append(f"[DLC] Unreadable file in pack '{pack_id}': {rel_posix} ({exc})")
                continue

            total_raw_bytes += sz
            entries.append({
                "abs_path": abs_fp,
                "rel_posix": rel_posix,
                "virtual_path": f"{mount_prefix}/{rel_posix}",
                "size": sz,
            })

    if total_raw_bytes >= MAX_PACK_BYTES:
        errors.append(
            f"[DLC] Pack '{pack_id}' raw payload {total_raw_bytes:,} B >= {MAX_PACK_BYTES:,} B (1.8 GiB cap)"
        )

    entries.sort(key=lambda e: e["virtual_path"])
    return entries, errors


def estimate_pck_v2_size(entries: list) -> int:
    dir_size = 100  # GDPC + v2 + 4.7.2 + flags + file_base + 16*reserved + file_count
    for e in entries:
        path_utf8 = e["virtual_path"].encode("utf-8")
        padded_len = align_up(len(path_utf8), 4)
        dir_size += 4 + padded_len + 8 + 8 + 16 + 4
    file_base = align_up(dir_size, PCK_ALIGNMENT)
    cur_ofs = 0
    for idx, e in enumerate(entries):
        if idx > 0:
            cur_ofs = align_up(cur_ofs, PCK_ALIGNMENT)
        cur_ofs += e["size"]
    return file_base + cur_ofs


def build_pck_v2(entries: list, out_path: str) -> dict:
    """Build a deterministic Godot 4.7.2 .pck v2 binary archive."""
    if not entries:
        raise ValueError("Cannot build empty .pck archive (0 asset files found)")

    prepared = []
    dir_size = 100
    for e in entries:
        path_utf8 = e["virtual_path"].encode("utf-8")
        padded_len = align_up(len(path_utf8), 4)
        pad_bytes = b"\x00" * (padded_len - len(path_utf8))
        md5_digest = compute_file_md5(e["abs_path"])
        prepared.append({
            "abs_path": e["abs_path"],
            "virtual_path": e["virtual_path"],
            "path_bytes": path_utf8 + pad_bytes,
            "size": e["size"],
            "md5": md5_digest,
            "ofs": 0,
        })
        dir_size += 4 + padded_len + 8 + 8 + 16 + 4

    file_base = align_up(dir_size, PCK_ALIGNMENT)
    cur_ofs = 0
    for idx, item in enumerate(prepared):
        if idx > 0:
            cur_ofs = align_up(cur_ofs, PCK_ALIGNMENT)
        item["ofs"] = cur_ofs
        cur_ofs += item["size"]

    projected_bytes = file_base + cur_ofs
    if projected_bytes >= MAX_PACK_BYTES:
        raise ValueError(
            f"Projected .pck size {projected_bytes:,} B >= {MAX_PACK_BYTES:,} B (1.8 GiB hard cap)"
        )

    abs_out = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(abs_out), exist_ok=True)
    tmp_out = abs_out + ".tmp"

    try:
        with open(tmp_out, "wb") as out_f:
            # Fixed PCK v2 header (100 bytes)
            out_f.write(PCK_MAGIC)
            out_f.write(struct.pack(
                "<IIIIIQ",
                PCK_FORMAT_VERSION,
                ENGINE_MAJOR,
                ENGINE_MINOR,
                ENGINE_PATCH,
                0,  # pack_flags
                file_base,
            ))
            out_f.write(b"\x00" * 64)  # 16 reserved uint32s
            out_f.write(struct.pack("<I", len(prepared)))

            # Directory table
            for item in prepared:
                out_f.write(struct.pack("<I", len(item["path_bytes"])))
                out_f.write(item["path_bytes"])
                out_f.write(struct.pack("<QQ", item["ofs"], item["size"]))
                out_f.write(item["md5"])
                out_f.write(struct.pack("<I", 0))  # entry flags

            # Pad directory table to file_base
            pad_to_base = file_base - out_f.tell()
            if pad_to_base > 0:
                out_f.write(b"\x00" * pad_to_base)

            # Stream file payloads aligned to PCK_ALIGNMENT
            for item in prepared:
                target_pos = file_base + item["ofs"]
                cur_pos = out_f.tell()
                if target_pos > cur_pos:
                    out_f.write(b"\x00" * (target_pos - cur_pos))
                with open(item["abs_path"], "rb") as src_f:
                    while True:
                        chunk = src_f.read(HASH_CHUNK_BYTES)
                        if not chunk:
                            break
                        out_f.write(chunk)

        actual_bytes = os.path.getsize(tmp_out)
        if actual_bytes >= MAX_PACK_BYTES:
            raise ValueError(
                f"Built .pck size {actual_bytes:,} B >= {MAX_PACK_BYTES:,} B (1.8 GiB hard cap)"
            )
        os.replace(tmp_out, abs_out)
    except Exception:
        if os.path.isfile(tmp_out):
            try:
                os.remove(tmp_out)
            except OSError:
                pass
        raise

    sha256_hex = compute_file_sha256(abs_out)
    return {
        "out_path": abs_out,
        "bytes": actual_bytes,
        "sha256": sha256_hex,
        "file_count": len(prepared),
        "file_base": file_base,
    }


def build_pck_via_godot(entries: list, out_path: str, timeout_sec: int = 120) -> dict:
    """Build a .pck archive using guarded Godot PCKPacker (ADR-0003 compliant)."""
    if not entries:
        raise ValueError("Cannot build empty .pck archive (0 asset files found)")
    if not os.path.isfile(GUARDED_GODOT_PS1):
        raise FileNotFoundError(f"Missing guarded Godot runner: {GUARDED_GODOT_PS1}")

    abs_out = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(abs_out), exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="bsvn_pck_") as tmp_dir:
        spec_path = os.path.join(tmp_dir, "pck_spec.json")
        gd_path = os.path.join(tmp_dir, "pack_runner.gd")
        with open(spec_path, "w", encoding="utf-8") as sf:
            json.dump({
                "out_path": abs_out,
                "files": [
                    {"virtual_path": "res://" + e["virtual_path"], "abs_path": e["abs_path"]}
                    for e in entries
                ],
            }, sf)

        gd_script = (
            "extends SceneTree\n"
            "func _init() -> void:\n"
            f"\tvar f := FileAccess.open({json.dumps(spec_path)}, FileAccess.READ)\n"
            "\tif f == null:\n"
            "\t\tpush_error('Failed to open pck_spec.json')\n"
            "\t\tquit(1)\n"
            "\t\treturn\n"
            "\tvar spec: Dictionary = JSON.parse_string(f.get_as_text())\n"
            "\tf.close()\n"
            "\tvar packer := PCKPacker.new()\n"
            "\tvar err := packer.pck_start(str(spec['out_path']))\n"
            "\tif err != OK:\n"
            "\t\tpush_error('pck_start failed: ' + str(err))\n"
            "\t\tquit(1)\n"
            "\t\treturn\n"
            "\tfor item in spec['files']:\n"
            "\t\tvar aerr := packer.add_file(str(item['virtual_path']), str(item['abs_path']))\n"
            "\t\tif aerr != OK:\n"
            "\t\t\tpush_error('add_file failed: ' + str(item['virtual_path']))\n"
            "\t\t\tquit(1)\n"
            "\t\t\treturn\n"
            "\tvar ferr := packer.flush(false)\n"
            "\tquit(0 if ferr == OK else 1)\n"
        )
        with open(gd_path, "w", encoding="utf-8") as gf:
            gf.write(gd_script)

        def _ps_quote(s: str) -> str:
            return "'" + s.replace("'", "''") + "'"

        ps_expr = (
            f"& {_ps_quote(GUARDED_GODOT_PS1)} "
            f"-ProjectPath {_ps_quote(REPO_ROOT)} "
            f"-TimeoutSec {int(timeout_sec)} "
            f"-GodotArgs @('--headless','--script',{_ps_quote(gd_path)})"
        )
        ps_cmd = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy", "Bypass",
            "-Command", ps_expr,
        ]
        proc = subprocess.run(ps_cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Guarded Godot PCKPacker failed (rc={proc.returncode}): {proc.stdout}\n{proc.stderr}"
            )

    if not os.path.isfile(abs_out):
        raise RuntimeError(f"Guarded Godot PCKPacker produced no output file at {abs_out}")
    actual_bytes = os.path.getsize(abs_out)
    if actual_bytes <= 0 or actual_bytes >= MAX_PACK_BYTES:
        raise ValueError(f"Godot-built .pck size invalid: {actual_bytes:,} B")

    return {
        "out_path": abs_out,
        "bytes": actual_bytes,
        "sha256": compute_file_sha256(abs_out),
        "file_count": len(entries),
        "file_base": 0,
    }


def build_route_pck_via_godot(
    route_id: str,
    mode: str = "mobile",
    out_path: str = "",
    timeout_sec: int = 180,
) -> dict:
    """Build a route Asset-Only .pck via build_rt01_dlc_pck.gd under run_godot_guarded.ps1."""
    clean_route = validate_pack_id(route_id)
    if mode not in VALID_MODES:
        raise ValueError(f"Invalid mode '{mode}', expected one of {VALID_MODES}")
    if not os.path.isfile(GUARDED_GODOT_PS1):
        raise FileNotFoundError(f"Missing guarded Godot runner: {GUARDED_GODOT_PS1}")

    if out_path:
        abs_out = os.path.abspath(out_path)
    else:
        suffix = "" if mode == "mobile" else "_desktop_qa"
        abs_out = os.path.join(DEFAULT_OUT_DIR, f"pack_{clean_route}{suffix}.pck")
    os.makedirs(os.path.dirname(abs_out), exist_ok=True)

    def _ps_quote(s: str) -> str:
        return "'" + s.replace("'", "''") + "'"

    godot_args = [
        "--headless",
        "--audio-driver",
        "Dummy",
        "--script",
        ROUTE_PCK_BUILDER_RES,
        "--",
        "--mode",
        mode,
        "--route",
        clean_route,
        "--out",
        abs_out,
    ]
    args_ps = ",".join(_ps_quote(a) for a in godot_args)
    ps_expr = (
        f"& {_ps_quote(GUARDED_GODOT_PS1)} "
        f"-ProjectPath {_ps_quote(REPO_ROOT)} "
        f"-TimeoutSec {int(timeout_sec)} "
        f"-GodotArgs @({args_ps})"
    )
    ps_cmd = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy", "Bypass",
        "-Command", ps_expr,
    ]
    proc = subprocess.run(ps_cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Guarded route .pck build failed (rc={proc.returncode}): {proc.stdout}\n{proc.stderr}"
        )
    if not os.path.isfile(abs_out):
        raise RuntimeError(f"Route .pck builder produced no output file at {abs_out}")

    ok, v_errors, info = verify_pck_file(abs_out, verify_mobile_only=(mode == "mobile"))
    if not ok:
        raise RuntimeError(
            f"Post-build verification failed for {abs_out}: {'; '.join(v_errors)}"
        )
    return {
        "id": f"pack_{clean_route}",
        "route_id": clean_route,
        "mode": mode,
        "out_path": info["path"],
        "bytes": info["bytes"],
        "sha256": info["sha256"],
        "file_count": info["file_count"],
        "breakdown": info.get("breakdown", {}),
        "godot_stdout": proc.stdout.strip(),
    }


def verify_pck_file(pck_path: str, verify_mobile_only: bool = False) -> tuple:
    """Verify an existing Godot .pck v2/v3/v4 archive (magic, entries, MD5, asset-only, size, optional mobile-only)."""
    errors = []
    abs_pck = os.path.abspath(pck_path)
    if not os.path.isfile(abs_pck):
        return False, [f"[VERIFY] File not found: {pck_path}"], {}

    total_size = os.path.getsize(abs_pck)
    if total_size < 100:
        return False, [f"[VERIFY] File too small for PCK header ({total_size} B)"], {}
    if total_size >= MAX_PACK_BYTES:
        errors.append(f"[VERIFY] Pack size {total_size:,} B >= {MAX_PACK_BYTES:,} B (1.8 GiB cap)")

    breakdown = {
        cat: {"files": 0, "bytes": 0}
        for cat in (
            "mobile_ctex", "pc_ctex", "baked_scn", "imported_scn",
            "import_meta", "data_json", "raw_glb", "raw_tex", "other",
        )
    }
    info = {
        "path": abs_pck,
        "bytes": total_size,
        "mb": round(total_size / 1048576.0, 3),
        "entries": [],
        "breakdown": breakdown,
    }
    with open(abs_pck, "rb") as f:
        magic = f.read(4)
        if magic != PCK_MAGIC:
            return False, [f"[VERIFY] Invalid PCK magic {magic!r}, expected b'GDPC'"], info

        ver, maj, minor, patch, flags, file_base = struct.unpack("<IIIIIQ", f.read(28))
        if ver not in SUPPORTED_PCK_VERSIONS:
            return False, [
                f"[VERIFY] Unsupported PCK format_version={ver} (supported: {SUPPORTED_PCK_VERSIONS})"
            ], info
        if flags & PCK_FLAG_DIR_ENCRYPTED:
            return False, ["[VERIFY] Encrypted PCK directory is not supported for Asset-Only DLC packs"], info

        if ver == 2:
            f.read(64)  # reserved
            dir_base = f.tell()
        else:
            if total_size < 108:
                return False, [f"[VERIFY] File too small for PCK v{ver} header ({total_size} B)"], info
            (dir_base,) = struct.unpack("<Q", f.read(8))
            f.read(64)  # reserved
            if dir_base < 104 or dir_base + 4 > total_size:
                return False, [
                    f"[VERIFY] Invalid PCK v{ver} dir_base={dir_base} (total_size={total_size})"
                ], info
            f.seek(dir_base)

        (file_count,) = struct.unpack("<I", f.read(4))
        info.update({
            "format_version": ver,
            "engine_version": f"{maj}.{minor}.{patch}",
            "pack_flags": flags,
            "file_base": file_base,
            "dir_base": dir_base,
            "file_count": file_count,
        })

        parsed_entries = []
        norm_entry_set = set()
        for idx in range(file_count):
            sl_raw = f.read(4)
            if len(sl_raw) != 4:
                errors.append(f"[VERIFY] Truncated directory entry #{idx}")
                break
            (sl,) = struct.unpack("<I", sl_raw)
            path_bytes = f.read(sl)
            meta_raw = f.read(36)
            if len(path_bytes) != sl or len(meta_raw) != 36:
                errors.append(f"[VERIFY] Truncated metadata on entry #{idx}")
                break
            vpath = path_bytes.rstrip(b"\x00").decode("utf-8", errors="replace")
            ofs, sz = struct.unpack("<QQ", meta_raw[:16])
            md5_expected = meta_raw[16:32]
            (eflags,) = struct.unpack("<I", meta_raw[32:36])
            parsed_entries.append((vpath, ofs, sz, md5_expected, eflags))
            info["entries"].append({"path": vpath, "ofs": ofs, "bytes": sz})
            norm_entry_set.add(normalize_pck_vpath(vpath).lower())
            cat = classify_pck_entry(vpath)
            breakdown[cat]["files"] += 1
            breakdown[cat]["bytes"] += sz

        rel_filebase = (ver == 2) or bool(flags & PCK_FLAG_REL_FILEBASE)
        mobile_errors = 0
        for vpath, ofs, sz, md5_expected, eflags in parsed_entries:
            norm_low = normalize_pck_vpath(vpath).lower()
            if is_forbidden_asset_path(vpath):
                errors.append(f"[VERIFY] Asset-Only violation inside .pck: {vpath}")
            if verify_mobile_only:
                if is_pc_only_ctex(norm_low):
                    errors.append(f"[VERIFY_MOBILE] PC-only texture (.s3tc/.bptc) inside mobile-only .pck: {vpath}")
                    mobile_errors += 1
                elif norm_low.endswith(".glb") and (norm_low + ".import") in norm_entry_set:
                    errors.append(f"[VERIFY_MOBILE] Raw source .glb with sibling .glb.import inside mobile-only .pck: {vpath}")
                    mobile_errors += 1
                elif (
                    is_world_vn_asset_path(norm_low)
                    and any(norm_low.endswith(ext) for ext in RAW_TEX_EXTS)
                    and (norm_low + ".import") in norm_entry_set
                ):
                    errors.append(f"[VERIFY_MOBILE] Raw source texture with sibling .import inside mobile-only .pck: {vpath}")
                    mobile_errors += 1
            if eflags & 1:
                errors.append(f"[VERIFY] Encrypted entry not allowed in Asset-Only DLC: {vpath}")
                continue
            if eflags & 2:
                continue  # removal marker
            abs_ofs = (file_base + ofs) if rel_filebase else ofs
            if abs_ofs + sz > total_size:
                errors.append(
                    f"[VERIFY] Entry '{vpath}' payload [{abs_ofs}..{abs_ofs + sz}] exceeds file size {total_size}"
                )
                continue
            f.seek(abs_ofs)
            h = hashlib.md5()
            remaining = sz
            while remaining > 0:
                chunk = f.read(min(HASH_CHUNK_BYTES, remaining))
                if not chunk:
                    break
                h.update(chunk)
                remaining -= len(chunk)
            if h.digest() != md5_expected:
                errors.append(f"[VERIFY] MD5 mismatch for entry '{vpath}'")

    info["breakdown_mb"] = {k: round(v["bytes"] / 1048576.0, 3) for k, v in breakdown.items()}
    if verify_mobile_only:
        info["mobile_only_clean"] = (mobile_errors == 0)
    info["sha256"] = compute_file_sha256(abs_pck)
    return len(errors) == 0, errors, info


def validate_manifest_file(manifest_path: str) -> tuple:
    """Validate dlc_manifest.json schema against Contract 5."""
    errors = []
    if not os.path.isfile(manifest_path):
        return {}, [f"[MANIFEST] Missing manifest file: {manifest_path}"]
    try:
        with open(manifest_path, "r", encoding="utf-8") as mf:
            data = json.load(mf)
    except Exception as exc:
        return {}, [f"[MANIFEST] Failed parsing JSON in {manifest_path}: {exc}"]

    if not isinstance(data, dict):
        return {}, ["[MANIFEST] Root JSON value must be an object"]
    if not isinstance(data.get("schema_version"), int) or data["schema_version"] < 1:
        errors.append("[MANIFEST] schema_version must be integer >= 1")
    if data.get("asset_only") is not True:
        errors.append("[MANIFEST] asset_only must be boolean true")
    max_b = data.get("max_pack_bytes")
    if not isinstance(max_b, int) or max_b <= 0 or max_b > MAX_PACK_BYTES:
        errors.append(f"[MANIFEST] max_pack_bytes must be 1..{MAX_PACK_BYTES}, got {max_b!r}")
    packs = data.get("packs")
    if not isinstance(packs, list):
        errors.append("[MANIFEST] packs must be a JSON array")
    else:
        seen = set()
        seen_route_keys = {}
        for idx, p in enumerate(packs):
            if not isinstance(p, dict):
                errors.append(f"[MANIFEST] packs[{idx}] must be an object")
                continue
            pid = str(p.get("id", ""))
            if not PACK_ID_RE.match(pid):
                errors.append(f"[MANIFEST] packs[{idx}] invalid id: {pid!r}")
            elif pid in seen:
                errors.append(f"[MANIFEST] duplicate pack id: {pid}")
            seen.add(pid)
            kind = str(p.get("kind", "")).strip().lower()
            if kind == "route" and pid:
                rm = ROUTE_PREFIX_RE.search(pid)
                rkey = rm.group(1).lower() if rm else pid.lower()
                if rkey in seen_route_keys and seen_route_keys[rkey] != pid:
                    errors.append(
                        f"[MANIFEST] 1-route-1-pack violation: route '{rkey}' has multiple route packs "
                        f"('{seen_route_keys[rkey]}' and '{pid}')"
                    )
                else:
                    seen_route_keys[rkey] = pid
            pb = p.get("bytes")
            if not isinstance(pb, int) or pb <= 0 or pb >= MAX_PACK_BYTES:
                errors.append(f"[MANIFEST] pack '{pid}' bytes invalid: {pb!r}")
            sha = str(p.get("sha256", ""))
            if not SHA256_RE.match(sha):
                errors.append(f"[MANIFEST] pack '{pid}' sha256 invalid: {sha!r}")
            url_a = str(p.get("url_stage_a") or "").strip()
            if is_invalid_placeholder_github_url(url_a):
                errors.append(
                    f"[MANIFEST] pack '{pid}' url_stage_a uses forbidden placeholder repo slug: {url_a!r}"
                )
            if "depends_on" in p:
                raw_deps = p.get("depends_on")
                if not isinstance(raw_deps, list):
                    errors.append(f"[MANIFEST] pack '{pid}' depends_on must be a JSON array")
                else:
                    for dep in raw_deps:
                        if not isinstance(dep, str) or not PACK_ID_RE.match(dep):
                            errors.append(f"[MANIFEST] pack '{pid}' invalid depends_on id: {dep!r}")
                        elif dep == pid:
                            errors.append(f"[MANIFEST] pack '{pid}' cannot depend on itself")

    return data, errors


def update_manifest_atomic(manifest_path: str, built_records: list, repo_root: str = REPO_ROOT) -> dict:
    """Atomically update dlc_manifest.json while preserving asset_only=true."""
    abs_manifest = os.path.abspath(manifest_path)
    project_version = _read_project_version_opt(repo_root)
    origin_slug = read_git_origin_slug(repo_root)

    if os.path.isfile(abs_manifest):
        with open(abs_manifest, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    else:
        manifest = {
            "schema_version": 1,
            "stage": "stage_a_market_test",
            "engine_version": f"{ENGINE_MAJOR}.{ENGINE_MINOR}.{ENGINE_PATCH}",
            "base_version": project_version or "0.1.17",
            "asset_only": True,
            "size_thresholds_mb": {"green_max": 100, "amber_max": 125, "hard_max": 150},
            "max_pack_bytes": MAX_PACK_BYTES,
            "stream_chunk_bytes": STREAM_CHUNK_BYTES,
            "hash_chunk_bytes": HASH_CHUNK_BYTES,
            "packs": [],
        }

    manifest["asset_only"] = True
    if project_version:
        manifest["base_version"] = project_version
    manifest["max_pack_bytes"] = min(int(manifest.get("max_pack_bytes", MAX_PACK_BYTES)), MAX_PACK_BYTES)
    manifest["stream_chunk_bytes"] = STREAM_CHUNK_BYTES
    manifest["hash_chunk_bytes"] = HASH_CHUNK_BYTES

    existing_by_id = {}
    for p in manifest.get("packs", []):
        if isinstance(p, dict) and p.get("id"):
            existing_by_id[str(p["id"])] = dict(p)

    default_min_base = project_version or str(manifest.get("base_version", "0.1.17"))
    for rec in built_records:
        pid = rec["id"]
        prev = existing_by_id.get(pid, {})
        raw_deps = rec.get("depends_on")
        if raw_deps is not None:
            clean_deps = normalize_depends_on(raw_deps, self_pack_id=pid)
        else:
            prev_deps = prev.get("depends_on")
            clean_deps = normalize_depends_on(prev_deps, self_pack_id=pid) if isinstance(prev_deps, list) else []
        rec_ver = (
            str(rec.get("version") or "").strip()
            or project_version
            or str(prev.get("version") or "").strip()
            or "0.1.0"
        )
        rec_min_base = (
            str(rec.get("min_base_version") or "").strip()
            or project_version
            or str(prev.get("min_base_version") or "").strip()
            or default_min_base
        )
        resolved_url_a = resolve_stage_a_url(
            pid,
            rec_ver,
            rec.get("url_stage_a"),
            prev.get("url_stage_a", ""),
            origin_slug,
        )
        existing_by_id[pid] = {
            "id": pid,
            "kind": rec.get("kind") or prev.get("kind") or infer_pack_kind(pid),
            "version": rec_ver,
            "min_base_version": rec_min_base,
            "bytes": int(rec["bytes"]),
            "sha256": str(rec["sha256"]).lower(),
            "url_stage_a": resolved_url_a,
            "url_stage_b": rec.get("url_stage_b") if rec.get("url_stage_b") is not None else prev.get("url_stage_b", ""),
            "title_vi": rec.get("title_vi") or prev.get("title_vi") or pid,
            "title_en": rec.get("title_en") or prev.get("title_en") or pid,
            "depends_on": clean_deps,
        }

    manifest["packs"] = [existing_by_id[k] for k in sorted(existing_by_id.keys())]

    os.makedirs(os.path.dirname(abs_manifest), exist_ok=True)
    tmp_path = abs_manifest + ".tmp"
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as tf:
        tf.write(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp_path, abs_manifest)
    return manifest


def discover_pack_targets(args: argparse.Namespace) -> tuple:
    """Resolve target pack directories from CLI flags or assets/packs/<pack_id>/."""
    errors = []
    targets = []
    if args.pack_dir:
        pack_dir = os.path.abspath(args.pack_dir)
        raw_id = args.pack_id if args.pack_id else os.path.basename(os.path.normpath(pack_dir))
        try:
            pid = validate_pack_id(raw_id)
            prefix = validate_mount_prefix(args.mount_prefix or f"assets/packs/{pid}")
        except ValueError as exc:
            return [], [f"[DLC] {exc}"]
        out_path = os.path.abspath(args.out) if args.out else os.path.join(os.path.abspath(args.out_dir), f"{pid}.pck")
        targets.append({"id": pid, "pack_dir": pack_dir, "mount_prefix": prefix, "out_path": out_path})
        return targets, errors

    packs_root = os.path.abspath(args.packs_root)
    if not os.path.isdir(packs_root):
        return [], []

    for item in sorted(os.listdir(packs_root)):
        if item in SKIP_DIRS or item.lower() in SKIP_FILENAMES:
            continue
        full = os.path.join(packs_root, item)
        if os.path.isfile(full):
            if is_forbidden_asset_path(item):
                errors.append(f"[DLC] Asset-Only violation in assets/packs/: forbidden file '{item}'")
            continue
        if os.path.isdir(full):
            try:
                pid = validate_pack_id(item)
                prefix = validate_mount_prefix(f"assets/packs/{pid}")
            except ValueError as exc:
                errors.append(f"[DLC] {exc}")
                continue
            out_path = os.path.join(os.path.abspath(args.out_dir), f"{pid}.pck")
            targets.append({"id": pid, "pack_dir": full, "mount_prefix": prefix, "out_path": out_path})
    return targets, errors


def parse_args(argv: list) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build and validate Asset-Only Godot 4.7.2 .pck DLC packs (ADR-0002 / ADR-0007)."
    )
    parser.add_argument("--packs-root", default=DEFAULT_PACKS_ROOT, help="Root folder containing <pack_id>/ subdirs")
    parser.add_argument("--pack-dir", default="", help="Single pack source directory to validate or build")
    parser.add_argument("--pack-id", default="", help="Explicit pack ID (defaults to basename of --pack-dir)")
    parser.add_argument("--mount-prefix", default="", help="Virtual res:// mount prefix inside .pck")
    parser.add_argument("--out", default="", help="Output .pck file path (used with --pack-dir)")
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="Output directory for batch builds")
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST_PATH, help="Path to dlc_manifest.json")
    parser.add_argument("--kind", choices=VALID_KINDS, default="", help="Pack kind metadata (route|fleet|media)")
    parser.add_argument("--version", default="", help="Pack semver string for manifest update")
    parser.add_argument("--min-base-version", default="", help="Minimum base version for manifest update")
    parser.add_argument("--url-stage-a", default=None, help="Stage A download URL for manifest update")
    parser.add_argument("--url-stage-b", default=None, help="Stage B download URL for manifest update")
    parser.add_argument("--title-vi", default="", help="Vietnamese display title for manifest update")
    parser.add_argument("--title-en", default="", help="English display title for manifest update")
    parser.add_argument(
        "--depends-on",
        default=None,
        help="Optional comma-separated pack IDs this pack depends on (default [] for new packs; preserves existing if omitted)",
    )
    parser.add_argument("--validate-only", action="store_true", help="Validate Asset-Only Gate, size cap, and manifest only")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report projected sizes without writing files")
    parser.add_argument("--use-godot", action="store_true", help="Pack using guarded Godot PCKPacker instead of Python v2 writer")
    parser.add_argument("--update-manifest", action="store_true", help="Atomically update dlc_manifest.json after building")
    parser.add_argument("--verify-pck", "--verify-pck-file", dest="verify_pck", default="", help="Verify an existing .pck archive (v2/v3/v4) and print SHA-256 + stats")
    parser.add_argument("--verify-mobile-only", action="store_true", help="With --verify-pck, enforce Mobile-Only cleanliness (0 .s3tc/.bptc, 0 raw .glb/textures with sibling .import)")
    parser.add_argument("--build-route-pck", default="", help="Build a route Asset-Only .pck via build_rt01_dlc_pck.gd under run_godot_guarded.ps1 (e.g. rt01_saigon_dalat)")
    parser.add_argument("--mode", choices=VALID_MODES, default="mobile", help="Route .pck packaging mode for --build-route-pck (mobile|desktop-qa; default: mobile)")
    parser.add_argument("--timeout-sec", type=int, default=180, help="Guarded Godot timeout seconds for --build-route-pck / --use-godot")
    parser.add_argument("--json", action="store_true", help="Print JSON summary to stdout")
    return parser.parse_args(argv)


def main(argv: list = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    if args.url_stage_a is not None and is_invalid_placeholder_github_url(args.url_stage_a):
        print(f"[FAIL] Invalid --url-stage-a: placeholder repo slug is forbidden ({args.url_stage_a!r})")
        return 1

    if args.build_route_pck:
        target_pack_id = args.pack_id or f"pack_{args.build_route_pck.strip()}"
        try:
            parsed_deps = parse_depends_on_arg(args.depends_on, self_pack_id=target_pack_id)
        except ValueError as exc:
            print(f"[FAIL] Invalid --depends-on: {exc}")
            return 1
        try:
            res = build_route_pck_via_godot(
                args.build_route_pck,
                mode=args.mode,
                out_path=args.out,
                timeout_sec=args.timeout_sec,
            )
        except Exception as exc:
            print(f"[FAIL] Route .pck build failed: {exc}")
            return 1
        rec = {
            "id": args.pack_id or res["id"],
            "kind": args.kind or "route",
            "version": args.version,
            "min_base_version": args.min_base_version or "",
            "bytes": res["bytes"],
            "sha256": res["sha256"],
            "file_count": res["file_count"],
            "out_path": res["out_path"],
            "mode": res["mode"],
            "url_stage_a": args.url_stage_a,
            "url_stage_b": args.url_stage_b,
            "title_vi": args.title_vi,
            "title_en": args.title_en,
            "depends_on": parsed_deps,
        }
        if args.update_manifest:
            try:
                update_manifest_atomic(args.manifest, [rec])
            except ValueError as exc:
                print(f"[FAIL] Manifest update rejected: {exc}")
                return 1
            print(f"[MANIFEST] Atomically updated {os.path.abspath(args.manifest)} (1 pack).")
        if args.json:
            print(json.dumps({"ok": True, "pack": res}, indent=2))
        else:
            print(
                f"[PASS] Built & verified route PCK ({res['mode']}): {res['out_path']} "
                f"({res['file_count']} files, {res['bytes']:,} B / {res['bytes'] / 1048576.0:.2f} MB, "
                f"sha256={res['sha256']})"
            )
            print(f"[BREAKDOWN] {format_pck_breakdown(res)}")
        return 0

    if args.verify_pck:
        ok, v_errors, info = verify_pck_file(args.verify_pck, verify_mobile_only=args.verify_mobile_only)
        if args.json:
            print(json.dumps({"ok": ok, "errors": v_errors, "info": info}, indent=2))
        elif ok:
            mode_tag = " [MOBILE-ONLY CLEAN]" if args.verify_mobile_only else ""
            print(
                f"[PASS] Verified PCK{mode_tag}: {info['path']} "
                f"(v{info['format_version']} Godot {info['engine_version']}, "
                f"{info['file_count']} files, {info['bytes']:,} B / {info['bytes'] / 1048576.0:.2f} MB, "
                f"sha256={info['sha256']})"
            )
            print(f"[BREAKDOWN] {format_pck_breakdown(info)}")
        else:
            for err in v_errors:
                print(f"[FAIL] {err}")
            if info.get("breakdown"):
                print(f"[BREAKDOWN] {format_pck_breakdown(info)}")
        return 0 if ok else 1

    errors = []
    if not args.pack_dir or args.validate_only or args.update_manifest:
        _, man_errors = validate_manifest_file(args.manifest)
        errors.extend(man_errors)

    targets, target_errors = discover_pack_targets(args)
    errors.extend(target_errors)

    built_records = []
    for target in targets:
        pid = target["id"]
        entries, scan_errors = scan_pack_directory(target["pack_dir"], pid, target["mount_prefix"])
        errors.extend(scan_errors)
        if scan_errors:
            continue
        if not entries:
            errors.append(f"[DLC] Pack '{pid}' contains 0 asset files: {target['pack_dir']}")
            continue

        est_bytes = estimate_pck_v2_size(entries)
        if est_bytes >= MAX_PACK_BYTES:
            errors.append(
                f"[DLC] Pack '{pid}' projected .pck size {est_bytes:,} B >= {MAX_PACK_BYTES:,} B (1.8 GiB cap)"
            )
            continue

        if args.validate_only or args.dry_run:
            mode_tag = "VALIDATE" if args.validate_only else "DRY_RUN"
            print(
                f"[{mode_tag}] Pack '{pid}': {len(entries)} asset file(s), "
                f"projected_pck={est_bytes:,} B (< 1.8 GiB), mount={target['mount_prefix']}"
            )
            built_records.append({
                "id": pid,
                "file_count": len(entries),
                "projected_bytes": est_bytes,
                "out_path": target["out_path"],
            })
            continue

        try:
            if args.use_godot:
                res = build_pck_via_godot(entries, target["out_path"])
            else:
                res = build_pck_v2(entries, target["out_path"])
        except Exception as exc:
            errors.append(f"[BUILD] Failed building pack '{pid}': {exc}")
            continue

        try:
            parsed_deps = parse_depends_on_arg(args.depends_on, self_pack_id=pid)
        except ValueError as exc:
            errors.append(f"[DLC] Invalid --depends-on for pack '{pid}': {exc}")
            continue

        rec = {
            "id": pid,
            "kind": args.kind or infer_pack_kind(pid),
            "version": args.version,
            "min_base_version": args.min_base_version or "",
            "bytes": res["bytes"],
            "sha256": res["sha256"],
            "file_count": res["file_count"],
            "out_path": res["out_path"],
            "url_stage_a": args.url_stage_a,
            "url_stage_b": args.url_stage_b,
            "title_vi": args.title_vi,
            "title_en": args.title_en,
            "depends_on": parsed_deps,
        }
        built_records.append(rec)
        print(
            f"[BUILT] Pack '{pid}' -> {rec['out_path']} "
            f"({rec['file_count']} files, {rec['bytes']:,} B, sha256={rec['sha256']})"
        )

    if errors:
        for err in errors:
            print(f"[FAIL] {err}")
        print(f"[FAIL] DLC Pack Pipeline FAILED ({len(errors)} error(s)).")
        return 1

    if args.update_manifest and not args.validate_only and not args.dry_run and built_records:
        try:
            update_manifest_atomic(args.manifest, built_records)
        except ValueError as exc:
            print(f"[FAIL] Manifest update rejected: {exc}")
            return 1
        print(f"[MANIFEST] Atomically updated {os.path.abspath(args.manifest)} ({len(built_records)} pack(s)).")

    if args.json:
        print(json.dumps({"ok": True, "packs": built_records}, indent=2))
    else:
        print(
            f"[PASS] DLC Pack Pipeline PASSED "
            f"({len(targets)} pack(s) checked, 0 errors, Asset-Only Gate clean)."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
