# ADR-0002: Two-Tier Mobile Size Budget & Asset-Only Modular `.pck` Packs

- **Date:** 2026-12-20
- **Status:** Accepted

## Context
Both iOS SideStore/App Store cellular downloads and Google Play installs benefit dramatically from a lean base package (`< 150 MB`), while high-detail Vietnamese highway regions, 2K textures, and expanded vehicle/audio libraries naturally exceed hundreds of megabytes.

## Decision
1. **Base `.ipa` / `.apk` / `.aab` Hard Budget:** Strictly `< 150 MB` (target `60-120 MB`), excluding `assets/packs/*` from base export presets.
2. **Modular `.pck` DLC Packs:** Each `.pck` strictly `< 1.8 GiB` (`1,932,735,283` bytes), streamed in `64 KiB` chunks (anti-JetSam OOM on iOS) with `1 MiB` chunked SHA-256 verification and atomic rename.
3. **Asset-Only Gate (App Store & Security Compliance):** Zero `.gd`, `.gdshader`, `.py`, `.dylib`, `.so`, `.dll`, or executable binaries are permitted inside `assets/packs/` (mechanically enforced by `pre_tool_guard.py` and `static_audit.py`). All code lives in the signed Base package.
