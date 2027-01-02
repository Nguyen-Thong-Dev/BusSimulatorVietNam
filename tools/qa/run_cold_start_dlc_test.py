#!/usr/bin/env python3
"""Standalone Pillar 3 Suite S5b Launcher: Cold-Start DLC HTTP Hot-Mount Test.

Computes real SHA-256 & byte size of a local .pck, serves a temporary
dlc_manifest.json + .pck over loopback ThreadingHTTPServer, invokes Godot
via tools/ci/run_godot_guarded.ps1 running qa_scenario_driver.gd
(--mode=cold_start_dlc), verifies exact HTTP 200 served bytes, and exits 0/1.
"""

import argparse
import hashlib
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEFAULT_PCK = os.path.join(REPO_ROOT, "dist", "dlc", "pack_rt01_saigon_dalat.pck")
GUARDED_PS1 = os.path.join(REPO_ROOT, "tools", "ci", "run_godot_guarded.ps1")
PACK_ID = "pack_rt01_saigon_dalat"
STREAM_CHUNK = 65536
HASH_CHUNK = 1048576


def compute_sha256_and_size(path: str) -> tuple:
    h = hashlib.sha256()
    total = 0
    with open(path, "rb") as f:
        while True:
            buf = f.read(HASH_CHUNK)
            if not buf:
                break
            h.update(buf)
            total += len(buf)
    return h.hexdigest().lower(), total


def build_served_manifest(port: int, pck_sha: str, pck_bytes: int) -> bytes:
    base_path = os.path.join(REPO_ROOT, "dlc_manifest.json")
    base_doc = {}
    if os.path.isfile(base_path):
        with open(base_path, "r", encoding="utf-8") as f:
            base_doc = json.load(f)

    pack_ver = str(base_doc.get("base_version", "0.2.28"))
    min_base = "0.2.0"
    title_vi = "Tuyen That TP.HCM - Da Lat"
    title_en = "Real-World HCMC - Da Lat"
    for p in base_doc.get("packs", []):
        if isinstance(p, dict) and p.get("id") == PACK_ID:
            pack_ver = str(p.get("version", pack_ver))
            min_base = str(p.get("min_base_version", min_base))
            title_vi = str(p.get("title_vi", title_vi))
            title_en = str(p.get("title_en", title_en))
            break

    manifest = {
        "schema_version": int(base_doc.get("schema_version", 1)),
        "stage": "stage_a_market_test",
        "engine_version": str(base_doc.get("engine_version", "4.7.2")),
        "base_version": str(base_doc.get("base_version", pack_ver)),
        "asset_only": True,
        "size_thresholds_mb": base_doc.get(
            "size_thresholds_mb",
            {"green_max": 100, "amber_max": 125, "hard_max": 150},
        ),
        "max_pack_bytes": int(base_doc.get("max_pack_bytes", 1932735283)),
        "stream_chunk_bytes": STREAM_CHUNK,
        "hash_chunk_bytes": HASH_CHUNK,
        "packs": [
            {
                "id": PACK_ID,
                "kind": "route",
                "version": pack_ver,
                "min_base_version": min_base,
                "bytes": pck_bytes,
                "sha256": pck_sha,
                "url_stage_a": f"http://127.0.0.1:{port}/{PACK_ID}.pck",
                "url_stage_b": "",
                "title_vi": title_vi,
                "title_en": title_en,
                "depends_on": [],
            }
        ],
    }
    return json.dumps(manifest, indent=2).encode("utf-8")


