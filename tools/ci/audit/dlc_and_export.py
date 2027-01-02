#!/usr/bin/env python3
"""3-Tier Mobile Size Budget, Asset-Only DLC Policy, World Catalogs & Export Presets Audit."""

import fnmatch
import json
import os
import re

from audit.common import FORBIDDEN_DLC_EXTS, REPO_ROOT

# ADR-0002 + ADR-0007 Three-Tier Mobile Size Traffic Light
SIZE_GREEN_MAX_MB = 100.0
SIZE_AMBER_MAX_MB = 125.0
SIZE_HARD_FAIL_MB = 150.0
EXPORTED_ASSETS_HARD_FAIL_MB = 115.0
DLC_OFFLOADED_HARD_FAIL_MB = 1800.0
RUNTIME_OVERHEAD_EST_MB = 25.0

DLC_PACK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
DLC_ROUTE_PREFIX_RE = re.compile(r"(?:^|_)(rt\d+)(?:_|$)", re.IGNORECASE)
WORLD_CATALOG_PATH_MAPS = ("asset_catalog", "hero_glb_map", "batch_glb_map")

REQUIRED_EMPTY_SIGNING_PLACEHOLDERS = (
    'application/app_store_team_id=""',
    'keystore/debug=""',
    'keystore/debug_user=""',
    'keystore/debug_password=""',
    'keystore/release=""',
    'keystore/release_user=""',
    'keystore/release_password=""',
)


def _read_export_exclude_filters(export_presets_path: str) -> list:
    """Read comma-separated exclude_filter glob lists from every preset in export_presets.cfg."""
    preset_filters = []
    if not os.path.isfile(export_presets_path):
        return preset_filters
    try:
        with open(export_presets_path, "r", encoding="utf-8") as epf:
            for raw_ln in epf:
                m = re.match(r'^exclude_filter="([^"]*)"$', raw_ln.strip())
                if not m:
                    continue
                pats = [p.strip().replace("\\", "/").lower() for p in m.group(1).split(",") if p.strip()]
                preset_filters.append(pats)
    except OSError:
        return []
    return preset_filters


def _is_dlc_offloaded_asset(rel_fp_lower: str, preset_filters: list) -> bool:
    """Return True if an asset path is excluded from Base export across all mobile presets."""
    if not preset_filters:
        return False
    return all(
        any(fnmatch.fnmatchcase(rel_fp_lower, pat) for pat in pats)
        for pats in preset_filters
    )


