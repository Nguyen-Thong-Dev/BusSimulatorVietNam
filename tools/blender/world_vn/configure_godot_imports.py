#!/usr/bin/env python3
"""Configure Mobile VRAM ETC2/ASTC & Foliage LOD .import parameters strictly inside assets/world_vn/.

Matches Bus Simulator Viet Nam studio standards (TECH_CONTRACTS §3 / BUG-V017-002):
  - All 14 Square PoT textures in assets/world_vn/textures/*.import:
      compress/mode=2 (VRAM ETC2/ASTC + S3TC/BPTC), mipmaps/generate=true
      compress/normal_map=1 for *_normal.png
      mipmaps/limit=3 for vn_foliage_atlas_rgba.png (distant foliage silhouette preservation)
  - All 3 foliage GLBs in assets/world_vn/foliage/*.glb.import:
      meshes/generate_lods=false (prevents card collapse on MASK foliage)
"""

import os
import re

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
TEX_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "textures")
FOL_DIR = os.path.join(REPO_ROOT, "assets", "world_vn", "foliage")


def patch_param(text: str, key: str, value: str) -> str:
    pat = re.compile(rf"^{re.escape(key)}=.*$", re.MULTILINE)
    if pat.search(text):
        return pat.sub(f"{key}={value}", text)
    return text.rstrip() + f"\n{key}={value}\n"


def main():
    tex_updated = 0
    for fn in sorted(os.listdir(TEX_DIR)):
        if not fn.endswith(".import"):
            continue
        fp = os.path.join(TEX_DIR, fn)
        with open(fp, "r", encoding="utf-8") as f:
            txt = f.read()
        txt = patch_param(txt, "compress/mode", "2")
        txt = patch_param(txt, "mipmaps/generate", "true")
        if "_normal.png.import" in fn:
            txt = patch_param(txt, "compress/normal_map", "1")
        if fn == "vn_foliage_atlas_rgba.png.import":
            txt = patch_param(txt, "mipmaps/limit", "3")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(txt)
        tex_updated += 1

    fol_updated = 0
    for fn in sorted(os.listdir(FOL_DIR)):
        if not fn.endswith(".glb.import"):
            continue
        fp = os.path.join(FOL_DIR, fn)
        with open(fp, "r", encoding="utf-8") as f:
            txt = f.read()
        txt = patch_param(txt, "meshes/generate_lods", "false")
        with open(fp, "w", encoding="utf-8") as f:
            f.write(txt)
        fol_updated += 1

    print(f"[IMPORT CFG] Updated {tex_updated} texture .import files (VRAM compress/mode=2, mipmaps) & {fol_updated} foliage GLB .import files (generate_lods=false).")


if __name__ == "__main__":
    main()
