#!/usr/bin/env python3
"""SessionStart hook for Bus Simulator Viet Nam Studio (ADR-0007 2-Tier Fast Boot).

Computes live disk metrics (Base size, DLC .pck, World VN GLBs/PBRs/VRAM,
foliage Vertex AO, rt01 length, _staging/ size) using stdlib only (< 300 ms).
Emits strict camelCase protojson matching Antigravity SessionStart contract.
Always exits 0 so a broken environment never blocks conversation startup.
"""

import fnmatch
import json
import os
import re
import struct
import subprocess
import sys


REPO_ROOT = os.path.abspath(
    os.environ.get("BSVN_REPO_ROOT")
    or os.path.join(os.path.dirname(__file__), "..", "..", "..", "..")
)
STAGING_WARN_MB = 650.0
DEFAULT_WORLD_TEX_VRAM_CAP_MB = 64.0
JPEG_SOF_MARKERS = {
    0xC0, 0xC1, 0xC2, 0xC3,
    0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB,
    0xCD, 0xCE, 0xCF,
}


def _read_version() -> str:
    pg = os.path.join(REPO_ROOT, "project.godot")
    if not os.path.isfile(pg):
        return "unknown"
    try:
        with open(pg, "r", encoding="utf-8") as f:
            for line in f:
                m = re.match(r'^config/version="([^"]+)"', line.strip())
                if m:
                    return m.group(1)
    except OSError:
        pass
    return "unknown"


def _read_git_summary() -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", REPO_ROOT, "status", "--porcelain=v2", "--branch"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
        )
        branch = ""
        sha = ""
        dirty_count = 0
        for line in out.splitlines():
            if line.startswith("# branch.oid "):
                oid = line[len("# branch.oid "):].strip()
                sha = "unborn" if oid in ("", "(initial)") else oid[:7]
            elif line.startswith("# branch.head "):
                head = line[len("# branch.head "):].strip()
                branch = "detached" if head in ("", "(detached)") else head
            elif line and not line.startswith("# "):
                dirty_count += 1
        dirty = f"{dirty_count} dirty" if dirty_count else "clean"
        return f"{branch or 'detached'}@{sha or 'unknown'} ({dirty})"
    except Exception:
        return "git=uninit"


def _read_export_exclude_filters() -> list:
    ep_path = os.path.join(REPO_ROOT, "export_presets.cfg")
    preset_filters = []
    if not os.path.isfile(ep_path):
        return preset_filters
    try:
        with open(ep_path, "r", encoding="utf-8") as f:
            for raw_ln in f:
                m = re.match(r'^exclude_filter="([^"]*)"$', raw_ln.strip())
                if not m:
                    continue
                pats = [
                    p.strip().replace("\\", "/").lower()
                    for p in m.group(1).split(",")
                    if p.strip()
                ]
                preset_filters.append(pats)
    except OSError:
        return []
    return preset_filters


def _is_dlc_offloaded_asset(rel_fp_lower: str, preset_filters: list) -> bool:
    if not preset_filters:
        return False
    return all(
        any(fnmatch.fnmatchcase(rel_fp_lower, pat) for pat in pats)
        for pats in preset_filters
    )