def _check_mobile_size_budget(errors: list, warnings: list, repo_root: str = REPO_ROOT) -> dict:
    assets_dir = os.path.join(repo_root, "assets")
    preset_filters = _read_export_exclude_filters(os.path.join(repo_root, "export_presets.cfg"))
    exported_bytes = 0
    dlc_offloaded_bytes = 0
    staging_bytes = 0
    if os.path.isdir(assets_dir):
        for root, dirs, files in os.walk(assets_dir):
            rel_root = os.path.relpath(root, repo_root).replace("\\", "/").lower()
            is_packs = rel_root == "assets/packs" or rel_root.startswith("assets/packs/")
            is_staging = rel_root == "assets/models/buses/staging" or rel_root.startswith(
                "assets/models/buses/staging/"
            )
            if not is_staging and (
                rel_root.endswith("/qa_renders")
                or "/qa_renders/" in rel_root
                or (rel_root.endswith("/staging") and rel_root != "assets/models/buses/staging")
            ):
                errors.append(
                    f"[STAGING_HYGIENE] Forbidden QA render/staging directory inside assets/: {rel_root} (ADR-0007)"
                )
            for fn in files:
                if fn.endswith(".import") or fn == ".gdignore":
                    continue
                fp = os.path.join(root, fn)
                try:
                    sz = os.path.getsize(fp)
                except OSError:
                    continue
                if is_packs:
                    continue
                if is_staging:
                    staging_bytes += sz
                    continue
                rel_fp_lower = f"{rel_root}/{fn.lower()}"
                if _is_dlc_offloaded_asset(rel_fp_lower, preset_filters):
                    dlc_offloaded_bytes += sz
                else:
                    exported_bytes += sz

    exported_mb = exported_bytes / (1024.0 * 1024.0)
    dlc_offloaded_mb = dlc_offloaded_bytes / (1024.0 * 1024.0)
    staging_mb = staging_bytes / (1024.0 * 1024.0)

    if dlc_offloaded_mb >= DLC_OFFLOADED_HARD_FAIL_MB:
        errors.append(
            f"[SIZE_BUDGET] DLC-offloaded assets {dlc_offloaded_mb:.2f} MB >= "
            f"{DLC_OFFLOADED_HARD_FAIL_MB:.0f} MB hard cap (ADR-0002). Split into multiple <1.8 GiB .pck packs."
        )

    last_ipa_mb = None
    apps_path = os.path.join(repo_root, "apps.json")
    if os.path.isfile(apps_path):
        try:
            with open(apps_path, "r", encoding="utf-8") as af:
                apps_data = json.load(af)
            apps = apps_data.get("apps") or []
            if apps and isinstance(apps[0].get("size"), (int, float)):
                last_ipa_mb = float(apps[0]["size"]) / (1024.0 * 1024.0)
        except Exception:
            pass

    est_base_mb = max(last_ipa_mb if last_ipa_mb is not None else 0.0, exported_mb + RUNTIME_OVERHEAD_EST_MB)
    if est_base_mb >= SIZE_HARD_FAIL_MB or exported_mb >= EXPORTED_ASSETS_HARD_FAIL_MB:
        tier = "HARD_FAIL"
        errors.append(
            f"[SIZE_BUDGET] Estimated Base mobile package {est_base_mb:.2f} MB (assets={exported_mb:.2f} MB) "
            f"breaches 150 MB hard cap (ADR-0002). Offload routes/fleets to Asset-Only .pck in assets/packs/."
        )
    elif est_base_mb >= SIZE_AMBER_MAX_MB:
        tier = "RED_OFFLOAD_DLC"
        warnings.append(
            f"[SIZE_BUDGET] RED tier ({est_base_mb:.2f} MB >= 125 MB): mandatory Asset-Only .pck DLC offload required "
            "before adding further base assets (ADR-0007)."
        )
    elif est_base_mb >= SIZE_GREEN_MAX_MB:
        tier = "AMBER_PLAN_DLC"
        warnings.append(
            f"[SIZE_BUDGET] AMBER tier ({est_base_mb:.2f} MB >= 100 MB): plan Asset-Only .pck split for upcoming routes/coaches."
        )
    else:
        tier = "GREEN"

    if staging_bytes > 0:
        errors.append(
            f"[STAGING_HYGIENE] Non-empty staging payload ({staging_mb:.2f} MB) found inside "
            "assets/models/buses/staging/ (ADR-0007: relocate raw Blender/QA files to gitignored _staging/)."
        )

    return {
        "exported_mb": exported_mb,
        "dlc_offloaded_mb": dlc_offloaded_mb,
        "staging_mb": staging_mb,
        "last_ipa_mb": last_ipa_mb,
        "est_base_mb": est_base_mb,
        "tier": tier,
    }


def _validate_catalog_res_path(val: str, rel: str, ctx: str, errors: list) -> None:
    s = val.strip()
    if not s.startswith("res://") or len(s) <= 6:
        errors.append(f"[WORLD_CATALOG] {rel} ({ctx}) must be a valid res:// asset path, got {val!r}.")
        return
    if ".." in s or "\\" in s:
        errors.append(f"[WORLD_CATALOG] {rel} ({ctx}) contains unsafe path traversal/backslash: {val!r}.")
        return
    low = s.lower()
    if any(low.endswith(ext) for ext in FORBIDDEN_DLC_EXTS):
        errors.append(f"[WORLD_CATALOG] {rel} ({ctx}) references forbidden code/shader/binary asset: {val!r}.")


def _scan_catalog_extra_paths(obj, rel: str, path_ctx: str, errors: list) -> None:
    if isinstance(obj, str):
        low = obj.strip().lower()
        if low.startswith("res://"):
            _validate_catalog_res_path(obj, rel, path_ctx, errors)
        elif low.startswith("user://"):
            errors.append(f"[WORLD_CATALOG] {rel} ({path_ctx}) cannot reference user:// path: {obj!r}.")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_catalog_extra_paths(item, rel, f"{path_ctx}[{idx}]", errors)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _scan_catalog_extra_paths(v, rel, f"{path_ctx}.{k}", errors)


