# Bus Simulator Viet Nam -- 4-Pillar Read-Only QA Harnesses (`tools/qa/`)

Reusable CLI verification harnesses for independent Release Gate QA (`ADR-0005 Rev 2`, `ADR-0008 Rev 6.6`).
Excluded 0 bytes from Android APK and iOS IPA exports via `tools/*` in `export_presets.cfg`.
All numeric performance, VRAM, shadow, raycast, and audio caps defer strictly to `core/GameConstants.gd`.

## Rules for Operators & QA Agents
- Always invoke Godot via `tools/ci/run_godot_guarded.ps1` with `-ProjectPath`, `-TimeoutSec`, and `-GodotArgs @(...)`.
- Write temporary PNGs and JSON reports strictly to `_staging/` or scratch directories (never inside `assets/`).
- Every `.gd` harness automatically backs up and restores `user://bsvn_profile_save.json`, clears `MobileSafeArea` QA overrides, and verifies `OBJECT_ORPHAN_NODE_COUNT` delta == `0`.

---

## Pillar 1 -- `qa-code-auditor` (`qa_package_shader_audit.py`)
Audits shader portability (Metal iOS + Adreno/Mali GLES3), Zero-PC-Branch Mobile-Only compliance, WAV/OGG Audio DSP, `export_presets.cfg`, 3-Tier Mobile Base Size Traffic Light, Android/iOS CI workflows, and Shared-Engine Blast Radius (`required_seg_prev_regression` for Pillar 4).

```powershell
python -B tools/qa/qa_package_shader_audit.py --base-ref HEAD --out-json _staging/qa_p1_report.json
```

---

## Pillar 2 -- `qa-gameplay-tester` (`qa_mobile_perf_ui_audio.gd`)
Helper module: `tools/qa/qa_mobile_ui_audio_probes.gd`.
Supported `--mode` values: `perf_5state`, `vram_soak`, `gles3_smoke`, `ui_matrix`, `audio_dsp`, `all`.
Optional flags: `--sector=<seg_id>` (default `seg_05_deo_baoloc`), `--s=<meters>`, `--route=<route_id>`, `--out-dir=<abs_path>`.

### Live Forward Mobile Vulkan + WASAPI (5-State Perf, VRAM Soak, 4-Aspect UI Matrix, Live PCM Audio DSP)
```powershell
& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 240 -GodotArgs @('--rendering-driver','vulkan','--rendering-method','mobile','--audio-driver','WASAPI','--script','res://tools/qa/qa_mobile_perf_ui_audio.gd','--','--mode=perf_5state','--sector=seg_05_deo_baoloc','--out-dir=C:\BusSimulatorVietNam\_staging\qa_p2')
```
```powershell
& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 240 -GodotArgs @('--rendering-driver','vulkan','--rendering-method','mobile','--audio-driver','WASAPI','--script','res://tools/qa/qa_mobile_perf_ui_audio.gd','--','--mode=ui_matrix','--sector=seg_05_deo_baoloc','--out-dir=C:\BusSimulatorVietNam\_staging\qa_p2')
```
```powershell
& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 180 -GodotArgs @('--rendering-driver','vulkan','--rendering-method','mobile','--audio-driver','WASAPI','--script','res://tools/qa/qa_mobile_perf_ui_audio.gd','--','--mode=audio_dsp','--out-dir=C:\BusSimulatorVietNam\_staging\qa_p2')
```

### Android GLES3 Compatibility Smoke (`gles3_smoke`)
```powershell
& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 180 -GodotArgs @('--rendering-driver','opengl3','--rendering-method','gl_compatibility','--audio-driver','Dummy','--script','res://tools/qa/qa_mobile_perf_ui_audio.gd','--','--mode=gles3_smoke','--sector=seg_05_deo_baoloc','--out-dir=C:\BusSimulatorVietNam\_staging\qa_p2')
```

### Headless CI Fallback (UI Matrix / Audio Bus-State)
```powershell
& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 120 -GodotArgs @('--headless','--audio-driver','Dummy','--script','res://tools/qa/qa_mobile_perf_ui_audio.gd','--','--mode=ui_matrix','--out-dir=C:\BusSimulatorVietNam\_staging\qa_p2')
```

---

## Pillar 3 -- `qa-scenario-playtester` (`qa_scenario_driver.gd` & `run_cold_start_dlc_test.py`)
Helper module: `tools/qa/qa_scenario_suites.gd`.
Adversarial mobile-touch scenario suites (`--mode=full|e2e|chaos|torture|rebase|cold_start_dlc|s7_traffic_econ`) plus standalone Cold-Start DLC HTTP Hot-Mount (`S5b`).

```powershell
& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 240 -GodotArgs @('--rendering-driver','vulkan','--rendering-method','mobile','--audio-driver','Dummy','--script','res://tools/qa/qa_scenario_driver.gd','--','--mode=full','--route=rt01_saigon_dalat','--start-s=22750','--drive-m=1600','--out-dir=C:\BusSimulatorVietNam\_staging\qa_p3')
```
```powershell
python -B tools/qa/run_cold_start_dlc_test.py --pck dist/dlc/pack_rt01_saigon_dalat.pck --out-dir _staging/qa_p3_cold_dlc
```

---

## Pillar 4 -- `qa-visual-world-inspector` (`qa_world_raycast_audit.gd`)
Helper module: `tools/qa/qa_world_shot_catalog.gd`.
Live Forward Mobile Vulkan 3D rendered-mesh raycast sweep (props/foliage/poles/buildings vs DEM & `lot_grid`), 360-deg blind-spot capture, dual-scale (`0.70`/`0.80`) Rev 6.6 close-ups, and `seg_prev` cross-sector regressions (`--mode=full|quick`).

```powershell
& 'C:\BusSimulatorVietNam\tools\ci\run_godot_guarded.ps1' -ProjectPath 'C:\BusSimulatorVietNam' -TimeoutSec 240 -GodotArgs @('--rendering-driver','vulkan','--rendering-method','mobile','--audio-driver','Dummy','--script','res://tools/qa/qa_world_raycast_audit.gd','--','--sector=seg_05_deo_baoloc','--prev-sector=seg_04_tanphu_madagui','--mode=full','--out-dir=C:\BusSimulatorVietNam\_staging\qa_p4')
```
