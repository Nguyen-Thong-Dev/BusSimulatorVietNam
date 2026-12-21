# ROADMAP & HIEN CHUONG PHAT TRIEN — BUS SIMULATOR VIET NAM

> **Tai lieu song (Living Master Document):** Moi phien ban tu Giai doan A (`v0.1.0` -> `v0.9.x`: Nen tang lai xe khach giuong nam & Thu nghiem thi truong tren SideStore `.ipa` + Android `.apk`) den Giai doan B (`v1.0.0+`: Mo rong tuyen duong Bac-Nam & Thuong mai hoa len Apple App Store + Google Play Store) deu duoc dieu phoi, kiem thu QA doc lap 3 tru va cap nhat truc tiep tai `ROADMAP.md` nay.

---

## 1. Thong Tin Du An & Bang Theo Doi Phien Ban (Version Registry)

- **Cau Truc Studio Doc Lap:** `.agents/plugins/bsvn-studio/` (**9 agent co dinh**: 6 phong ban san xuat + 3 tru QA Chi Doc doc lap co quyen phu quyet, 4 SOP skills, hook bao ve chong treo/0-Emoji/Asset-Only DLC/bao mat signing key) va kho SSOT `docs/studio/`. Xem quy tac goc tai `AGENTS.md`.
- **Thu muc du an chinh thuc (Local Workspace):** `C:\BusSimulatorVietNam`
- **Engine & Do hoa muc tieu:** Godot Engine `4.7.2` (Forward Mobile: Native Metal cho iOS 16+ & Vulkan/GLES3 cho Android, muc tieu 60 FPS).
- **Lo trinh phat hanh 2 giai doan (`ADR-0006`):**
  - **Giai doan 1 — Thu nghiem thi truong (Market Test):** Ban `.ipa` khong ky cho **iOS SideStore** (`apps.json` qua `raw.githubusercontent.com`) + tep **Android `.apk`** (`arm64-v8a`) + goi mo rong Asset-Only `.pck` qua GitHub Releases.
  - **Giai doan 2 — Thuong mai hoa (Commercial Launch):** **Apple App Store** (`.ipa` + StoreKit 2 IAP / Mediation) & **Google Play Store** (`.aab` + Play Billing + Play Asset Delivery / CDN).