def _check_world_catalogs_and_dlc_policy(errors: list, repo_root: str = REPO_ROOT) -> int:
    """Enforce v0.2.9 Data-Driven World Catalogs, 1-Route-1-Pack DLC policy, and export exclusion."""
    catalogs_checked = 0
    wc_dir = os.path.join(repo_root, "data", "world_catalogs")
    if os.path.isdir(wc_dir):
        seen_catalog_ids = {}
        for fn in sorted(os.listdir(wc_dir)):
            if not fn.lower().endswith(".json"):
                continue
            fp = os.path.join(wc_dir, fn)
            if not os.path.isfile(fp):
                continue
            rel = os.path.relpath(fp, repo_root).replace("\\", "/")
            catalogs_checked += 1
            try:
                with open(fp, "r", encoding="utf-8") as cf:
                    data = json.load(cf)
            except Exception as exc:
                errors.append(f"[WORLD_CATALOG] Failed parsing {rel}: {exc}")
                continue
            if not isinstance(data, dict):
                errors.append(f"[WORLD_CATALOG] {rel} root JSON value must be an object.")
                continue
            sv = data.get("schema_version")
            if not isinstance(sv, int) or isinstance(sv, bool) or sv < 1:
                errors.append(f"[WORLD_CATALOG] {rel} requires integer schema_version >= 1 (got {sv!r}).")
            cid = data.get("catalog_id")
            if not isinstance(cid, str) or not cid.strip():
                errors.append(f"[WORLD_CATALOG] {rel} missing non-empty string 'catalog_id'.")
            else:
                clean_cid = cid.strip()
                if clean_cid in seen_catalog_ids:
                    errors.append(
                        f"[WORLD_CATALOG] Duplicate catalog_id '{clean_cid}' across {seen_catalog_ids[clean_cid]} and {rel}."
                    )
                else:
                    seen_catalog_ids[clean_cid] = rel

            for map_key in WORLD_CATALOG_PATH_MAPS:
                if map_key not in data:
                    continue
                mp = data.get(map_key)
                if not isinstance(mp, dict):
                    errors.append(f"[WORLD_CATALOG] {rel} '{map_key}' must be a JSON object.")
                    continue
                for ak, av in mp.items():
                    if not isinstance(ak, str) or not ak.strip():
                        errors.append(f"[WORLD_CATALOG] {rel} '{map_key}' has empty/non-string key {ak!r}.")
                    if not isinstance(av, str):
                        errors.append(f"[WORLD_CATALOG] {rel} '{map_key}.{ak}' must be a res:// string path.")
                    else:
                        _validate_catalog_res_path(av, rel, f"{map_key}.{ak}", errors)

            for k, v in data.items():
                if k in WORLD_CATALOG_PATH_MAPS:
                    continue
                _scan_catalog_extra_paths(v, rel, str(k), errors)

    dlc_path = os.path.join(repo_root, "dlc_manifest.json")
    if os.path.isfile(dlc_path):
        try:
            with open(dlc_path, "r", encoding="utf-8") as df:
                dlc_data = json.load(df)
        except Exception as exc:
            errors.append(f"[DLC_POLICY] Failed parsing dlc_manifest.json: {exc}")
            dlc_data = None
        if isinstance(dlc_data, dict):
            packs = dlc_data.get("packs")
            if not isinstance(packs, list):
                errors.append("[DLC_POLICY] dlc_manifest.json 'packs' must be a JSON array.")
            else:
                seen_pack_ids = set()
                seen_route_ids = set()
                seen_route_keys = {}
                for idx, p in enumerate(packs):
                    if not isinstance(p, dict):
                        errors.append(f"[DLC_POLICY] dlc_manifest.json packs[{idx}] must be an object.")
                        continue
                    pid = str(p.get("id") or "").strip()
                    if not pid or not DLC_PACK_ID_RE.match(pid):
                        errors.append(f"[DLC_POLICY] dlc_manifest.json packs[{idx}] has invalid pack id {pid!r}.")
                        continue
                    if pid in seen_pack_ids:
                        errors.append(f"[DLC_POLICY] Duplicate pack id '{pid}' in dlc_manifest.json.")
                    seen_pack_ids.add(pid)
                    kind = str(p.get("kind") or "").strip().lower()
                    if kind == "route":
                        if pid in seen_route_ids:
                            errors.append(f"[DLC_POLICY] Duplicate route pack id '{pid}' in dlc_manifest.json.")
                        seen_route_ids.add(pid)
                        rm = DLC_ROUTE_PREFIX_RE.search(pid)
                        rkey = rm.group(1).lower() if rm else pid.lower()
                        if rkey in seen_route_keys and seen_route_keys[rkey] != pid:
                            errors.append(
                                f"[DLC_POLICY] 1-route-1-pack violation in dlc_manifest.json: "
                                f"route '{rkey}' has multiple packs ('{seen_route_keys[rkey]}', '{pid}')."
                            )
                        else:
                            seen_route_keys[rkey] = pid
                    if "depends_on" in p:
                        raw_deps = p.get("depends_on")
                        if not isinstance(raw_deps, list):
                            errors.append(
                                f"[DLC_POLICY] Pack '{pid}' in dlc_manifest.json has non-list depends_on: {raw_deps!r}."
                            )
                        else:
                            for dep in raw_deps:
                                if not isinstance(dep, str) or not DLC_PACK_ID_RE.match(dep):
                                    errors.append(
                                        f"[DLC_POLICY] Pack '{pid}' in dlc_manifest.json has invalid depends_on id: {dep!r}."
                                    )
                                elif dep == pid:
                                    errors.append(
                                        f"[DLC_POLICY] Pack '{pid}' in dlc_manifest.json cannot depend on itself."
                                    )

    ep_path = os.path.join(repo_root, "export_presets.cfg")
    if os.path.isfile(ep_path):
        try:
            with open(ep_path, "r", encoding="utf-8") as epf:
                ep_lines = [ln.strip() for ln in epf.read().splitlines() if ln.strip()]
            wc_excl_count = sum(
                1
                for ln in ep_lines
                if ln.startswith("exclude_filter=") and "data/world_catalogs/rt*.json" in ln
            )
            if wc_excl_count < 2:
                errors.append(
                    f"[EXPORT_PRESETS] Expected 'data/world_catalogs/rt*.json' in both iOS & Android "
                    f"exclude_filter lines (>=2), found {wc_excl_count}"
                )
        except OSError as exc:
            errors.append(f"[EXPORT_PRESETS] Failed checking world_catalogs exclude_filter: {exc}")

    return catalogs_checked