def _read_dlc_pck_mb():
    manifest_path = os.path.join(REPO_ROOT, "dlc_manifest.json")
    if os.path.isfile(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            packs = data.get("packs") or []
            fallback_bytes = None
            for pack in packs:
                if not isinstance(pack, dict):
                    continue
                raw_bytes = pack.get("bytes")
                if isinstance(raw_bytes, (int, float)) and not isinstance(raw_bytes, bool) and raw_bytes > 0:
                    if pack.get("kind") == "route":
                        return float(raw_bytes) / (1024.0 * 1024.0)
                    if fallback_bytes is None:
                        fallback_bytes = float(raw_bytes)
            if fallback_bytes is not None:
                return fallback_bytes / (1024.0 * 1024.0)
        except Exception:
            pass

    fallback_pck = os.path.join(
        REPO_ROOT, "dist", "dlc", "pack_rt01_saigon_dalat.pck"
    )
    if os.path.isfile(fallback_pck):
        try:
            return os.path.getsize(fallback_pck) / (1024.0 * 1024.0)
        except OSError:
            pass
    return None


def _measure_mobile_size_status() -> str:
    assets_dir = os.path.join(REPO_ROOT, "assets")
    preset_filters = _read_export_exclude_filters()
    exported_bytes = 0
    if os.path.isdir(assets_dir):
        stack = [(assets_dir, "assets")]
        while stack:
            cur_dir, rel_root = stack.pop()
            try:
                with os.scandir(cur_dir) as it:
                    for entry in it:
                        name_lower = entry.name.lower()
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                sub_rel = f"{rel_root}/{name_lower}"
                                if (
                                    sub_rel == "assets/packs"
                                    or sub_rel == "assets/models/buses/staging"
                                ):
                                    continue
                                stack.append((entry.path, sub_rel))
                            elif entry.is_file(follow_symlinks=False):
                                if name_lower.endswith(".import") or name_lower == ".gdignore":
                                    continue
                                rel_fp_lower = f"{rel_root}/{name_lower}"
                                if _is_dlc_offloaded_asset(rel_fp_lower, preset_filters):
                                    continue
                                exported_bytes += entry.stat(follow_symlinks=False).st_size
                        except OSError:
                            pass
            except OSError:
                pass
    assets_mb = exported_bytes / (1024.0 * 1024.0)

    ipa_mb = None
    apps_path = os.path.join(REPO_ROOT, "apps.json")
    if os.path.isfile(apps_path):
        try:
            with open(apps_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            apps = data.get("apps") or []
            if apps and isinstance(apps[0].get("size"), (int, float)):
                ipa_mb = float(apps[0]["size"]) / (1024.0 * 1024.0)
        except Exception:
            pass

    pck_mb = _read_dlc_pck_mb()

    est_base_mb = max(ipa_mb if ipa_mb is not None else 0.0, assets_mb + 25.0)
    if est_base_mb >= 150.0:
        tier = "HARD_FAIL"
    elif est_base_mb >= 125.0:
        tier = "RED_OFFLOAD_DLC"
    elif est_base_mb >= 100.0:
        tier = "AMBER_PLAN_DLC"
    else:
        tier = "GREEN"

    ipa_part = f", ipa={ipa_mb:.1f}MB" if ipa_mb is not None else ""
    pck_part = f", pck={pck_mb:.1f}MB" if pck_mb is not None else ""
    return f"base_assets={assets_mb:.1f}MB{ipa_part}{pck_part} [DLC_TIER={tier} <150MB]"


def _read_image_dims(abs_path: str):
    ext = os.path.splitext(abs_path)[1].lower()
    try:
        if ext == ".png":
            with open(abs_path, "rb") as f:
                hdr = f.read(24)
            if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
                return struct.unpack(">II", hdr[16:24])
            return None
        if ext in (".jpg", ".jpeg"):
            with open(abs_path, "rb") as f:
                if f.read(2) != b"\xff\xd8":
                    return None
                while True:
                    b = f.read(1)
                    if not b:
                        return None
                    if b != b"\xff":
                        continue
                    while b == b"\xff":
                        b = f.read(1)
                    if not b:
                        return None
                    marker = b[0]
                    if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                        continue
                    seg_len_bytes = f.read(2)
                    if len(seg_len_bytes) < 2:
                        return None
                    seg_len = struct.unpack(">H", seg_len_bytes)[0]
                    if seg_len < 2:
                        return None
                    if marker in JPEG_SOF_MARKERS:
                        sof = f.read(5)
                        if len(sof) < 5:
                            return None
                        _, height, width = struct.unpack(">BHH", sof)
                        return width, height
                    f.seek(seg_len - 2, os.SEEK_CUR)
    except OSError:
        return None
    return None


def _extract_cap_from_spec(obj):
    if not isinstance(obj, dict):
        return None
    cap_keys = (
        "world_tex_vram_cap_mb",
        "REV66_WORLD_TEX_VRAM_CAP_MB",
        "tex_vram_cap_mb",
        "vram_cap_mb",
    )
    for k in cap_keys:
        val = obj.get(k)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
            return float(val)
    for sub_k in ("budgets", "caps", "limits", "textures"):
        sub = obj.get(sub_k)
        if isinstance(sub, dict):
            found = _extract_cap_from_spec(sub)
            if found is not None:
                return found
    return None


def _read_world_tex_vram_cap_mb() -> float:
    spec_path = os.path.join(
        REPO_ROOT, "tools", "blender", "world_vn", "asset_spec.json"
    )
    if os.path.isfile(spec_path):
        try:
            with open(spec_path, "r", encoding="utf-8") as f:
                cap = _extract_cap_from_spec(json.load(f))
            if cap is not None:
                return cap
        except Exception:
            pass

    verifier_path = os.path.join(
        REPO_ROOT, "tools", "blender", "world_vn", "verify_world_vn_assets.py"
    )
    if os.path.isfile(verifier_path):
        try:
            with open(verifier_path, "r", encoding="utf-8") as f:
                for line in f:
                    m = re.search(
                        r"\bREV66_WORLD_TEX_VRAM_CAP_MB\s*=\s*([0-9]+(?:\.[0-9]+)?)",
                        line,
                    )
                    if m:
                        return float(m.group(1))
        except OSError:
            pass
    return DEFAULT_WORLD_TEX_VRAM_CAP_MB


def _glb_has_color0(abs_path: str) -> bool:
    try:
        with open(abs_path, "rb") as f:
            hdr = f.read(12)
            if len(hdr) < 12 or hdr[:4] != b"glTF":
                return False
            ch = f.read(8)
            if len(ch) < 8:
                return False
            chunk_len, chunk_type = struct.unpack("<II", ch)
            if chunk_type != 0x4E4F534A or chunk_len <= 0 or chunk_len > 16 * 1024 * 1024:
                return False
            gltf = json.loads(f.read(chunk_len).decode("utf-8"))
        has_prim = False
        for mesh in gltf.get("meshes") or []:
            for prim in mesh.get("primitives") or []:
                has_prim = True
                if "COLOR_0" not in (prim.get("attributes") or {}):
                    return False
        return has_prim
    except Exception:
        return False


def _count_glbs_recursive(base_dir: str) -> int:
    if not os.path.isdir(base_dir):
        return 0
    count = 0
    stack = [base_dir]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif entry.is_file(follow_symlinks=False) and entry.name.lower().endswith(".glb"):
                            count += 1
                    except OSError:
                        pass
        except OSError:
            pass
    return count


def _measure_world_vn_assets() -> str:
    world_dir = os.path.join(REPO_ROOT, "assets", "world_vn")
    traffic_dir = os.path.join(REPO_ROOT, "assets", "models", "traffic")
    if not os.path.isdir(world_dir) and not os.path.isdir(traffic_dir):
        return ""

    world_glbs = _count_glbs_recursive(world_dir)
    traffic_glbs = _count_glbs_recursive(traffic_dir)

    pbr_count = 0
    est_vram_mb = 0.0
    tex_dir = os.path.join(world_dir, "textures")
    if os.path.isdir(tex_dir):
        try:
            with os.scandir(tex_dir) as it:
                for entry in it:
                    try:
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        nl = entry.name.lower()
                        if not nl.endswith((".png", ".jpg", ".jpeg")):
                            continue
                        pbr_count += 1
                        dims = _read_image_dims(entry.path)
                        if dims:
                            w, h = dims
                            est_vram_mb += (w * h * 1.333333) / (1024.0 * 1024.0)
                    except OSError:
                        pass
        except OSError:
            pass

    vram_cap_mb = _read_world_tex_vram_cap_mb()
    cap_str = (
        f"{vram_cap_mb:.0f}"
        if abs(vram_cap_mb - round(vram_cap_mb)) < 0.05
        else f"{vram_cap_mb:.1f}"
    )

    foliage_total = 0
    foliage_ao = 0
    foliage_dir = os.path.join(world_dir, "foliage")
    if os.path.isdir(foliage_dir):
        stack = [foliage_dir]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    for entry in it:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=False) and entry.name.lower().endswith(".glb"):
                                foliage_total += 1
                                if _glb_has_color0(entry.path):
                                    foliage_ao += 1
                        except OSError:
                            pass
            except OSError:
                pass

    return (
        f" | world_vn={world_glbs}glb+{traffic_glbs}traffic, "
        f"{pbr_count}pbr (~{est_vram_mb:.1f}/{cap_str}MB VRAM), "
        f"foliage_ao={foliage_ao}/{foliage_total}"
    )


def _read_game_constants_summary() -> str:
    gc_path = os.path.join(REPO_ROOT, "core", "GameConstants.gd")
    rev = "6.6"
    target_vram = 260.0
    max_vram = 300.0
    target_prims = 335000
    target_dc = 305
    if os.path.isfile(gc_path):
        try:
            with open(gc_path, "r", encoding="utf-8") as f:
                text = f.read()
            m_rev = re.search(
                r'const\s+MAP_STANDARD_REV\s*:\s*String\s*=\s*"([^"]+)"', text
            )
            if m_rev:
                rev = m_rev.group(1)
            m_tv = re.search(
                r"const\s+TARGET_VRAM_720P_MEDIUM_MB\s*:\s*float\s*=\s*([0-9.]+)", text
            )
            if m_tv:
                target_vram = float(m_tv.group(1))
            m_mv = re.search(
                r"const\s+MAX_VRAM_720P_WORLD_V2_MB\s*:\s*float\s*=\s*([0-9.]+)", text
            )
            if m_mv:
                max_vram = float(m_mv.group(1))
            m_tp = re.search(
                r"const\s+TARGET_PRIMITIVES_1P_SEG01_MEDIUM\s*:\s*int\s*=\s*([0-9]+)",
                text,
            )
            if m_tp:
                target_prims = int(m_tp.group(1))
            m_dc = re.search(
                r"const\s+TARGET_DRAW_CALLS_SEG01_MEDIUM\s*:\s*int\s*=\s*([0-9]+)",
                text,
            )
            if m_dc:
                target_dc = int(m_dc.group(1))
        except Exception:
            pass
    prims_k = target_prims // 1000
    return (
        f"Rev {rev} (med<={target_dc}DC/{prims_k}k/{target_vram:.0f}MB,"
        f" max {max_vram:.0f}MB)"
    )


def _measure_staging_status() -> str:
    staging_dir = os.path.join(REPO_ROOT, "_staging")
    total_bytes = 0
    if os.path.isdir(staging_dir):
        stack = [staging_dir]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    for entry in it:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=False):
                                total_bytes += entry.stat(follow_symlinks=False).st_size
                        except OSError:
                            pass
            except OSError:
                pass
    staging_mb = total_bytes / (1024.0 * 1024.0)
    base_str = f" | staging={staging_mb:.0f}MB"
    if staging_mb > STAGING_WARN_MB:
        return (
            f"{base_str} | STAGING_WARN={staging_mb:.0f}MB"
            f" (>{STAGING_WARN_MB:.0f}MB -> run tools/studio/cleanup_staging.py)"
        )
    return base_str


