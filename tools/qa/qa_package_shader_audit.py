#!/usr/bin/env python3
"""Pillar 1 (qa-code-auditor) Standalone Shader, Mobile-Only, Audio DSP & Package Audit CLI.

Usage:
  python -B tools/qa/qa_package_shader_audit.py [--base-ref HEAD] [--out-json <path>]

Runs:
  - Shader Portability Gate (Metal iOS + Adreno/Mali GLES3 pow/hash/smoothstep/sampler/varying)
  - Mobile-Only Compliance Gate (Zero-PC-Branch, export_presets.cfg, local .pck SHA-256, apps.json)
  - Audio DSP & Container Integrity Gate (WAV PCM peak/DC/RMS/loop + Ogg Vorbis framing)
  - Export Presets Signing/Permissions & 3-Tier Mobile Size Traffic Light
  - GitHub Workflows Inspection (Android aapt2/INTERNET/arm64-v8a & iOS unsigned IPA/SideStore)
  - Shared-Engine Blast Radius Detection (required seg_prev regressions for Pillar 4)
"""

import argparse
import datetime
import json
import os
import re
import subprocess
import sys

_TOOLS_QA_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.abspath(os.path.join(_TOOLS_QA_DIR, "..", ".."))
_TOOLS_CI_DIR = os.path.join(_REPO_ROOT, "tools", "ci")
if _TOOLS_CI_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_CI_DIR)

from audit.audio_dsp_guard import check_audio_dsp  # noqa: E402
from audit.common import read_project_version  # noqa: E402
from audit.dlc_and_export import (  # noqa: E402
    _check_mobile_size_budget,
    check_export_presets_file,
)
from audit.shader_and_mobile_guard import (  # noqa: E402
    SHADER_MAX_SAMPLERS,
    SHADER_MAX_VARYINGS,
    check_mobile_only_compliance,
    check_shader_portability,
    detect_shared_engine_blast_radius,
)

_FORBIDDEN_DESKTOP_EXPORT_RE = re.compile(
    r"""--export-(?:release|debug|pack)\s+["']?(?:Windows|Linux|macOS|Mac\s*OS|OSX|Web|HTML5)""",
    re.IGNORECASE,
)


def _read_text(path: str, errors: list, label: str) -> str:
    if not os.path.isfile(path):
        errors.append(f"[WORKFLOW_AUDIT] Missing required workflow file: {label}")
        return ""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except OSError as exc:
        errors.append(f"[WORKFLOW_AUDIT] Failed reading {label}: {exc}")
        return ""


def _check_workflows(repo_root: str, errors: list, warnings: list) -> dict:
    """Verify Android APK and iOS SideStore workflows and ban desktop export jobs."""
    wf_dir = os.path.join(repo_root, ".github", "workflows")
    android_rel = ".github/workflows/build-android-apk.yml"
    ios_rel = ".github/workflows/build-ios-sidestore.yml"
    err_before = len(errors)

    android_txt = _read_text(os.path.join(repo_root, android_rel), errors, android_rel)
    android_checks = {
        "aapt2_present": "aapt2" in android_txt and "dump permissions" in android_txt,
        "internet_perm_checked": "android.permission.INTERNET" in android_txt,
        "net_state_perm_checked": "android.permission.ACCESS_NETWORK_STATE" in android_txt,
        "arm64_v8a_referenced": "arm64-v8a" in android_txt or "arm64" in android_txt,
        "android_export_release": '--export-release "Android"' in android_txt,
        "base_size_gate_150mb": "157286400" in android_txt,
    }
    if android_txt:
        for key, ok in android_checks.items():
            if not ok:
                errors.append(f"[WORKFLOW_AUDIT] {android_rel} failed check: {key}")

    ios_txt = _read_text(os.path.join(repo_root, ios_rel), errors, ios_rel)
    ios_checks = {
        "unsigned_code_sign_off": "CODE_SIGNING_ALLOWED=NO" in ios_txt,
        "unsigned_ipa_artifact": "unsigned.ipa" in ios_txt,
        "ios_arm64_iphoneos": "-sdk iphoneos" in ios_txt and "-arch arm64" in ios_txt,
        "sidestore_apps_json": "apps.json" in ios_txt and "raw.githubusercontent.com" in ios_txt,
        "ios_export_release": '--export-release "iOS"' in ios_txt,
        "base_size_gate_150mb": "157286400" in ios_txt,
    }
    if ios_txt:
        for key, ok in ios_checks.items():
            if not ok:
                errors.append(f"[WORKFLOW_AUDIT] {ios_rel} failed check: {key}")

    desktop_export_hits = []
    workflows_scanned = 0
    if os.path.isdir(wf_dir):
        for fn in sorted(os.listdir(wf_dir)):
            if not fn.lower().endswith((".yml", ".yaml")):
                continue
            workflows_scanned += 1
            fp = os.path.join(wf_dir, fn)
            rel = f".github/workflows/{fn}"
            try:
                content = open(fp, "r", encoding="utf-8").read()
            except OSError as exc:
                warnings.append(f"[WORKFLOW_AUDIT] Could not read {rel}: {exc}")
                continue
            for idx, ln in enumerate(content.splitlines(), 1):
                if _FORBIDDEN_DESKTOP_EXPORT_RE.search(ln):
                    hit = f"{rel}:{idx}: {ln.strip()}"
                    desktop_export_hits.append(hit)
                    errors.append(
                        f"[WORKFLOW_AUDIT] Forbidden desktop export command found: {hit}"
                    )

    return {
        "workflows_scanned": workflows_scanned,
        "android_checks": android_checks,
        "ios_checks": ios_checks,
        "desktop_export_hits": desktop_export_hits,
        "workflow_errors": len(errors) - err_before,
    }


