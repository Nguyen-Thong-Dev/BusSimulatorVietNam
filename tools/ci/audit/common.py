#!/usr/bin/env python3
"""Shared constants, file readers, and utility helpers for tools/ci/audit/."""

import hashlib
import json
import os
import re
import struct

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

EMOJI_RE = re.compile(
    r"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2300-\u23FF\u25A0-\u25FF\uFE0F]"
)
IMPORT_UID_RE = re.compile(r'^uid="(uid://[^"]+)"', re.MULTILINE)
COMPRESS_MODE2_RE = re.compile(r"^compress/mode=2\s*$", re.MULTILINE)
SOURCE_FILE_RE = re.compile(r'^source_file="res://([^"]+)"', re.MULTILINE)
SEG_NUM_RE = re.compile(r"(?i)seg_?(\d+)")

JPEG_SOF_MARKERS = {
    0xC0, 0xC1, 0xC2, 0xC3,
    0xC5, 0xC6, 0xC7,
    0xC9, 0xCA, 0xCB,
    0xCD, 0xCE, 0xCF,
}
TEXT_EXTS = (
    ".gd", ".json", ".gdshader", ".tscn", ".tres",
    ".md", ".cfg", ".yml", ".yaml", ".ps1", ".py",
)
FORBIDDEN_DLC_EXTS = (
    ".gd", ".gdc", ".gde", ".gdshader", ".gdextension", ".cs",
    ".dylib", ".so", ".dll", ".exe", ".py", ".sh", ".ps1",
)
FORBIDDEN_SECRET_EXTS = (".keystore", ".jks", ".p12", ".mobileprovision")
SKIP_DIRS = {".git", ".godot", "__pycache__", "_staging", "_archive", "build", "dist"}


def _read_image_dims(abs_path: str):
    """Pure-Python PNG/JPEG header dimension reader (zero PIL dependency)."""
    ext = os.path.splitext(abs_path)[1].lower()
    if ext == ".png":
        with open(abs_path, "rb") as f:
            hdr = f.read(24)
        if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
            width, height = struct.unpack(">II", hdr[16:24])
            return width, height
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
    return None


def _strip_gd_comment(line: str) -> str:
    """Strip trailing `# ...` comment while preserving `#` inside quotes."""
    in_quote = ""
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if in_quote:
            if ch == "\\":
                escaped = True
            elif ch == in_quote:
                in_quote = ""
        else:
            if ch in ("'", '"'):
                in_quote = ch
            elif ch == "#":
                return line[:idx]
    return line


def _strip_gd_comments(text: str) -> str:
    return "\n".join(_strip_gd_comment(ln) for ln in text.splitlines())


def _sha256_file(abs_path: str) -> str:
    h = hashlib.sha256()
    with open(abs_path, "rb") as f:
        while True:
            chunk = f.read(1048576)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _extract_seg_num(sector_id: str, rel: str = "") -> int:
    """Extract numeric segment index (seg_01 -> 1, seg_02 -> 2; 0 if absent)."""
    for candidate in (sector_id, os.path.basename(rel or "")):
        if not candidate:
            continue
        m = SEG_NUM_RE.search(str(candidate))
        if m:
            return int(m.group(1))
    return 0


def read_json_file(abs_path: str):
    """Load and parse a UTF-8 JSON file."""
    with open(abs_path, "r", encoding="utf-8") as f:
        return json.load(f)


def read_project_version(repo_root: str = REPO_ROOT) -> str:
    """Read config/version from project.godot, or empty string if absent."""
    proj_path = os.path.join(repo_root, "project.godot")
    if not os.path.isfile(proj_path):
        return ""
    try:
        with open(proj_path, "r", encoding="utf-8") as pf:
            for ln in pf:
                mv = re.match(r'^config/version="([^"]+)"', ln.strip())
                if mv:
                    return mv.group(1).strip()
    except OSError:
        return ""
    return ""


def read_glb_json_chunk(abs_path: str):
    """Read and parse only the JSON chunk header of a binary glTF (.glb) file."""
    try:
        with open(abs_path, "rb") as f:
            hdr = f.read(12)
            if len(hdr) < 12 or hdr[:4] != b"glTF":
                return None
            ch = f.read(8)
            if len(ch) < 8:
                return None
            chunk_len, chunk_type = struct.unpack("<II", ch)
            if chunk_type != 0x4E4F534A or chunk_len <= 0 or chunk_len > 16 * 1024 * 1024:
                return None
            return json.loads(f.read(chunk_len).decode("utf-8"))
    except Exception:
        return None


def is_archived_tool_rel(rel_path: str) -> bool:
    """Return True if a repo-relative POSIX path lives under tools/_archive/ or any _archive/ dir."""
    norm = rel_path.replace("\\", "/").strip("/")
    parts = norm.split("/")
    return "_archive" in parts
