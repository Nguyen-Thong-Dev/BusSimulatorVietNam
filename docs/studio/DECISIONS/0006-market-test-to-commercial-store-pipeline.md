# ADR-0006: Two-Phase Distribution — SideStore/APK Market Test to App Store & Google Play

- **Date:** 2026-12-20
- **Status:** Accepted

## Context
Bus Simulator Viet Nam must iterate rapidly with real Vietnamese mobile players on both iOS and Android during market validation, then transition smoothly into a fully compliant commercial release on Apple App Store and Google Play Store without architectural rewrites.

## Decision
1. **Phase 1 — Market Test (`v0.1.0`-`v0.9.x`):**
   - **iOS:** Unsigned `.ipa` published via GitHub Releases & SideStore `apps.json` (`raw.githubusercontent.com`).
   - **Android:** Direct sideloadable `.apk` (`arm64-v8a`) published alongside iOS on GitHub Releases.
   - Offline-first gameplay; `StoreService` runs cleanly in offline test mode.
2. **Phase 2 — Commercial Launch (`v1.0.0+`):**
   - **Apple App Store:** Signed `.ipa` (Xcode Cloud / macOS CI with GitHub Secrets — NEVER committed to repo), StoreKit 2 IAP, Restore Purchases, Privacy Manifest (`PrivacyInfo.xcprivacy`), and ATT compliance if personalized ads are used.
   - **Google Play Store:** Signed 64-bit `.aab` (Android App Bundle, target SDK compliant), Google Play Billing, Data Safety disclosure, and Play Asset Delivery / HTTPS CDN for optional route packs.
3. **Commercial IP Hygiene:** All built-in bus meshes, names, audio, and starter liveries are 100% original (zero unlicensed manufacturer/bus-line trademarks). Community skins are supported exclusively via player-chosen local PNG import (`user://liveries/`).