def _read_next_milestone() -> str:
    board = os.path.join(REPO_ROOT, "docs", "studio", "SPRINT_BOARD.md")
    if not os.path.isfile(board):
        return ""
    try:
        with open(board, "r", encoding="utf-8") as f:
            in_ready = False
            for line in f:
                s = line.strip()
                if s.startswith("## Ready"):
                    in_ready = True
                    continue
                if in_ready and s.startswith("## "):
                    break
                if in_ready and re.match(r"^(?:[-*]|\d+\.)\s+", s):
                    m = re.search(r"`(BSVN-[A-Za-z0-9-]+)`\s*\(`(v[0-9.]+)`\)", s)
                    if m:
                        return f" | next={m.group(1)} ({m.group(2)})"
                    item = re.sub(r"^(?:[-*]|\d+\.)\s+", "", s)
                    return f" | next={item[:60]}"
    except OSError:
        pass
    return ""


def _read_map_stage_status() -> str:
    mf = os.path.join(
        REPO_ROOT, "data", "routes", "rt01_saigon_dalat", "route_manifest.json"
    )
    if not os.path.isfile(mf):
        return ""
    try:
        with open(mf, "r", encoding="utf-8") as f:
            data = json.load(f)
        km = float(data.get("total_length_m", 0.0)) / 1000.0
        secs = data.get("sectors") or []
        co = (
            secs[-1].get("connector_out", {})
            if secs and isinstance(secs[-1], dict)
            else {}
        )
        s_out = float(co.get("s_m", km * 1000.0))
        return f" | rt01 {km:.2f}km (s={s_out:.0f}m)"
    except Exception:
        return ""


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        payload = {}

    workspaces = payload.get("workspacePaths") or []
    ws_note = ""
    norm_repo = os.path.normcase(os.path.normpath(REPO_ROOT))
    in_repo = any(
        os.path.normcase(os.path.normpath(str(w))) == norm_repo for w in workspaces
    )
    if workspaces and not in_repo:
        ws_note = f" Warn: workspace != {REPO_ROOT}."

    version = _read_version()
    git_info = _read_git_summary()
    size_info = _measure_mobile_size_status()
    world_info = _measure_world_vn_assets()
    map_info = _read_map_stage_status()
    staging_info = _measure_staging_status()
    next_info = _read_next_milestone()
    gc_info = _read_game_constants_summary()

    msg = (
        f"[Bus Simulator Viet Nam Studio active] v{version} | {git_info} | "
        f"{size_info}{world_info}{map_info}{staging_info}{next_info}.{ws_note} "
        f"ADR-0008 {gc_info} (SSOT: core/GameConstants.gd + MAP_PRODUCTION_STANDARD.md). "
        "Tier-1 Boot: docs/studio/{PROJECT_STATE.md,ARCHITECTURE_MAP.md,MAP_PRODUCTION_STANDARD.md}; "
        "Tier-2 on demand. Map km -> load skill vietnam-map-production (Stage A survey_evidence gated). "
        "0-Emoji, run_godot_guarded.ps1, 3-Pillar Read-Only QA."
    )
    out = {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}
    sys.stdout.write(json.dumps(out, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
