#!/usr/bin/env python3
"""Staging Cleanup & Geo Archiver for Bus Simulator Viet Nam (ADR-0008 Rev 6.6).

Safe default --dry-run tool to reclaim space in _staging/ and
dist/dlc/*_desktop_qa.pck while protecting active sector geo evidence,
PBR sources, master .blend files, production DLC .pck, and latest QA sheets.
"""

from __future__ import annotations

import argparse, glob, json, os, re, shutil, sys, tempfile
from pathlib import Path
from typing import Any

MB = 1024.0 * 1024.0
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
VER_TAG_RE = re.compile(r"(?:^|_)v(\d)(\d)(\d+)(?:_|$)", re.IGNORECASE)
ROUND_RE = re.compile(r"(?:^|_)r(\d+)(?:_|$)", re.IGNORECASE)
SEG_SHORT_RE = re.compile(r"^(seg_\d+[a-z]*)", re.IGNORECASE)
PROJECT_VER_RE = re.compile(r'^\s*config/version\s*=\s*"(\d+)\.(\d+)\.(\d+)"', re.MULTILINE)

PROTECTED_STAGING_DIRS = ("world_vn_pbr_src", "terrain_pbr_src")
PROTECTED_GEO_SUBDIRS = ("dem_cache", "footprints_cache")
BLENDER_WORK_DIRS = ("cockpit_v2", "bluesky_45")
QA_DIR_RES = tuple(re.compile(p, re.I) for p in (r"^qa_", r"^km\d+", r"^v\d+_", r"^perf_", r"^rev\d+_", r"^blender_qa$"))
WVNQA_SUBDIR_RES = tuple(re.compile(p, re.I) for p in (r"^qa_", r"^v\d+_", r"^lookdev_"))
IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp")


def _norm_rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _path_stats(path: Path) -> tuple[int, int]:
    if not path.exists():
        return 0, 0
    if path.is_file() or path.is_symlink():
        try:
            return path.stat().st_size, 1
        except OSError:
            return 0, 0
    total, count = 0, 0
    for dp, _, fns in os.walk(path):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
                count += 1
            except OSError:
                pass
    return total, count


def _read_project_version(repo_root: Path) -> tuple[int, int, int] | None:
    pg = repo_root / "project.godot"
    if not pg.is_file():
        return None
    m = PROJECT_VER_RE.search(pg.read_text(encoding="utf-8", errors="ignore"))
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _extract_ver(name: str) -> tuple[int, int, int] | None:
    m = VER_TAG_RE.search(name)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _extract_round(name: str) -> int:
    rounds = [int(m.group(1)) for m in ROUND_RE.finditer(name)]
    return max(rounds) if rounds else 0


def _is_verified_archived(ev: dict[str, Any], repo_root: Path) -> bool:
    if ev.get("staging_archived") is not True or ev.get("dual_flank_verified") is not True:
        return False
    bp_rel = str(ev.get("blueprint_path") or "").replace("\\", "/").strip()
    if not bp_rel.startswith("docs/studio/blueprints/") or ".." in bp_rel or not (repo_root / bp_rel).is_file():
        return False
    samples = ev.get("streetview_sha256_samples")
    if not isinstance(samples, list) or len(samples) < 8:
        return False
    hashes = set()
    for item in samples:
        raw = item.get("sha256") if isinstance(item, dict) else (item if isinstance(item, str) else "")
        h = str(raw or "").strip().lower()
        if SHA256_RE.match(h):
            hashes.add(h)
    return len(hashes) >= 8


def _is_qa_top_dir(name: str) -> bool:
    if name in PROTECTED_STAGING_DIRS or name in BLENDER_WORK_DIRS or name in ("geo", "world_vn_qa"):
        return False
    return any(p.match(name) for p in QA_DIR_RES)