| Phien Ban | Ten Goi & Trong Tam Nang Cap | Trang Thai | Muc Tieu Ky Thuat / Phat Hanh |
| :--- | :--- | :---: | :--- |
| **v0.0.0** | **Khung Studio Doc Lap Khoi Tao Trang (Clean Studio Bootstrap)** | DONE | Khung plugin `.agents/plugins/bsvn-studio/` (9 agent, 4 SOP skills, hooks bao ve), SSOT `docs/studio/`, Wave 0 boot skeleton va 3 quy trinh CI GitHub Actions (Headless QA + iOS SideStore + Android APK) san sang khoi dong lai tu dau |
| **v0.1.0** | **Khoi Tao Studio & Nen Tang Lai Xe Giuong Nam Cot Loi (Core Driving Sandbox)** | DONE | Mo hinh xe giuong nam 12.2m (`vn_sleeper_40`, `19,158` tris) co khoang lai 3D + 2 guong that 30Hz + 8 nut tap-lo 3D, vat ly xe nang 15.2 tan (`P/R/N/D` + `M1-M6` + phanh hoi 10 bar + Retarder 3 nac), 3 che do lai di dong + ban dap vuot muot Safe Area `19.5:9`, vong thu nghiem vat ly `rt00_test_corridor` (`4.54 km` 4 khu + 3 cua tay ao 10% + o ga lech), am thanh nen tang, ngay/chieu/dem, Telemetry, QA doc lap 3 tru PASS & phat hanh thu nghiem SideStore `.ipa` + Android `.apk` |
| **v0.1.5** | **Khung Xe Giuong Nam High-Craft Lien Khoi & He Ngam Modular (BUSSID Standard)** | DONE | Nang cap toan dien `vn_sleeper_40` (`31,892` base / `38,072` tong tris, Zero Box-Stacking): vo xe dieu khac bo cong lien khoi (den Bi-LED + DRL, hoc banh tron, kinh om than, kinh hau toi nen sach chu `VIETBUS 120S`, bien so vang `51B-12040` truoc-sau, guong khi dong hoc), khoang lai 1P sieu chi tiet (tap-lo nhua san chuan do sang + op Van Go/Carbon, vo lang 4 chau `+22px` khong che LCD, 2 can gat xi-nhan/gat mua, ban dap san, 8 cong tac bap benh co bieu tuong ISO & LED), dong bang 9 ngam Modular (`Socket_*`) + 8 GLB module lap ghep nong, toi uu `DrivingHUD` con `13` DC (tong `117-165` DC @ `60+ FPS`), QA 3 tru dong thuan `PASS` (0 P0/P1/P2) & phat hanh SideStore `.ipa` + Android `.apk` |
| **v0.1.6** | **Thay The Chinh Thuc Xe Giuong Nam Hero 20 Phong VIP (VietBus Grand VIP 20) & Luu Kho Staging** | DONE | Thay the chinh thuc `vn_sleeper_40.glb` bang nen xe khach giuong nam Hero 20 Phong VIP (`47,932` base + `22,818` cabin 20 phong instancing 5 khoang qua `Socket_CabinInterior` + `6,240` module ngoai that om khit = `76,990` tris, luu giu `assets/models/buses/staging/` & loai khoi ban xuat mobile con `6.76 MB << 150 MB`): buong lai go oc cho / van Carbon 2x2 nuot PBR + Normal Map, vo lang Hero 4.7k tris, goc nhin 1P do so `Anchor_CockpitEye` (`FOV 62`, `Pitch -8`), cam lui thong thoang `Z=+6.22`, guong lien khoi khit vien, tran kin + LED hanh lang 20 phong VIP khong dam xuyen, `apply_custom_livery()` chuan export `.pck`, Wave 0-3 `100% PASS` (0 leak), dong thuan QA doc lap 3 tru (`PASS` / `PASS_WITH_P2` / `PASS_WITH_P2`, Peak `170-220` DC, vung den gat ban ngay `1.54-2.08%`) |
| **v0.1.7** | **Nang Cap Do Hoa Moi Truong & Mat Duong — Tru Cot 1 & 2 (Graphics Overhaul Pillars 1 & 2)** | DONE | Bau troi 2K Equirectangular may noi (`sky_vn_{day,sunset,night}.jpg`) qua shader `vn_tropical_sky.gdshader`, bau khong khi nhiet doi ACES + suong chan troi + `Sky` radiance refresh 1-frame, `BusEnvReflectionProbe` tinh toan hanh lang (`UPDATE_ONCE`, `enable_shadows=false`), bong tiep dat gam xe (`ContactShadowAO`) + son clearcoat/kinh giu nguyen qua `apply_custom_livery()`, 14 PBR map the gioi (`5.57 MB`, nén VRAM + mipmap 14/14, tong `assets/` xuat mobile `11.84 MB << 150 MB`), shader mat duong 2 ty le & phan chieu vung nuoc (`vn_road_asphalt.gdshader`), bo via den-trang vat 13cm leo em 4 khu + via he Terrazzo 2.4m + ranh thoat nuoc doc deo + dia hinh splat 3 lop (`vn_terrain_splat.gdshader`), tan cay dua day ben xa `15-220m+` (`49` World DC), `SettingsModal` 3 tab (`DO HOA & MOI TRUONG`), Wave 0-4 `90/90 PASS` (0 leak), dong thuan QA doc lap 3 tru (`PASS` / `PASS_WITH_P2` / `PASS_WITH_P2`, Peak `140-221/350` DC @ `59-60 FPS`, `2,496m` lai thuc te 0 crash) |
| **v0.2.0** | **Giao Thong Hon Hop Viet Nam, Ben Xe, Tram BOT & Hanh Khach** | NEXT | AI giao thong hon hop (xe may luon lach dung luat, o to, xe tai), den giao thong, tram thu phi BOT, ben xe don/tra khach, tram xang/tram dung chan, kinh te VND (ve, dau diesel, phi BOT, phat giao thong) |
| **v0.3.0** | **Gara Xe, He Thong Dan Skin Nha Xe (Custom PNG Livery) & Am Thanh Xe Khach VN** | PLANNED | Gara 3D doi xe & trang tri LED khoang giuong nam, nhap Skin PNG cong dong (`user://liveries/`, chong tran RAM JetSam iOS), am thanh dong co diesel theo RPM, phanh hoi xi, **coi hoi ngan 3-6 tieng** dac trung Viet Nam & thoi tiet mua/suong mu/ngay-dem |
| **v0.4.0** | **Tuyen Dac Trung Dau Tien: TP.HCM - Deo Bao Loc - Da Lat (`rt01`) & Ban Test Thi Truong** | PLANNED | Tuyen duong deo doc thuc te QL20 + suong mu cao nguyen, toi uu `< 150 MB` Base & `< 350` Draw Calls, **phat hanh cong khai ban Market Test tren iOS SideStore `.ipa` + Android `.apk`** de thu phan hoi nguoi choi thuc te |
| **v0.5.0+** | **Giai Doan A (Core) — Quy Toi Uu Cam Giac Lai & Phan Hoi Nguoi Choi Market Test** | OPEN RUNWAY | Lap nhanh sua loi, nang cam giac vo lang/phanh/giao thong/do hoa & them mau xe Limousine VIP 24 phong (`vn_limousine_24`) dua tren du lieu test SideStore + APK truoc khi chot cong Thuong mai |
| **v1.0.0+** | **Giai Doan B (Commercial) — Mang Luoi Tuyen Bac-Nam `.pck` & Phat Hanh App Store + CH Play** | DEFERRED | Mo rong tuyen Mien Tay (My Thuan - Can Tho), Deo Hai Van (Da Nang - Hue), Cao toc Bac-Nam qua goi `.pck` Asset-Only; tich hop `StoreService` (StoreKit 2 + Google Play Billing + Mediation quang cao co kiem soat), tuân thu 100% quy dinh App Store & Google Play |

