#!/usr/bin/env python3
"""Per-Sector & Adjacent-Pair VRAM Footprint Guard (pure Python stdlib, < 0.5s).

Computes unique World VN + Base Traffic PBR texture VRAM per sector and per adjacent
sector pair across all format_version==2 route manifests, reporting Top 5 texture-pulling
asset culprits whenever any sector or adjacent pair breaches WARN or FAIL ceilings.
"""

import json
import os
import time

from audit.common import REPO_ROOT, _read_image_dims, read_glb_json_chunk

SECTOR_VRAM_WARN_MB = 44.0
SECTOR_VRAM_FAIL_MB = 50.0
PAIR_VRAM_WARN_MB = 48.0
PAIR_VRAM_FAIL_MB = 54.0

VRAM_MIP_FACTOR = 1.333333
_CATALOG_MAP_KEYS = ("asset_catalog", "hero_glb_map", "batch_glb_map")
_SECTOR_ASSET_LIST_KEYS = ("buildings", "props", "foliage", "hero_placements", "hero_pois")


def _load_asset_glb_catalog(repo_root: str) -> dict:
    """Load asset_id -> repo-relative .glb path across base_props.json and all world_catalogs/*.json."""
    catalog = {}
    wc_dir = os.path.join(repo_root, "data", "world_catalogs")
    if not os.path.isdir(wc_dir):
        return catalog
    files = sorted(fn for fn in os.listdir(wc_dir) if fn.lower().endswith(".json"))
    # Load base_props.json first so route-specific catalogs can override if needed
    ordered = [fn for fn in files if fn.lower() == "base_props.json"] + [
        fn for fn in files if fn.lower() != "base_props.json"
    ]
    for fn in ordered:
        fp = os.path.join(wc_dir, fn)
        if not os.path.isfile(fp):
            continue
        try:
            data = json.load(open(fp, "r", encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict):
            continue
        for map_key in _CATALOG_MAP_KEYS:
            mp = data.get(map_key)
            if not isinstance(mp, dict):
                continue
            for aid, val in mp.items():
                if not isinstance(aid, str) or not isinstance(val, str):
                    continue
                s = val.strip()
                if s.startswith("res://"):
                    catalog[aid.strip()] = s[len("res://"):]
    return catalog


def _index_texture_vram_mb(repo_root: str) -> dict:
    """Index texture basename -> estimated VRAM MB using canonical (w * h * 1.333333) / 1 MiB formula."""
    tex_mb = {}
    tex_dirs = (
        os.path.join(repo_root, "assets", "world_vn", "textures"),
        os.path.join(repo_root, "assets", "models", "traffic"),
    )
    for tdir in tex_dirs:
        if not os.path.isdir(tdir):
            continue
        try:
            with os.scandir(tdir) as it:
                for entry in it:
                    if not entry.is_file(follow_symlinks=False):
                        continue
                    if not entry.name.lower().endswith((".png", ".jpg", ".jpeg")):
                        continue
                    try:
                        dims = _read_image_dims(entry.path)
                    except OSError:
                        dims = None
                    if dims:
                        w, h = dims
                        tex_mb[entry.name] = (w * h * VRAM_MIP_FACTOR) / (1024.0 * 1024.0)
        except OSError:
            continue
    return tex_mb


def _extract_glb_textures(abs_glb_path: str, known_textures: dict) -> set:
    """Return set of known texture basenames referenced in glTF images[].uri."""
    gltf = read_glb_json_chunk(abs_glb_path)
    if not isinstance(gltf, dict):
        return set()
    found = set()
    for img in gltf.get("images") or []:
        if not isinstance(img, dict):
            continue
        uri = str(img.get("uri") or "").strip()
        if not uri or uri.startswith("data:"):
            continue
        bname = os.path.basename(uri.replace("\\", "/"))
        if bname in known_textures:
            found.add(bname)
    return found


def _collect_sector_assets(sd: dict, catalog: dict) -> dict:
    """Collect asset_id -> rel_glb_path for every asset referenced by a sector JSON."""
    refs = {}
    for list_key in _SECTOR_ASSET_LIST_KEYS:
        items = sd.get(list_key)
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            aid = str(
                item.get("asset_type")
                or item.get("asset")
                or item.get("prop_type")
                or item.get("kind")
                or ""
            ).strip()
            glb_rel = catalog.get(aid) if aid else None
            if not glb_rel:
                raw_gp = str(item.get("glb_path") or item.get("asset_path") or "").strip()
                if raw_gp.startswith("res://") and raw_gp.lower().endswith(".glb"):
                    glb_rel = raw_gp[len("res://"):]
                    if not aid:
                        aid = os.path.splitext(os.path.basename(glb_rel))[0]
            if aid and glb_rel:
                refs[aid] = glb_rel

    vc = sd.get("verge_clutter")
    if isinstance(vc, dict) and vc.get("enabled") is True:
        for t in vc.get("types") or []:
            if isinstance(t, str):
                aid = t.strip()
                if aid and aid in catalog:
                    refs[aid] = catalog[aid]
    return refs


def _compute_top_culprits(asset_tex_map: dict, tex_mb: dict, limit: int = 5) -> list:
    """Rank assets by exclusive texture VRAM pulled (textures referenced only by that asset),
    then total texture VRAM pulled, returning formatted summary items."""
    ref_counts = {}
    for tset in asset_tex_map.values():
        for tname in tset:
            ref_counts[tname] = ref_counts.get(tname, 0) + 1

    ranked = []
    for aid, tset in asset_tex_map.items():
        if not tset:
            continue
        excl_mb = sum(tex_mb[t] for t in tset if ref_counts.get(t, 0) == 1)
        tot_mb = sum(tex_mb[t] for t in tset)
        ranked.append((excl_mb, tot_mb, len(tset), aid))

    ranked.sort(key=lambda r: (-r[0], -r[1], r[3]))
    out = []
    for excl_mb, tot_mb, tcnt, aid in ranked[:limit]:
        out.append({
            "asset": aid,
            "exclusive_mb": round(excl_mb, 2),
            "total_mb": round(tot_mb, 2),
            "textures": tcnt,
            "label": f"{aid}(excl={excl_mb:.2f}MB/tot={tot_mb:.2f}MB,{tcnt}tex)",
        })
    return out


def _resolve_sector_json_path(repo_root: str, route_dir: str, sec_entry: dict) -> str:
    for k in ("json_path", "data_path"):
        val = str(sec_entry.get(k) or "").strip()
        if val.startswith("res://"):
            return os.path.join(repo_root, *val[len("res://"):].split("/"))
    sid = str(sec_entry.get("id") or "").strip()
    if sid:
        return os.path.join(route_dir, "sectors", f"{sid}.json")
    return ""


def check_sector_vram_footprints(repo_root: str = REPO_ROOT, errors: list = None, warnings: list = None) -> dict:
    """Measure per-sector and adjacent-pair unique texture VRAM footprints across v2 route manifests."""
    t0 = time.perf_counter()
    if errors is None:
        errors = []
    if warnings is None:
        warnings = []

    catalog = _load_asset_glb_catalog(repo_root)
    tex_mb = _index_texture_vram_mb(repo_root)
    glb_tex_cache = {}

    routes_dir = os.path.join(repo_root, "data", "routes")
    sector_rows = []
    pair_rows = []
    routes_checked = 0

    if os.path.isdir(routes_dir):
        for rname in sorted(os.listdir(routes_dir)):
            rdir = os.path.join(routes_dir, rname)
            mfp = os.path.join(rdir, "route_manifest.json")
            if not os.path.isfile(mfp):
                continue
            try:
                mdata = json.load(open(mfp, "r", encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(mdata, dict) or int(mdata.get("format_version") or 0) != 2:
                continue

            routes_checked += 1
            route_id = str(mdata.get("id") or rname)
            raw_sectors = [s for s in (mdata.get("sectors") or []) if isinstance(s, dict)]
            raw_sectors.sort(key=lambda s: (int(s.get("index", 0)), str(s.get("id") or "")))

            route_sector_data = []
            for sec_entry in raw_sectors:
                sid = str(sec_entry.get("id") or "").strip()
                sp = _resolve_sector_json_path(repo_root, rdir, sec_entry)
                if not sp or not os.path.isfile(sp):
                    continue
                try:
                    sd = json.load(open(sp, "r", encoding="utf-8"))
                except Exception:
                    continue
                if not sid:
                    sid = str(sd.get("sector_id") or os.path.splitext(os.path.basename(sp))[0])

                asset_refs = _collect_sector_assets(sd, catalog)
                asset_tex_map = {}
                sec_textures = set()
                for aid, rel_glb in asset_refs.items():
                    if rel_glb not in glb_tex_cache:
                        abs_glb = os.path.join(repo_root, *rel_glb.split("/"))
                        glb_tex_cache[rel_glb] = _extract_glb_textures(abs_glb, tex_mb)
                    tset = glb_tex_cache[rel_glb]
                    asset_tex_map[aid] = tset
                    sec_textures |= tset

                sec_vram_mb = sum(tex_mb[t] for t in sec_textures)
                culprits = []
                if sec_vram_mb > SECTOR_VRAM_FAIL_MB:
                    status = "FAIL"
                    culprits = _compute_top_culprits(asset_tex_map, tex_mb, limit=5)
                    culp_str = ", ".join(c["label"] for c in culprits) or "none"
                    errors.append(
                        f"[SECTOR_VRAM] {route_id}/{sid} texture footprint {sec_vram_mb:.2f} MB "
                        f"({len(sec_textures)} tex, {len(asset_refs)} assets) > {SECTOR_VRAM_FAIL_MB:.0f} MB HARD FAIL. "
                        f"Top culprits: {culp_str}"
                    )
                elif sec_vram_mb > SECTOR_VRAM_WARN_MB:
                    status = "WARN"
                    culprits = _compute_top_culprits(asset_tex_map, tex_mb, limit=5)
                    culp_str = ", ".join(c["label"] for c in culprits) or "none"
                    warnings.append(
                        f"[SECTOR_VRAM] {route_id}/{sid} texture footprint {sec_vram_mb:.2f} MB "
                        f"({len(sec_textures)} tex, {len(asset_refs)} assets) > {SECTOR_VRAM_WARN_MB:.0f} MB WARN. "
                        f"Top culprits: {culp_str}"
                    )
                else:
                    status = "PASS"

                row = {
                    "route_id": route_id,
                    "sector_id": sid,
                    "asset_count": len(asset_refs),
                    "texture_count": len(sec_textures),
                    "vram_mb": round(sec_vram_mb, 2),
                    "status": status,
                    "top_culprits": culprits,
                }
                sector_rows.append(row)
                route_sector_data.append((sid, sec_textures, asset_tex_map))

            for idx in range(len(route_sector_data) - 1):
                sid_a, tex_a, amap_a = route_sector_data[idx]
                sid_b, tex_b, amap_b = route_sector_data[idx + 1]
                union_tex = tex_a | tex_b
                pair_mb = sum(tex_mb[t] for t in union_tex)
                pair_label = f"{sid_a} | {sid_b}"
                culprits = []
                if pair_mb > PAIR_VRAM_FAIL_MB or pair_mb > PAIR_VRAM_WARN_MB:
                    merged_amap = {}
                    for aid, tset in amap_a.items():
                        merged_amap[f"{sid_a}:{aid}" if aid not in amap_b else aid] = tset
                    for aid, tset in amap_b.items():
                        if aid not in amap_a:
                            merged_amap[f"{sid_b}:{aid}"] = tset
                    culprits = _compute_top_culprits(merged_amap, tex_mb, limit=5)

                if pair_mb > PAIR_VRAM_FAIL_MB:
                    status = "FAIL"
                    culp_str = ", ".join(c["label"] for c in culprits) or "none"
                    errors.append(
                        f"[SECTOR_VRAM] Adjacent pair ({pair_label}) texture footprint {pair_mb:.2f} MB "
                        f"({len(union_tex)} unique tex) > {PAIR_VRAM_FAIL_MB:.0f} MB HARD FAIL. "
                        f"Top culprits: {culp_str}"
                    )
                elif pair_mb > PAIR_VRAM_WARN_MB:
                    status = "WARN"
                    culp_str = ", ".join(c["label"] for c in culprits) or "none"
                    warnings.append(
                        f"[SECTOR_VRAM] Adjacent pair ({pair_label}) texture footprint {pair_mb:.2f} MB "
                        f"({len(union_tex)} unique tex) > {PAIR_VRAM_WARN_MB:.0f} MB WARN. "
                        f"Top culprits: {culp_str}"
                    )
                else:
                    status = "PASS"

                pair_rows.append({
                    "route_id": route_id,
                    "pair": pair_label,
                    "texture_count": len(union_tex),
                    "vram_mb": round(pair_mb, 2),
                    "status": status,
                    "top_culprits": culprits,
                })

    max_sec = max(sector_rows, key=lambda r: r["vram_mb"]) if sector_rows else None
    max_pair = max(pair_rows, key=lambda r: r["vram_mb"]) if pair_rows else None
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    return {
        "routes_checked": routes_checked,
        "sectors": sector_rows,
        "pairs": pair_rows,
        "max_sector_mb": max_sec["vram_mb"] if max_sec else 0.0,
        "max_sector_id": max_sec["sector_id"] if max_sec else "none",
        "max_pair_mb": max_pair["vram_mb"] if max_pair else 0.0,
        "max_pair_label": max_pair["pair"] if max_pair else "none",
        "elapsed_ms": elapsed_ms,
    }