def _select_kept_qa(qa_names: list[str], cur_ver: tuple[int, int, int] | None, keep_n: int) -> tuple[set[str], set[tuple[int, int, int]]]:
    if keep_n <= 0:
        return set(), set()
    ver_dirs: dict[tuple[int, int, int], list[str]] = {}
    for name in qa_names:
        v = _extract_ver(name)
        if v is not None:
            ver_dirs.setdefault(v, []).append(name)
    sorted_vers = sorted(set(ver_dirs.keys()) | ({cur_ver} if cur_ver else set()), reverse=True)
    if cur_ver and cur_ver in sorted_vers:
        sorted_vers.remove(cur_ver)
        sorted_vers.insert(0, cur_ver)
    kept_vers = set(sorted_vers[:keep_n])
    kept_dirs: set[str] = set()
    for ver in kept_vers:
        dirs = ver_dirs.get(ver, [])
        if not dirs:
            continue
        tag = f"v{ver[0]}{ver[1]}{ver[2]}"
        qa_pref = [d for d in dirs if d.lower().startswith(f"qa_{tag}")]
        pool = qa_pref if qa_pref else dirs
        max_r = max((_extract_round(d) for d in pool), default=0)
        for d in pool:
            if (max_r > 0 and _extract_round(d) == max_r) or (max_r == 0 and "preview" not in d.lower()):
                kept_dirs.add(d)
    return kept_dirs, kept_vers


def _collect_geo_plan(repo_root: Path) -> dict[str, Any]:
    prot_sv, prot_sat, prot_pref = set(), set(), set()
    arch_sv, arch_sat, full_arch_pref = set(), set(), set()
    sector_status: dict[str, dict[str, int]] = {}

    for sp_str in sorted(glob.glob(str(repo_root / "data/routes/*/sectors/*.json"))):
        sp = Path(sp_str)
        try:
            data = json.loads(sp.read_text(encoding="utf-8"))
        except Exception:
            continue
        se = data.get("survey_evidence")
        if not isinstance(se, dict) or not se:
            continue
        sid = str(data.get("sector_id") or sp.stem).strip().lower()
        m_short = SEG_SHORT_RE.match(sid)
        short_seg = m_short.group(1).lower() if m_short else sid
        arch_c = unarch_c = unv_c = 0

        for ev in se.values():
            if not isinstance(ev, dict):
                continue
            sv_rel = str(ev.get("streetview_dir") or "").replace("\\", "/").strip().rstrip("/")
            sat_names = [os.path.basename(str(r).replace("\\", "/").strip()) for r in (ev.get("satellite_refs") or []) if str(r).strip()]
            if ev.get("staging_archived") is True and _is_verified_archived(ev, repo_root):
                arch_c += 1
                if sv_rel.startswith("_staging/geo/streetview_") and ".." not in sv_rel:
                    arch_sv.add(sv_rel)
                arch_sat.update(sat_names)
            else:
                if ev.get("staging_archived") is True:
                    unv_c += 1
                else:
                    unarch_c += 1
                if sv_rel:
                    prot_sv.add(sv_rel.lower())
                prot_sat.update(sn.lower() for sn in sat_names)
                prot_pref.update((short_seg, sid))

        sector_status[sid] = {"archived_entries": arch_c, "unarchived_entries": unarch_c, "unverified_entries": unv_c}
        if arch_c > 0 and unarch_c == 0 and unv_c == 0:
            full_arch_pref.update((short_seg, sid))

    full_arch_pref -= prot_pref
    targets = [repo_root / sv for sv in sorted(arch_sv) if sv.lower() not in prot_sv and (repo_root / sv).is_dir()]

    sat_dir = repo_root / "_staging/geo/satellite"
    if sat_dir.is_dir():
        planned = {sn for sn in arch_sat if sn.lower() not in prot_sat and (sat_dir / sn).is_file()}
        arch_res = [re.compile(rf"^(?:metric_|surface_)?{re.escape(p)}(?:_|\.)", re.I) for p in sorted(full_arch_pref)]
        prot_res = [re.compile(rf"^(?:metric_|surface_)?{re.escape(p)}(?:_|\.)", re.I) for p in sorted(prot_pref)]
        for entry in sorted(sat_dir.iterdir()):
            if entry.is_file() and entry.name.lower() not in prot_sat and entry.name not in planned:
                if not any(pr.match(entry.name) for pr in prot_res) and any(ar.match(entry.name) for ar in arch_res):
                    planned.add(entry.name)
        targets.extend(sat_dir / sn for sn in sorted(planned))

    return {"targets": targets, "protected_sv_dirs": sorted(prot_sv), "protected_sat_files": sorted(prot_sat), "sector_status": sector_status}