---

## 2. Hien Chuong Lam Viec & Dieu Phoi Toi Da 10 Agent Song Song

### 2.1 Quy Tac Van Hanh Cot Loi Cua Studio
1. **Dong Bang Hop Dong Truoc Khi Code Song Song:** Cap nhat `docs/studio/TECH_CONTRACTS.md` va `core/*` truoc moi Wave.
2. **Write Whitelist Doc Quyen Tuyet Doi (Strict Disjoint Write Whitelist):** Khong bao gio de 2 agent cung sua 1 tep trong cung Wave (toi da 10 worker song song).
3. **Khoa Don Blender MCP:** Chi duy nhat `art-blender-lead` van hanh Blender MCP tai 1 thoi diem; cam goi `bpy.ops.wm.read_factory_settings()`.
4. **Chong Treo 3 Tang & Watchdog Tu Cuu Ho (`ADR-0003`):** Moi lenh Godot PHAI chay qua `tools/ci/run_godot_guarded.ps1` (`-ProjectPath`, `-TimeoutSec`, `-GodotArgs @(...)`, `NotificationTimeoutSeconds`); moi Wave/QA dispatch dat ngay `schedule` Watchdog `480s`.
5. **Kiem Tra Thuc Te Trong Game & Chup Anh Soi Truc Quan Bat Buoc (`ADR-0004`):** Tuyet doi khong ky phat hanh chi dua vao kiem tra ma nguon hay test headless. Moi ban cap nhat anh huong do hoa, xe, khoang lai, guong, anh sang, thoi tiet, ban do, giao thong hoac HUD BAT BUOC phai khoi chay game that tren **Live Forward Mobile Vulkan (`--rendering-driver vulkan --rendering-method mobile`)**, vao lai xe thuc te ngay/dem/mua/gara, chup anh `1280x720` (+ `19.5:9` cho UI), do chi so do sang/vung toi/chay trang (`crushed < 0.06`, `clipped > 0.98`) va **ca `qa-gameplay-tester` lan Kien truc su truong phai tu mo soi tung anh bang `read_file`**.
6. **Cong QA Doc Lap 3 Tru Co Quyen Phu Quyet (`ADR-0005`):** Khong bao gio danh dau `DONE` hay gan tag `vX.Y.Z` neu thieu chu ky `PASS` / `PASS_WITH_P2` (`0` P0, `0` P1) cua ca 3 agent Chi Doc:
   - `qa-code-auditor` (Kiem dinh ma nguon, shader, leak, export, bao mat Store).
   - `qa-gameplay-tester` (Live Vulkan telemetry, Draw Calls `< 350`, vat ly lai xe, soi anh & luminance `ADR-0004`).
   - `qa-scenario-playtester` (Choi that khong gian lan: chay tron tuyen, fuzz cam ung 4 ngon, test tai nan/keo xe/nhap skin/luu game).

---

## 3. Ho So Cac Tuyen Duong Viet Nam Muc Tieu

| Ma Tuyen | Hanh Trinh | Dac Trung Dia Hinh & Khong Khi Viet Nam | Giai Doan |
| :--- | :--- | :--- | :---: |
| **`rt00_test_corridor`** | Ben Xe Mien Dong -> Tram BOT -> Tram Dung Chan Dau Giay | Duong quoc lo 4 lan, tram thu phi BOT, ben xe, nga tu den do, xe may hon hop, nang nhiet doi & dem | Stage A (`v0.1`-`v0.3`) |
| **`rt01_saigon_dalat`** | TP.HCM -> QL20 -> Deo Bao Loc -> Da Lat | Duong deo cua tay ao doc `8-11%` (dung Retarder), rung thong, suong mu cao nguyen & mua rao | Stage A (`v0.4` Market Test) |
| **`rt02_mien_tay`** | Ben Xe Mien Tay -> Cao Toc Trung Luong -> Cau My Thuan -> Can Tho | Dong bang song nuoc, cau day vang, vuon dua, duong tinh lo dong xe may | Stage B (`v1.0+`) |
| **`rt03_hai_van`** | Da Nang -> Deo Hai Van -> Hue | Duong deo ven bien hung vi, ham Hai Van, gio bien & nang trung bo | Stage B (`v1.0+`) |
| **`rt04_bac_nam`** | Ha Noi (Ben Xe My Dinh) -> Ninh Binh -> Vinh | Cao toc Bac-Nam, dong lua, nui da voi, tram dung chan duong dai | Stage B (`v1.1+`) |