def make_handler(manifest_bytes: bytes, pck_path: str, pck_bytes: int, stats: dict, lock: threading.Lock):
    class DlcTestHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def do_GET(self):
            clean_path = self.path.split("?", 1)[0]
            if clean_path == "/dlc_manifest.json":
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(manifest_bytes)))
                self.end_headers()
                self.wfile.write(manifest_bytes)
                with lock:
                    stats["manifest_200"] += 1
                return

            if clean_path == f"/{PACK_ID}.pck":
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(pck_bytes))
                self.end_headers()
                sent = 0
                try:
                    with open(pck_path, "rb") as f:
                        while True:
                            chunk = f.read(STREAM_CHUNK)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            sent += len(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    pass
                with lock:
                    stats["pck_200"] += 1
                    stats["pck_bytes_served"] += sent
                return

            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

    return DlcTestHandler


def _ps_quote(val: str) -> str:
    return "'" + val.replace("'", "''") + "'"


def invoke_godot_guarded(godot_args: list, timeout_sec: int) -> tuple:
    args_expr = "@(" + ",".join(_ps_quote(a) for a in godot_args) + ")"
    ps_cmd = (
        f"& {_ps_quote(GUARDED_PS1)} "
        f"-ProjectPath {_ps_quote(REPO_ROOT)} "
        f"-TimeoutSec {int(timeout_sec)} "
        f"-GodotArgs {args_expr}"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
        timeout=int(timeout_sec) + 30,
    )
    combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    return proc.returncode, combined


def main() -> int:
    ap = argparse.ArgumentParser(description="BSVN Cold-Start DLC HTTP Hot-Mount QA Test (Suite S5b)")
    ap.add_argument("--pck", default=DEFAULT_PCK, help="Path to pack_rt01_saigon_dalat.pck")
    ap.add_argument("--out-dir", default="", help="Output directory for report & captures")
    ap.add_argument("--headless", action="store_true", help="Run Godot in --headless Dummy mode (CI)")
    ap.add_argument("--timeout", type=int, default=180, help="Guarded Godot timeout in seconds")
    args = ap.parse_args()

    pck_path = os.path.abspath(args.pck)
    if not os.path.isfile(pck_path):
        print(f"[FAIL] Missing .pck file: {pck_path}", file=sys.stderr)
        return 1
    if not os.path.isfile(GUARDED_PS1):
        print(f"[FAIL] Missing guarded runner: {GUARDED_PS1}", file=sys.stderr)
        return 1

    out_dir = os.path.abspath(args.out_dir) if args.out_dir else tempfile.mkdtemp(prefix="bsvn_cold_dlc_")
    os.makedirs(out_dir, exist_ok=True)

    pck_sha, pck_bytes = compute_sha256_and_size(pck_path)
    print(f"[INFO] Cold-Start DLC PCK: {pck_path} ({pck_bytes} bytes, sha256={pck_sha[:16]}...)")

    stats = {"manifest_200": 0, "pck_200": 0, "pck_bytes_served": 0}
    lock = threading.Lock()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler)
    port = server.server_address[1]
    manifest_bytes = build_served_manifest(port, pck_sha, pck_bytes)
    server.RequestHandlerClass = make_handler(manifest_bytes, pck_path, pck_bytes, stats, lock)

    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()
    manifest_url = f"http://127.0.0.1:{port}/dlc_manifest.json"
    print(f"[INFO] Loopback HTTP server listening on {manifest_url}")

    t0 = time.monotonic()
    rc = 1
    output = ""
    try:
        godot_args = []
        if args.headless:
            godot_args.extend(["--headless", "--audio-driver", "Dummy"])
        else:
            godot_args.extend(["--rendering-driver", "vulkan", "--rendering-method", "mobile"])
        godot_args.extend([
            "--script", "res://tools/qa/qa_scenario_driver.gd",
            "--",
            "--mode=cold_start_dlc",
            f"--manifest-url={manifest_url}",
            f"--out-dir={out_dir}",
        ])
        rc, output = invoke_godot_guarded(godot_args, args.timeout)
    finally:
        server.shutdown()
        server.server_close()
        srv_thread.join(timeout=5.0)

    elapsed = round(time.monotonic() - t0, 2)
    if output:
        print(output)

    report_path = os.path.join(out_dir, "qa_scenario_report.json")
    report_ok = False
    suite_mounted = False
    if os.path.isfile(report_path):
        with open(report_path, "r", encoding="utf-8") as f:
            rep = json.load(f)
        report_ok = int(rep.get("failed_suites", 1)) == 0 and int(rep.get("orphan_delta", 1)) == 0
        for s in rep.get("suites", []):
            if s.get("suite") == "cold_start_dlc":
                suite_mounted = bool(s.get("mounted", False)) and bool(s.get("passed", False))

    http_ok = (
        stats["manifest_200"] >= 1
        and stats["pck_200"] >= 1
        and stats["pck_bytes_served"] == pck_bytes
    )
    overall_ok = (rc == 0) and http_ok and report_ok and suite_mounted

    print(
        f"SUMMARY: STATUS={'PASS' if overall_ok else 'FAIL'} RC={rc} "
        f"MANIFEST_200={stats['manifest_200']} PCK_200={stats['pck_200']} "
        f"SERVED_BYTES={stats['pck_bytes_served']}/{pck_bytes} "
        f"MOUNTED={suite_mounted} ELAPSED={elapsed}s REPORT={report_path}"
    )
    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main())