def _assert_safe_target(target: Path, repo_root: Path, forbidden: set[Path]) -> None:
    root_r = repo_root.resolve()
    tgt_r = target.resolve()
    stg_r, dlc_r = (root_r / "_staging").resolve(), (root_r / "dist/dlc").resolve()
    geo_r = (stg_r / "geo").resolve()
    is_desktop_pck = tgt_r.parent == dlc_r and tgt_r.name.lower().endswith("_desktop_qa.pck") and tgt_r.is_file()
    if not ((stg_r in tgt_r.parents) or is_desktop_pck):
        raise RuntimeError(f"SAFETY BLOCK: target outside allowed roots: {tgt_r}")
    if tgt_r in (root_r, stg_r, geo_r, geo_r / "satellite", geo_r / "streetview", dlc_r):
        raise RuntimeError(f"SAFETY BLOCK: refusing to delete root container: {tgt_r}")
    if tgt_r.parent == geo_r and tgt_r.suffix.lower() == ".json":
        raise RuntimeError(f"SAFETY BLOCK: refusing to delete _staging/geo/*.json: {tgt_r}")
    for prot in forbidden:
        pr = prot.resolve()
        if tgt_r == pr or pr in tgt_r.parents or tgt_r in pr.parents:
            raise RuntimeError(f"SAFETY BLOCK: target overlaps protected path {pr}: {tgt_r}")


