# ROADMAP & HIEN CHUONG PHAT TRIEN — BUS SIMULATOR VIET NAM

> **Tai lieu song (Living Master Document — Active Version: `0.1.18`):** Moi phien ban tu Giai doan A (`v0.1.0` -> `v0.9.x`: Nen tang lai xe khach, kien truc mo-dun mo rong & Thu nghiem thi truong tren SideStore `.ipa` + Android `.apk`) den Giai doan B (`v1.0.0+`: Mo rong tuyen duong Bac-Nam qua goi DLC `.pck` & Thuong mai hoa len Apple App Store + Google Play Store) deu duoc dieu phoi, kiem thu QA doc lap 3 tru va cap nhat truc tiep tai day.
> **Boot Nhanh cho Agent Moi (`ADR-0007`):** Doc `docs/studio/PROJECT_STATE.md` + `docs/studio/ARCHITECTURE_MAP.md` truoc (< 15 KB/tep). Lich su chi tiet `v0.0.0`..`v0.1.15` luu tai `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`.

---

## 1. Thong Tin Du An & Bang Theo Doi Phien Ban (Version Registry)

- **Cau Truc Studio Doc Lap:** `.agents/plugins/bsvn-studio/` (**9 agent co dinh**: 6 phong ban san xuat co the **nhan ban dong thanh toi da 12 subagent song song theo Module** + 3 tru QA Chi Doc co quyen phu quyet, 4 SOP skills, hook bao ve chong treo/0-Emoji/Asset-Only DLC/bao mat signing key) va He thong Ngu Canh Song 2 Tang `docs/studio/` (`ADR-0007`).
- **Thu muc du an chinh thuc (Local Workspace):** `C:\BusSimulatorVietNam`
- **Engine & Do hoa muc tieu:** Godot Engine `4.7.2` (Forward Mobile: Native Metal iOS 16+ & Vulkan/GLES3 Android, `AgX`, 4 che do khu rang cua, muc tieu 60 FPS).
- **Dung luong & 3 Nguong Kich Hoat DLC (`ADR-0002` + `ADR-0007`):**
  - **XANH (`< 100 MB` Base `.ipa`/`.apk`):** Phat trien binh thuong (hien tai `v0.1.17`: `39.50 MB` `.ipa`; `v0.1.18`: `18.10 MB` `assets/` xuat mobile, `est_base ~ 43.10 MB`).
  - **VANG (`100 - 124 MB`):** Canh bao som tren CI & `session_start.py`; len ke hoach tach noi dung mo rong sang `.pck`.
  - **DO (`125 - 149 MB`):** Bat buoc tach tuyen moi (`rt01+`) / doi xe mo rong sang Asset-Only `.pck` truoc khi nap them tai nguyen vao Base.
  - **CHAN CUNG (`>= 150 MB`):** CI tu dong bao loi; Base luon choi offline ngay (1 xe goc + tuyen cot loi + giao thong goc).
- **Lo trinh phat hanh 2 giai doan (`ADR-0006`):**
  - **Giai doan 1 — Thu nghiem thi truong (Market Test):** Ban `.ipa` khong ky cho **iOS SideStore** (`apps.json`) + tep **Android `.apk`** (`arm64-v8a`) + goi mo rong Asset-Only `.pck` qua GitHub Releases / CDN.
  - **Giai doan 2 — Thuong mai hoa (Commercial Launch):** **Apple App Store** (`.ipa` + StoreKit 2 + ODR/CDN) & **Google Play Store** (`.aab` + Play Billing + Play Asset Delivery / CDN).

