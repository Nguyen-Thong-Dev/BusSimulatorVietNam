# ADR-0001: Core-First Sleeper Bus Foundation Before Full Vietnam Map Scale

- **Date:** 2026-12-20
- **Status:** Accepted

## Context
Building an entire North-South Vietnam highway network before perfecting heavy 12m sleeper bus physics, steering ergonomics, cockpit mirrors, traffic AI, and community PNG livery loading leads to massive rework and poor player retention.

## Decision
Split production into two explicit stages:
- **Stage A (`v0.1.0`-`v0.9.x`, Active Priority):** Perfect core sleeper bus handling (`vn_sleeper_40`, `P/R/N/D` + mountain retarder, air brakes), 3 mobile control schemes, BUSSID-style custom PNG livery importer, Vietnamese mixed traffic AI, diesel/air-horn audio, `rt00_test_corridor`, and signature mountain pass `rt01_saigon_dalat` for **SideStore `.ipa` + Android `.apk` Market Test**.
- **Stage B (`v1.0.0+`, Deferred until Founder Market Test sign-off):** Scale modular North-South Vietnam route packs (Mien Tay, Deo Hai Van, Bac-Nam), VIP Limousine fleet, and commercial App Store / Google Play launch.