def build_cleanup_plan(repo_root: Path, keep_qa_latest: int = 1, budget_mb: float = 650.0) -> dict[str, Any]:
    stg, dlc = repo_root / "_staging", repo_root / "dist/dlc"
    cur_ver = _read_project_version(repo_root)
    stg_before_b, _ = _path_stats(stg)

    qa_top = sorted(e.name for e in stg.iterdir() if e.is_dir() and _is_qa_top_dir(e.name)) if stg.is_dir() else []
    kept_qa, kept_vers = _select_kept_qa(qa_top, cur_ver, keep_qa_latest)
    kept_tags = {f"v{v[0]}{v[1]}{v[2]}".lower() for v in kept_vers}

    cats: dict[str, list[Path]] = {
        "old_qa_dirs": [stg / n for n in qa_top if n not in kept_qa],
        "old_world_vn_qa": [],
        "desktop_qa_pck": [e for e in sorted(dlc.iterdir()) if e.is_file() and e.name.lower().endswith("_desktop_qa.pck")] if dlc.is_dir() else [],
        "archived_geo_media": [],
        "blender_temp_backups": [],
    }

    wvnqa = stg / "world_vn_qa"
    if wvnqa.is_dir():
        for e in sorted(wvnqa.iterdir()):
            if e.is_dir() and any(p.match(e.name) for p in WVNQA_SUBDIR_RES):
                ev = _extract_ver(e.name)
                if ev is None or ev not in kept_vers:
                    cats["old_world_vn_qa"].append(e)
            elif e.is_file() and e.suffix.lower() in IMG_EXTS and not any(t in e.name.lower() for t in kept_tags):
                cats["old_world_vn_qa"].append(e)

    geo_info = _collect_geo_plan(repo_root)
    cats["archived_geo_media"] = geo_info["targets"]

    for bname in BLENDER_WORK_DIRS:
        bdir = stg / bname
        if not bdir.is_dir():
            continue
        for e in sorted(bdir.iterdir()):
            ln = e.name.lower()
            if e.is_file() and (ln.endswith(".blend1") or ln.endswith("_r1.blend") or ("_preview" in ln and ln.endswith(".glb"))):
                cats["blender_temp_backups"].append(e)
            elif e.is_dir() and ln == "qa_renders":
                cats["blender_temp_backups"].extend(f for f in sorted(e.iterdir()) if f.is_file() and f.suffix.lower() == ".png")

    forbidden: set[Path] = (
        {stg / d for d in PROTECTED_STAGING_DIRS}
        | {stg / "geo" / d for d in PROTECTED_GEO_SUBDIRS}
        | {stg / d for d in kept_qa}
        | {stg / b / "textures" for b in BLENDER_WORK_DIRS}
        | {repo_root / sv for sv in geo_info["protected_sv_dirs"]}
        | {stg / "geo/satellite" / fn for fn in geo_info["protected_sat_files"]}
    )

    cat_summary: dict[str, dict[str, Any]] = {}
    stg_rec = dlc_rec = 0
    all_targets: list[Path] = []
    seen: set[Path] = set()
    for cname, items in cats.items():
        cb = cf = 0
        cpaths: list[str] = []
        for tgt in items:
            res = tgt.resolve()
            if res in seen:
                continue
            _assert_safe_target(tgt, repo_root, forbidden)
            seen.add(res)
            sz, cnt = _path_stats(tgt)
            cb += sz
            cf += cnt
            cpaths.append(_norm_rel(tgt, repo_root))
            all_targets.append(tgt)
            if cname == "desktop_qa_pck":
                dlc_rec += sz
            else:
                stg_rec += sz
        cat_summary[cname] = {"entries": len(cpaths), "files": cf, "reclaim_mb": round(cb / MB, 2), "paths": cpaths}

    after_mb = round(max(0.0, (stg_before_b - stg_rec) / MB), 2)
    preserved = (
        [f"_staging/{d}" for d in PROTECTED_STAGING_DIRS if (stg / d).exists()]
        + [f"_staging/geo/{d}" for d in PROTECTED_GEO_SUBDIRS if (stg / "geo" / d).exists()]
        + [f"_staging/{d}" for d in sorted(kept_qa)]
        + [sv for sv in geo_info["protected_sv_dirs"] if (repo_root / sv).exists()]
    )
    if dlc.is_dir():
        preserved += [_norm_rel(p, repo_root) for p in sorted(dlc.glob("pack_*.pck")) if not p.name.lower().endswith("_desktop_qa.pck")]

    return {
        "latest_version": ".".join(map(str, cur_ver)) if cur_ver else "unknown",
        "kept_qa_dirs": sorted(kept_qa),
        "kept_version_tags": sorted(kept_tags),
        "staging_before_mb": round(stg_before_b / MB, 2),
        "staging_reclaim_mb": round(stg_rec / MB, 2),
        "dlc_reclaim_mb": round(dlc_rec / MB, 2),
        "total_before_mb": round((stg_before_b + dlc_rec) / MB, 2),
        "reclaim_mb": round((stg_rec + dlc_rec) / MB, 2),
        "projected_after_mb": after_mb,
        "budget_mb": round(budget_mb, 2),
        "budget_status": "OK" if after_mb <= budget_mb else "EXCEEDED",
        "categories": cat_summary,
        "preserved_dirs": preserved,
        "sector_status": geo_info["sector_status"],
        "_targets": all_targets,
        "_forbidden": forbidden,
    }


def execute_cleanup(plan: dict[str, Any], repo_root: Path, apply: bool) -> int:
    if not apply:
        return 0
    deleted = 0
    for tgt in plan["_targets"]:
        _assert_safe_target(tgt, repo_root, plan["_forbidden"])
        sz, _ = _path_stats(tgt)
        if tgt.is_dir() and not tgt.is_symlink():
            shutil.rmtree(tgt)
        elif tgt.exists() or tgt.is_symlink():
            tgt.unlink()
        deleted += sz
    return deleted