| Phien Ban | Ten Goi & Trong Tam Nang Cap | Trang Thai | Muc Tieu Ky Thuat / Phat Hanh |
| :--- | :--- | :---: | :--- |
| **v0.0.0 - v0.1.11** | **Nen Tang Studio, San Thu Nghiem `rt00`, Do Hoa Troi/Duong & Toi Uu Toc Do Tai Mobile** | DONE | Khoi tao Studio 9 agent + QA 3 tru, vong `rt00_test_corridor` (`4.54 km`, cache nhi phan 16 subchunk `2.32 MB`, `bsvn_mm_buffer`), bau troi 2K + shader nhua duong/dia hinh 3 lop, `BootSplash` 6 luong + `worker_pool/max_threads=32` + VRAM vuong PoT. *(Chi tiet trong `docs/studio/ARCHIVE/CHANGELOG_v0.1.md`)* |
| **v0.1.12** | **Xe Khach Thuong Mai Sach `vn_bluesky_45` (BlueSky 45 Touring) & Vat Ly Xe Nang** | DONE | Tich hop `vn_bluesky_45.glb` (`49.4k` tris, `16` mats, `MultiMesh` ghe/rem `134->5` DC, 45 neo ghe, 10 socket, Livery 2K BUSSID, cua truoc `-118 deg`, 6 cop, Kneeling `-6 cm`), thong so `BS-D950` `375 HP / 1,800 Nm` + tai trong dong `12.8-17.2 tan`, `AudioManager` 12 WAV `0` leak WASAPI |
| **v0.1.13** | **Do Hoa `AgX` Chuan *Truckers of Europe 3*, PBR, `BusReflectionProbe` & Guong Rut Gon** | DONE | Forward Mobile `metal` iOS / `vulkan` Android, `AgX`, `Screen Glow`, `SunMoonLight` `-40 deg` `PSSM 2 Splits`, PBR son clearcoat/kinh/tap-lo, child `BusReflectionProbe` `UPDATE_ONCE`, shader chong lap o vuong `medium`/`high`, `_mirror_env` rut gon, `57` shader `0` cold miss |
| **v0.1.14** | **Khu Triet De Man Xanh Cabin (`-92.6%`), Kinh Trong Trung Tinh & Khu Rang Cua 4 Muc** | DONE | Tach `AT_CUBEMAP_PASS` ground bounce chuan Apple Metal, can bang noi that trung tinh (`crushed 0.00%` ngay), cai dat `Khu rang cua` 4 muc (`Tat / FXAA / MSAA 2x / MSAA 2x+FXAA`) doi nong tren iOS & Android |
| **v0.1.15** | **Dai Tu Vat Ly 17 Tan, Bau Hoi ECAS 6 Bong Da Bien, ESC Chong Vang Duoi & Vi Mo Mat Duong** | DONE | Quan tinh banh da + do tre turbo + sang so `0.55s` (`0-60 km/h` Full `15.33s` / Rong `12.24s`), tay lai nang theo toc do (`45->6.5 deg`) + `ESC`, bau hoi ECAS `1.00-1.21 Hz`, bien dang mat duong vi mo `0` DC (`37.93m` khe cau / `6.12m` do tre truc), van phanh hoi `~0.15s` + ghe hoi 1P `1.45 Hz` |
| **v0.1.16** | **Dai Tu UI/UX Chuan Game BUSSID, Main Menu Gara 2.5D, Loading Banana-3 & Song Ngu VI/EN** | DONE | Giao dien xam than + Cam Ho Phach (`#F08200`), font OFL Tieng Viet du dau + `Localization` VI/EN + `UISfx` 5 WAV, 6 tranh Banana-3, `BootSplash` slideshow (`18` DC), `MainMenu` Gara 2.5D xoay 360 (`75` DC), `SettingsModal` 5 tab + `PauseMenu`, `DrivingHUD` BUSSID + Mini-Map 2D + nut Con Mat (`0.00%` che guong, `0/8` de nut 3D), QA 3 tru tuyet doi `PASS` (`39.38 MB` `.ipa`, `17.92 MB` `assets/`) |
| **v0.1.17** | **Tai Cau Truc Kien Truc Mo-Dun (Thin Facade), Content Registry, Khung `DLCManager` That & Phan Tang Test (`ADR-0007`)** | DONE | Tach 9 file vuot tran (`RoadBuilder`, `DrivingHUD`, `MainMenu`, `VehiclePhysics`, `SettingsModal`, `BusController`, `BootSplash`, `CockpitAnimator`, `TelemetryOverlay`) sang Thin Facade `< 400` dong + `47` module con `<= 689` dong (`0` monolith ton dong); xay `core/registry/` 100% Data-Driven; xay `DLCManager` that (`core/dlc/`: stream `64 KiB`, `SHA-256` `1 MiB`, atomic rename, mount `.pck` kiem chung song trong Gara 3D) + `tools/pipeline/build_dlc_packs.py`; don `71.94 MB` `staging/` sang `_staging/`; phan tang test (`tests/smoke/` + `tests/domains/`, `8/8` bo `141/141 PASS`); dong thuan QA doc lap 3 tru Vong 1 (`PASS_WITH_P2` / `PASS` / `PASS_WITH_P2`, Peak `125-139/350` DC, `0` leak) |
| **v0.1.18** | **Tai Thiet Ke UI/UX Mobile Chuyen Nghiep, Skin 9-Slice, Ban Dap Nhom Banana-3 & Cong Thai Hoc Ngon Cai** | DONE | 26 skin 9-slice satin-metal 4x (`assets/textures/ui/skins/*.png`), atlas 40 icon HD (`hud_icons_atlas.png`), ban dap nhom Banana-3 (`hud_pedal_brake/gas.png`), `ui/ToggleSwitch.gd`, thanh truot `ProfileState.hud_scale` (`0.80..1.30`), `MainMenu` sidebar toan chieu cao & TopBar `64px` (`69` DC), `SettingsModal` (`860x596` / `792x576`) & `PauseMenu` (`520x476`) rong chuan mobile 0-scroll, `DrivingHUD` can so ngang `D/R + A/M` + ngan `More (...)` giu `0.00%` che guong & `0/8` de nut 3D tren ca `1280x720` & `1560x720` (`hud_scale 0.80..1.30`), bo test `tests/domains/test_ui_v0118_mobile_redesign.gd` (`9/9` CI = `155/155 PASS`), dong thuan QA doc lap 3 tru Vong 2 (`PASS` / `PASS` / `PASS_WITH_P2`, `28` anh Live Vulkan duoc soi truc tiep, `0` leak) |
| **v0.2.0** | **Giao Thong Hon Hop Viet Nam, Ben Xe, Tram BOT & Kinh Te Hanh Khach VND** | NEXT | AI giao thong hon hop (`world/traffic/`: xe may luon lach dung luat, o to, xe tai, den giao thong), tram thu phi BOT, ben xe don/tra khach dung 45 neo ghe (`world/economy/`), tram xang/tram dung chan, kinh te VND (ve, dau diesel, phi BOT, phat giao thong) |
| **v0.3.0** | **Gara 3D Mo Rong, Doi Xe Giuong Nam VIP, Trinh Nhap Skin PNG & Thoi tiet Mua/Suong Mu** | PLANNED | Mo rong doi xe (`vn_limousine_24` 24 phong VIP / xe giuong nam 40 cho qua Content Registry), Gara 3D doi xe & den LED noi that, giao dien nhap Skin PNG cong dong (`user://liveries/`, chong OOM JetSam), coi hoi ngan 3-6 tieng & thoi tiet mua rao/gat mua/suong mu dong |
| **v0.4.0** | **Tuyen Dac Trung `rt01_saigon_dalat` (QL20 Deo Bao Loc - Da Lat) qua DLC `.pck` & Ban Test Thi Truong** | PLANNED | Tuyen deo doc thuc te QL20 + suong mu cao nguyen dong goi san sang Asset-Only `.pck` (`pack_rt01_dalat.pck`), man hinh `Quan Ly Goi Tai Nguyen` trong `MainMenu`, giu Base `< 150 MB` & `< 350` DC, **phat hanh cong khai ban Market Test tren iOS SideStore `.ipa` + Android `.apk`** |
| **v0.5.0+** | **Giai Doan A (Core) — Quy Toi Uu Cam Giac Lai & Phan Hoi Nguoi Choi Market Test** | OPEN RUNWAY | Lap nhanh sua loi, nang cam giac vo lang/phanh/giao thong/do hoa & bo sung mau xe dua tren phan hoi test SideStore + APK truoc khi chot cong Thuong mai |
| **v1.0.0+** | **Giai Doan B (Commercial) — Mang Luoi Tuyen Bac-Nam `.pck` & Phat Hanh App Store + CH Play** | DEFERRED | Mo rong cac goi tuyen `.pck` Asset-Only (`rt02` Mien Tay, `rt03` Deo Hai Van, `rt04` Cao toc Bac-Nam) + goi doi xe mo rong; tich hop `core/store/StoreService` (StoreKit 2 + Google Play Billing + Mediation quang cao co kiem soat + ODR / Play Asset Delivery), tuan thu 100% quy dinh App Store & Google Play |