def _check_android_export_permissions(ep_text: str, errors: list) -> None:
    """Enforce that Android [preset.1.options] explicitly enables INTERNET & ACCESS_NETWORK_STATE
    so Godot's exported AndroidManifest.xml allows HTTPS DLC downloads."""
    in_android_opts = False
    found_android_opts = False
    opts = {}
    for raw_ln in ep_text.splitlines():
        ln = raw_ln.strip()
        if not ln or ln.startswith("#") or ln.startswith(";"):
            continue
        if ln.startswith("[") and ln.endswith("]"):
            sec = ln[1:-1].strip()
            in_android_opts = sec == "preset.1.options"
            if in_android_opts:
                found_android_opts = True
            continue
        if in_android_opts and "=" in ln:
            k, v = ln.split("=", 1)
            opts[k.strip()] = v.strip()

    if not found_android_opts:
        errors.append(
            "[EXPORT_PRESETS] Missing [preset.1.options] (Android) section in export_presets.cfg"
        )
        return

    for req_key in ("permissions/internet", "permissions/access_network_state"):
        val = opts.get(req_key)
        if val != "true":
            errors.append(
                f"[EXPORT_PRESETS] Android [preset.1.options] must set {req_key}=true "
                f"(found {val!r}); required for Android HTTPS DLC downloads"
            )


def check_export_presets_file(repo_root: str, errors: list) -> None:
    """Verify export_presets.cfg Android permissions, staging exclusions, and 7 empty signing placeholders."""
    export_presets_path = os.path.join(repo_root, "export_presets.cfg")
    if not os.path.isfile(export_presets_path):
        return
    try:
        with open(export_presets_path, "r", encoding="utf-8") as epf:
            ep_text = epf.read()
        ep_lines = [ln.strip() for ln in ep_text.splitlines() if ln.strip()]
        _check_android_export_permissions(ep_text, errors)
        staging_excl_count = sum(
            1
            for ln in ep_lines
            if ln.startswith("exclude_filter=") and "assets/models/buses/staging/*" in ln
        )
        if staging_excl_count < 2:
            errors.append(
                f"[EXPORT_PRESETS] Expected 'assets/models/buses/staging/*' in both iOS & Android "
                f"exclude_filter lines (>=2), found {staging_excl_count}"
            )
        for req_empty in REQUIRED_EMPTY_SIGNING_PLACEHOLDERS:
            key_prefix = req_empty.split("=", 1)[0] + "="
            matching = [ln for ln in ep_lines if ln.startswith(key_prefix)]
            if len(matching) != 1 or matching[0] != req_empty:
                errors.append(
                    f"[EXPORT_PRESETS] Signing credential placeholder mismatch for {key_prefix} "
                    f"(expected exact 1 empty occurrence '{req_empty}', found {matching})"
                )
    except OSError as exc:
        errors.append(f"[EXPORT_PRESETS] Failed reading export_presets.cfg: {exc}")