def _collect_changed_files(repo_root: str, base_ref: str, warnings: list) -> tuple:
    """Return sorted changed + untracked repo-relative paths against base_ref."""
    changed = set()
    git_ok = True

    def _run_git(args: list) -> list:
        nonlocal git_ok
        try:
            proc = subprocess.run(
                ["git"] + args,
                cwd=repo_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=15,
                check=False,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            git_ok = False
            warnings.append(f"[BLAST_RADIUS] git {' '.join(args)} failed: {exc}")
            return []
        if proc.returncode != 0:
            git_ok = False
            stderr_line = (proc.stderr or "").strip().splitlines()[:1]
            detail = stderr_line[0] if stderr_line else f"exit={proc.returncode}"
            warnings.append(f"[BLAST_RADIUS] git {' '.join(args)} returned {detail}")
            return []
        return [ln.strip().replace("\\", "/") for ln in proc.stdout.splitlines() if ln.strip()]

    for rel in _run_git(["diff", "--name-only", base_ref]):
        changed.add(rel)
    for rel in _run_git(["ls-files", "--others", "--exclude-standard"]):
        changed.add(rel)
    return sorted(changed), git_ok


def run_audit(repo_root: str, base_ref: str) -> dict:
    """Run all Pillar 1 package, shader, mobile-only, audio DSP, workflow, and blast-radius gates."""
    errors = []
    warnings = []

    project_version = read_project_version(repo_root)
    shader_stats = check_shader_portability(repo_root, errors, warnings)
    mobile_stats = check_mobile_only_compliance(repo_root, errors, warnings)
    audio_stats = check_audio_dsp(repo_root, errors, warnings)

    export_err_before = len(errors)
    check_export_presets_file(repo_root, errors)
    export_preset_errors = len(errors) - export_err_before

    size_stats = _check_mobile_size_budget(errors, warnings, repo_root=repo_root)
    workflow_stats = _check_workflows(repo_root, errors, warnings)

    changed_files, git_ok = _collect_changed_files(repo_root, base_ref, warnings)
    blast_radius = detect_shared_engine_blast_radius(changed_files)
    required_seg_prev = list(blast_radius.get("required_regression_targets") or [])

    return {
        "pillar": "pillar_1_qa_code_auditor",
        "project_version": project_version,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "base_ref": base_ref,
        "git_ok": git_ok,
        "status": "PASS" if not errors else "FAIL",
        "error_count": len(errors),
        "warning_count": len(warnings),
        "shader_portability": shader_stats,
        "mobile_only": mobile_stats,
        "audio_dsp": audio_stats,
        "export_presets": {"errors": export_preset_errors},
        "size_budget": size_stats,
        "workflows": workflow_stats,
        "changed_files_count": len(changed_files),
        "changed_files": changed_files,
        "blast_radius": blast_radius,
        "required_seg_prev_regression": required_seg_prev,
        "errors": errors,
        "warnings": warnings,
    }


def _print_summary(report: dict) -> None:
    sh = report["shader_portability"]
    mob = report["mobile_only"]
    aud = report["audio_dsp"]
    sz = report["size_budget"]
    wf = report["workflows"]
    br = report["blast_radius"]
    ipa_str = f"{sz['last_ipa_mb']:.2f}MB" if sz.get("last_ipa_mb") is not None else "n/a"

    print(
        f"[PILLAR1] Bus Simulator Viet Nam v{report['project_version']} | "
        f"base_ref={report['base_ref']} | changed_files={report['changed_files_count']}"
    )
    print(
        f"[SHADER] checked={sh['shaders_checked']} pow={sh['pow_checked']} "
        f"smoothstep={sh['smoothstep_checked']} "
        f"max_samplers={sh['max_samplers']}/{SHADER_MAX_SAMPLERS} "
        f"max_varyings={sh['max_varyings']}/{SHADER_MAX_VARYINGS} err={sh['shader_errors']}"
    )
    print(
        f"[MOBILE] gd_scanned={mob['gd_scanned']} presets={mob['presets_checked']} "
        f"pcks_verified={mob['pcks_verified']} apps_ok={mob['apps_ok']} err={mob['mobile_errors']}"
    )
    print(
        f"[AUDIO_DSP] refs={aud['referenced_count']} wav={aud['wav_count']} "
        f"(loop={aud['loop_wav_count']}, peak={aud['max_wav_peak_db']:.2f}dBFS, "
        f"min_rms={aud['min_wav_rms_db']:.2f}dBFS, dc={aud['max_dc_offset']:.4f}) "
        f"ogg={aud['ogg_count']} err={aud['audio_errors']}"
    )
    print(
        f"[EXPORT_SIZE] export_err={report['export_presets']['errors']} | "
        f"exported_assets={sz['exported_mb']:.2f}MB dlc_offloaded={sz['dlc_offloaded_mb']:.2f}MB "
        f"last_ipa={ipa_str} est_base={sz['est_base_mb']:.2f}MB tier={sz['tier']}"
    )
    print(
        f"[WORKFLOWS] scanned={wf['workflows_scanned']} "
        f"android_ok={all(wf['android_checks'].values())} "
        f"ios_ok={all(wf['ios_checks'].values())} "
        f"desktop_export_hits={len(wf['desktop_export_hits'])} err={wf['workflow_errors']}"
    )
    print(
        f"[BLAST_RADIUS] active={br['has_blast_radius']} scope={br['scope']} "
        f"scripts={br['triggered_scripts']} "
        f"required_seg_prev_regression={report['required_seg_prev_regression']}"
    )
    for w in report["warnings"]:
        print(f"[WARN] {w}")
    for err in report["errors"]:
        print(f"[FAIL] {err}")
    tag = "[PASS]" if report["error_count"] == 0 else "[FAIL]"
    print(
        f"{tag} Pillar 1 Package & Shader Audit {report['status']} | "
        f"SUMMARY: ERRORS={report['error_count']} WARNINGS={report['warning_count']}"
    )


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pillar 1 (qa-code-auditor) Shader, Mobile-Only, Audio DSP & Package Audit."
    )
    parser.add_argument(
        "--base-ref",
        default="HEAD",
        help="Git ref to diff against for shared-engine blast radius (default: HEAD).",
    )
    parser.add_argument(
        "--out-json",
        default="",
        help="Optional output path to write full structured JSON report.",
    )
    args = parser.parse_args(argv)

    report = run_audit(_REPO_ROOT, args.base_ref)
    _print_summary(report)

    out_json = (args.out_json or "").strip()
    if out_json:
        out_abs = os.path.abspath(out_json)
        parent = os.path.dirname(out_abs)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out_abs, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
            fh.write("\n")
        print(f"[INFO] Wrote JSON report: {out_abs}")

    return 0 if report["error_count"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