---

## 2. Hien Chuong Lam Viec & Dieu Phoi Sharded Wave Toi Da 12 Subagent Song Song (`ADR-0007`)

1. **Kien Truc Mo-Dun & Tran Dong Code:** Moi file `.gd` moi/tai cau truc dat muc tieu `<= 500` dong (tran cung `800` dong trong `static_audit.py`), phoi hop qua cac file Facade mong `< 400` dong (`docs/studio/ARCHITECTURE_MAP.md`).
2. **Sharded Wave 3 Pha (Toi Da 12 Subagent Song Song):**
   - `Pha 0 (Contract Freeze)`: Dong bang `docs/studio/contracts/*.md` va `core/*` truoc moi Wave.
   - `Pha 1 (Parallel Shard Fan-Out)`: Cho phep nhan ban dong nhieu subagent cung 1 phong ban chay song song theo tung Module/file (Write Whitelist doc quyen tuyet doi khong giao nhau, mac dinh model `inherit`, khoa don Blender MCP chi 1 holder).
   - `Pha 2 (Thin Integration & Hau Kiem Whitelist)`: Dau noi mong vao Facade + tu dong doi chieu `git diff --name-only` voi Write Whitelist qua `wave_dispatch.py` truoc khi ban giao QA.
3. **He Thong Ngu Canh Song 2 Tang & Cong Do Tuoi CI:** Cap nhat `PROJECT_STATE.md`, `ARCHITECTURE_MAP.md`, `ROADMAP.md`, `SPRINT_BOARD.md`, `dlc_manifest.json` sau moi phien ban; `static_audit.py` tu dong chan lech phien ban, file SSOT `>= 40 KB`, thieu khoa dich `VI/EN`, va canh bao den dung luong `100/125/150 MB`.
4. **Chong Treo 3 Tang & Watchdog Tu Cuu Ho (`ADR-0003`):** Moi lenh Godot chay qua `tools/ci/run_godot_guarded.ps1` (`-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, `NotificationTimeoutSeconds`); moi Wave/QA dat ngay `schedule` Watchdog `480s`.
5. **Kiem Tra Thuc Te Live Vulkan & QA Doc Lap 3 Tru (`ADR-0004` + `ADR-0005`):** Khong ky `DONE` hay gan tag `vX.Y.Z` neu thieu chu ky `PASS` / `PASS_WITH_P2` (`0` P0/P1) cua ca 3 agent Chi Doc (`qa-code-auditor`, `qa-gameplay-tester` + soi anh truc quan `read_file` boi ca QA va Producer, `qa-scenario-playtester`).

---

## 3. Ho So Cac Tuyen Duong Viet Nam Muc Tieu

| Ma Tuyen | Hanh Trinh | Dac Trung Dia Hinh & Hinh Thuc Phan Phoi | Giai Doan |
| :--- | :--- | :--- | :---: |
| **`rt00_test_corridor`** | Ben Xe Mien Dong -> Tram BOT -> Tram Dung Chan Dau Giay | Vong 4 khu `4.54 km`, luon nam trong **Base** offline (`rt00_test_corridor.scn`) | Stage A (`v0.1`-`v0.3`) |
| **`rt01_saigon_dalat`** | TP.HCM -> QL20 -> Deo Bao Loc -> Da Lat | Duong deo cua tay ao doc `8-11%`, suong mu cao nguyen — **DLC `.pck` ready** (`pack_rt01_dalat.pck`) | Stage A (`v0.4` Market Test) |
| **`rt02_mien_tay`** | Ben Xe Mien Tay -> Cao Toc Trung Luong -> Cau My Thuan -> Can Tho | Dong bang song nuoc, cau day vang, vuon dua — **Asset-Only `.pck`** (`pack_rt02_mientay.pck`) | Stage B (`v1.0+`) |
| **`rt03_hai_van`** | Da Nang -> Deo Hai Van -> Hue | Duong deo ven bien hung vi, ham Hai Van — **Asset-Only `.pck`** (`pack_rt03_haivan.pck`) | Stage B (`v1.0+`) |
| **`rt04_bac_nam`** | Ha Noi (Ben Xe My Dinh) -> Ninh Binh -> Vinh | Cao toc Bac-Nam, dong lua, nui da voi — **Asset-Only `.pck`** (`pack_rt04_bacnam.pck`) | Stage B (`v1.1+`) |