def _touch(path: Path, content: bytes = b"X" * 2048) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="bsvn_cleanup_test_") as tmp:
        root = Path(tmp)
        _touch(root / "project.godot", b'[application]\nconfig/version="0.2.24"\n')
        _touch(root / "docs/studio/blueprints/bp_ok.md", b"# Blueprint\n")
        samples = [{"file": f"s{i:02d}.png", "sha256": f"{i:064x}"} for i in range(1, 9)]
        sdir = root / "data/routes/rt01/sectors"
        sdir.mkdir(parents=True, exist_ok=True)
        for fn, sid, sv, sats, arch, samps in (
            ("seg_01_active.json", "seg_01_active", "_staging/geo/streetview_km01", ["seg_01_z17.jpg", "shared_tile.jpg"], False, samples),
            ("seg_03_done.json", "seg_03_done", "_staging/geo/streetview_seg_03_km01", ["seg_03_km01_z18.jpg", "shared_tile.jpg"], True, samples),
            ("seg_05_unv.json", "seg_05_unv", "_staging/geo/streetview_seg_05_km01", ["seg_05_km01_z18.jpg"], True, samples[:3]),
        ):
            payload = {"sector_id": sid, "survey_evidence": {"km01": {
                "blueprint_path": "docs/studio/blueprints/bp_ok.md", "streetview_dir": sv, "dual_flank_verified": True,
                "streetview_sha256_samples": samps, "satellite_refs": sats, "staging_archived": arch,
            }}}
            (sdir / fn).write_text(json.dumps(payload), encoding="utf-8")

        must_exist = [
            "_staging/geo/streetview_km01/s01.png", "_staging/geo/streetview_seg_05_km01/s01.png",
            "_staging/geo/satellite/seg_01_z17.jpg", "_staging/geo/satellite/shared_tile.jpg",
            "_staging/geo/satellite/seg_05_km01_z18.jpg", "_staging/geo/seg_03_real_geo.json",
            "_staging/geo/dem_cache/tile.tif", "_staging/geo/footprints_cache/fp.json",
            "_staging/world_vn_pbr_src/wall.png", "_staging/terrain_pbr_src/grass.png",
            "_staging/cockpit_v2/cockpit_v2.blend", "_staging/cockpit_v2/cockpit_v2_work.blend",
            "_staging/cockpit_v2/cockpit_v2_work_r2.blend", "_staging/cockpit_v2/textures/dash.png",
            "_staging/bluesky_45/bluesky_45_m01.blend", "_staging/bluesky_45/textures/body.png",
            "_staging/qa_v0224_r4/final.png", "_staging/qa_v0224_scen_r4/final_s.png",
            "_staging/world_vn_qa/v0224_latest_sheet.png", "dist/dlc/pack_rt01_saigon_dalat.pck",
        ]
        must_prune = [
            "_staging/geo/streetview_seg_03_km01/s01.png", "_staging/geo/satellite/seg_03_km01_z18.jpg",
            "_staging/geo/satellite/seg_03_km01_extra_z19.jpg", "_staging/geo/satellite/metric_seg_03_km01.png",
            "_staging/cockpit_v2/cockpit_v2.blend1", "_staging/cockpit_v2/cockpit_v2_r1.blend",
            "_staging/cockpit_v2/cockpit_v2_preview.glb", "_staging/bluesky_45/qa_renders/shot01.png",
            "_staging/qa_v0224_r2_visual/old.png", "_staging/qa_v0223/old.png", "_staging/perf_v025/p.png",
            "_staging/rev3_first_look/r.png", "_staging/blender_qa/b.png",
            "_staging/world_vn_qa/v0220_old_sheet.png", "dist/dlc/pack_rt01_saigon_dalat_desktop_qa.pck",
        ]
        for rel in must_exist + must_prune:
            _touch(root / rel)

        plan = build_cleanup_plan(root, keep_qa_latest=1, budget_mb=650.0)
        assert execute_cleanup(plan, root, apply=False) == 0, "dry-run must delete 0 bytes"
        assert all((root / r).exists() for r in must_exist + must_prune), "dry-run modified disk"
        assert execute_cleanup(plan, root, apply=True) > 0, "apply deleted 0 bytes"
        for rel in must_exist:
            assert (root / rel).exists(), f"PROTECTED PATH DELETED: {rel}"
        for rel in must_prune:
            assert not (root / rel).exists(), f"TARGET NOT PRUNED: {rel}"
        for bad in (root / "project.godot", root / "dist/dlc/pack_rt01_saigon_dalat.pck", root / "_staging/geo"):
            try:
                _assert_safe_target(bad, root, plan["_forbidden"])
                raise AssertionError(f"safety guard failed to block {bad}")
            except RuntimeError:
                pass

    print("[SELF-TEST] PASS: 7/7 invariants verified (unarchived geo, verified archived geo, unverified blocked, shared sat, PBR/blend, desktop_qa pck, dry-run=0B + containment)")
    return 0


