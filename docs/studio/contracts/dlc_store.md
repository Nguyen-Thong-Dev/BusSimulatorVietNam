# Contract 5 — Three-Tier Size Triggers, Asset-Only `.pck` DLC & Commercial Store Pipeline

> **Active Version:** `0.2.28` | **Owners:** `eng-platform-devops`, `ld-route-designer`
> **ADRs:** `ADR-0002`, `ADR-0006`, `ADR-0007`, `ADR-0008 Rev 6.6`

---

## 1. Three-Tier Base Package Size Traffic Light (`ADR-0002` + `ADR-0007`)
Measured against the Base mobile build (iOS `.ipa` / Android `.apk` or `.aab`), excluding `assets/packs/*` and `staging/`:

| Tier | Estimated Base `.ipa`/`.apk` | Exported `assets/` Proxy | Required Action |
| :---: | :---: | :---: | :--- |
| **GREEN** | `< 100 MB` | `< 65 MB` | Normal development (current `v0.2.25` Build `51`: `71.46 MB` `.ipa`, `105.02 MB` `.apk`, `47.22 MB` Base `assets/` `GREEN`). |
| **AMBER** | `100 - 124 MB` | `65 - 89 MB` | Early warning emitted by `static_audit.py` & `session_start.py`; schedule `.pck` offload for upcoming routes/coaches. |
| **RED** | `125 - 149 MB` | `90 - 114 MB` | Mandatory offload of optional expansion routes/coaches into Asset-Only `.pck` before adding new base assets. |
| **HARD FAIL** | `>= 150 MB` | `>= 115 MB` | CI build fails immediately (`MAX_BASE_BYTES = 157286400` in GitHub Actions & `static_audit.py`). |

- **Base Offline Guarantee:** The Base package ALWAYS includes 100% of game code, shaders, UI/HUD, starter coach (`vn_bluesky_45`), starter corridor (`rt00_test_corridor`), `3` `2K` HDRI `.exr` skies, `3` `1024` terrain PBRs, and `7` smooth LOD0 `v0.3.0`-ready Base Traffic GLBs so players can launch and drive immediately offline.
- **Runtime Performance & VRAM Coupling (`core/GameConstants.gd` — `ADR-0008 Rev 6.6`):** Mounted DLC sectors MUST stay within `<= 305` med (`< 350` hard / `<= 400` high) Draw Calls, `<= 335k` med (`<= 360k` hard) 1P Prims, and `<= 260 MB` soft (`<= 300 MB` hard) desktop 720p Vulkan VRAM, with `<= 64 MB` World VN PBR VRAM and `<= 64 MB` World VN disk pool (applied from `seg_05+` alongside biome-scoped Per-Sector VRAM Guard `<= 44/50 MB` single, `<= 48/54 MB` pair since sectors stream independently).

---

## 2. Asset-Only Modular `.pck` DLC Protocol (`core/DLCManager.gd` -> `core/dlc/*`)
- **Asset-Only Security & App Store Rule (Mechanically Enforced):**
  - ZERO `.gd`, `.gdc`, `.gde`, `.gdshader`, `.gdextension`, `.cs`, `.dylib`, `.so`, `.dll`, `.exe`, `.py`, `.sh`, `.ps1` files inside `assets/packs/` or inside any built `.pck` pack (`pre_tool_guard.py` + `static_audit.py`). All executable logic stays signed inside the Base package.
- **Pack Size & Streaming Constraints:**
  - Max single pack size: `1,932,735,283` bytes (`1.8 GiB`, `DLC_MAX_PACK_BYTES`).
  - Streaming download chunk size: `65,536` bytes (`64 KiB`) written directly to `user://dlc_tmp/<pack_id>.pck.part` (prevents iOS JetSam RAM OOM).
  - Integrity verification: chunked `1,048,576`-byte (`1 MiB`) `SHA-256` verification before atomic rename to `user://dlc/<pack_id>.pck`.
  - Free-space check: require `>= 1.25x` pack size available before starting download.
- **Content-Granular Pack Strategy (`1 Route = 1 Self-Contained Pack`):**
  - **Route Packs:** Strictly one self-contained `.pck` per major expansion route (`pack_rt01_saigon_dalat.pck`, `pack_rt02_mientay.pck`, `pack_rt03_haivan.pck`, `pack_rt04_bacnam.pck`). Each route pack bundles `res://data/route_manifests/<route_id>.json`, `res://data/routes/<route_id>/*`, `res://assets/routes_baked/<route_id>/*`, its Data-Driven catalog `res://data/world_catalogs/<route_prefix>_*.json` (e.g. `rt01_world_vn.json`), shared `res://assets/world_vn/*`, and optional route-scoped `res://assets/world_vn_<route_prefix>/*` (enforced by `static_audit.py` + `build_dlc_packs.py`).
  - **Fleet Packs:** Expansion coach groups (`pack_fleet_vip_limo.pck`, `pack_fleet_provincial.pck`).
  - **Optional HD Media Packs:** High-definition audio or optional regional prop/skin packs (`pack_audio_hd.pck`).
  - **Forward-Compatible Dependencies:** Each pack entry in `dlc_manifest.json` supports optional `"depends_on": Array[String]` (default `[]` for 1-route-1-pack self-containment), validated by `DlcManifestLoader.gd`.
- **Shipped `DLCManager` Public API:**
  - `fetch_manifest(url_override: String = "") -> void` (offline-safe fallback to bundled `dlc_manifest.json`)
  - `list_packs() -> Array[Dictionary]`
  - `get_pack_status(pack_id: String) -> String` (`"not_installed" | "downloading" | "verifying" | "mounted" | "update_available" | "error"`)
  - `get_pack_status_code(pack_id: String) -> int` (`GameConstants.DlcPackStatus.*`)
  - `download_pack(pack_id: String) -> Error` (resumable / cancellable via `cancel_download(pack_id)`)
  - `mount_pack(pack_id: String) -> bool` (uses `ProjectSettings.load_resource_pack(pck_path, false)` with SHA-256 verification)
  - `install_and_mount_local_pack(pack_id: String, part_path: String, expected_sha256: String, expected_bytes: int) -> Dictionary`
  - `delete_pack(pack_id: String) -> bool`
  - `get_manifest_info() -> Dictionary`
  - `get_last_error(pack_id: String) -> String` (machine-readable failure code cleared on retry/mount/delete; surfaced via `DlcManagerDialog` VI/EN hints)
  - `is_pack_mounted(pack_id: String) -> bool`
  - `resolve_asset_path(res_path: String) -> String`
- **Android Manifest Network Gate (`v0.2.26`):** `export_presets.cfg` `[preset.1.options]` MUST explicitly set `permissions/internet=true` and `permissions/access_network_state=true` (enforced by `static_audit.py`, `test_dlc_registry.gd`, and `aapt2 dump permissions` in `build-android-apk.yml`).
- **Builder Pipeline (`tools/pipeline/build_dlc_packs.py` + `build_rt01_dlc_pck.gd` — `ADR-0008 Rev 6.6`):**
  - Supports `--build-route-pck <route_id> --mode mobile|desktop-qa` (`mobile` default): strips PC-only `.s3tc.ctex`/`.bptc.ctex`, raw `assets/world_vn/textures/*.{jpg,png}`, and raw `.glb` sources whenever valid sibling `.import` + mobile `.ctex`/`.scn` targets exist (keeping native ETC2 `compress/mode=2`, `compress/high_quality=true` on `*_normal.png.import`, `0 ms` CPU transcode). Current `v0.2.28` Mobile-Only `pack_rt01_saigon_dalat.pck`: **`81.75 MB`** (`85,717,064` B, `685` runtime-only files across `24.58 km` 6-sector `rt01`, `254` World VN GLBs + `81` PBRs; compatible with Base `0.2.28+`).
  - Supports `--verify-pck <path> --verify-mobile-only` enforcing `0` `.s3tc`/`.bptc`, `0` raw `.glb`/texture duplicates, `0` forbidden code/shader/binary extensions, `100%` per-entry MD5, `< 1.8 GiB`, and 1 MiB chunked SHA-256. Keep `--mode desktop-qa` (`pack_<route>_desktop_qa.pck`) for standalone PC QA.
- **MainMenu DLC Pack Manager UI (`ui/menu/DlcManagerDialog.gd`):**
  - Accessible from `MainMenu` TopBar cobalt `DLC` button, Left Sidebar (`Gói Mở Rộng / DLC`), and `FreeDrivePickerDialog`. Lists manifest packs with size/version/status/progress bar, triggers `fetch_manifest` / `download_pack` / `cancel_download` / `mount_pack` / `delete_pack`, and displays an offline-ready empty state when `packs` is empty.

---

## 3. `dlc_manifest.json` Schema (`schema_version = 1`)
```json
{
  "schema_version": 1,
  "stage": "stage_a_market_test",
  "engine_version": "4.7.2",
  "base_version": "0.2.28",
  "asset_only": true,
  "size_thresholds_mb": { "green_max": 100, "amber_max": 125, "hard_max": 150 },
  "max_pack_bytes": 1932735283,
  "stream_chunk_bytes": 65536,
  "hash_chunk_bytes": 1048576,
  "packs": []
}
```
Each pack entry in `"packs"` requires: `id`, `kind` (`"route" | "fleet" | "media"`), `version`, `min_base_version`, `bytes`, `sha256`, `url_stage_a` (GitHub Releases / CDN), `url_stage_b` (Apple ODR / Play Asset Delivery / CDN), `title_vi`, `title_en`, and optional `depends_on` (`Array[String]`, default `[]`).

---

## 4. Distribution & Stage B Commercial Store Placeholder (`ADR-0006`)
- **Stage A — Market Test (`v0.1.0` - `v0.9.x`, ACTIVE):**
  - Unsigned iOS `.ipa` via SideStore `apps.json` + Android `arm64-v8a` `.apk` via GitHub Releases; 100% free offline-first experience; `export_presets.cfg` maintains `7/7` empty signing credential placeholders; zero unlicensed real-world trademarks.
- **Stage B — Commercial Launch (`v1.0.0+`, DEFERRED until Stage A Core Sign-Off):**
  - `core/store/StoreService.gd` (StoreKit 2 iOS + Google Play Billing v7+ Android + optional Rewarded Ads + Restore Purchases + Offline fallback), Apple Privacy Manifest (`PrivacyInfo.xcprivacy`), ATT compliance, Google Play Data Safety & 64-bit `.aab`. Do NOT add commercial ad/IAP SDK bloat during Stage A.