def _print_report(plan: dict[str, Any], apply: bool, deleted_bytes: int) -> None:
    mode = "APPLY" if apply else "DRY-RUN"
    print(f"=== BSVN Staging Cleanup ({mode}) | project_version={plan['latest_version']} ===")
    print(f"Kept latest QA dirs : {', '.join(plan['kept_qa_dirs']) or '(none)'}")
    print(f"Kept version tags   : {', '.join(plan['kept_version_tags']) or '(none)'}")
    print("\n--- Reclaimable Breakdown by Category ---")
    for cname, info in plan["categories"].items():
        print(f"  {cname:22s}: {info['reclaim_mb']:8.2f} MB ({info['entries']:3d} entries, {info['files']:4d} files)")
    print("\n--- Sector Survey Archive Status ---")
    for sid, st in sorted(plan["sector_status"].items()):
        print(f"  {sid:28s}: archived={st['archived_entries']} unarchived={st['unarchived_entries']} unverified={st['unverified_entries']}")
    print("\n--- Preserved Critical Paths ---")
    for p in plan["preserved_dirs"]:
        print(f"  [KEEP] {p}")
    print(
        f"\n--- Storage Summary ---\n"
        f"  _staging/ before    : {plan['staging_before_mb']:8.2f} MB\n"
        f"  _staging/ reclaim   : {plan['staging_reclaim_mb']:8.2f} MB\n"
        f"  dist/dlc QA reclaim : {plan['dlc_reclaim_mb']:8.2f} MB\n"
        f"  Total reclaimable   : {plan['reclaim_mb']:8.2f} MB\n"
        f"  Projected _staging/ : {plan['projected_after_mb']:8.2f} MB (budget <= {plan['budget_mb']:.1f} MB)"
    )
    if apply:
        print(f"  Actually deleted    : {deleted_bytes / MB:8.2f} MB")
    print(f"[BUDGET] {plan['budget_status']} ({plan['projected_after_mb']:.2f} MB vs {plan['budget_mb']:.1f} MB)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Safe _staging/ and desktop QA .pck cleanup tool.")
    mode_grp = parser.add_mutually_exclusive_group()
    mode_grp.add_argument("--dry-run", action="store_true", help="Preview deletions without deleting (default).")
    mode_grp.add_argument("--apply", action="store_true", help="Execute planned deletions safely.")
    parser.add_argument("--keep-qa-latest", type=int, default=1, help="Number of latest versions' final QA sets to keep.")
    parser.add_argument("--budget-mb", type=float, default=650.0, help="Target max remaining _staging/ size in MB.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit machine-readable JSON summary.")
    parser.add_argument("--self-test", action="store_true", help="Run built-in tempdir unit tests and exit.")
    parser.add_argument("--repo-root", type=str, default=None, help="Override repository root path.")
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_test()

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[2]
    apply_mode = bool(args.apply) and not bool(args.dry_run)
    plan = build_cleanup_plan(repo_root, keep_qa_latest=args.keep_qa_latest, budget_mb=args.budget_mb)
    deleted_bytes = execute_cleanup(plan, repo_root, apply=apply_mode)

    if args.as_json:
        out = {k: v for k, v in plan.items() if not k.startswith("_")}
        out["mode"] = "apply" if apply_mode else "dry-run"
        out["deleted_mb"] = round(deleted_bytes / MB, 2)
        print(json.dumps(out, indent=2))
    else:
        _print_report(plan, apply=apply_mode, deleted_bytes=deleted_bytes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
