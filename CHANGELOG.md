# Changelog

All notable changes to **Replix Check** will be documented in this file.

## [0.1.0] - 2026-11-28

### Added
- Native **OrcaSlicer 2.5+** single-file plugin (`dist/replix_check_orca.py`, pure Python stdlib, `dependencies = []`, verified on OrcaSlicer **2.5.1**, **2.5.2**, and **2.5.3** with embedded Python 3.12.13).
- Zero-popup security design (`Low risk`): uses only official `orca.host.preset_bundle()`, local `resources/profiles` printer thumbnails, pre-approved `SlicingPipelineCapabilityBase` (`psGCodePostProcess`), and in-memory file pickers for optional `.gcode`/`.csv`.
- **8 deterministic Layer-1 physical pre-flight checks (`R1.1`–`R1.8`):**
  - Abrasive filament (`CF`/`GF`/Glow) vs. brass nozzle (`ROJO`).
  - Layer height vs. nozzle diameter (`>75 %` / `>90 %`).
  - Nozzle Layer 1 & body temperature vs. declared TDS range.
  - Cold bed / missing chamber temperature on engineering polymers (`ASA`, `ABS`, `PA`, `PC`, `PPA`), evaluating only actually extruded filament slots (`> 0.01 g`).
  - Layer 1 → body thermal jump `>= 15 °C`.
  - High Pressure Advance (`> 0.12`, direct-drive sanity check).
  - Part cooling fan vs. polymer (`> 45 %` on `ASA`/`ABS`/`PA`/`PC`/`PPA`, or `0 %` on `PLA`).
  - Sliced volumetric flow peak `>= 90 %` of profile ceiling with exact layer number.
- **Max Flowrate calibration analyzer (`R2`)** with interactive caliper slider and practical **Quality (70 %)** vs. **Speed (86 %)** ceilings ready to copy into OrcaSlicer.
- **Optional Layer-2 G-code vs. Real print telemetry diagnostics (`R3`–`R6`)** from CSV logs (heater thermal drop `>= 3 °C` for `>= 30 s`, melt-zone bottleneck, motion/acceleration slowdown `> 5 %`, oscillation & cold chamber).
- **Full-screen Bento UI** with 6 themes (`macOS 27 Glass`, `Windows 11 Fluent 2`, `OrcaSlicer 2.5 Native` × Dark/Light), real local printer cover PNG + 1–16 real filament-color aura, layer-by-layer volumetric flow curve, quick-check physical chips, interactive `? Guide`, and full `EN / ES` toggle.
- **1-page Letter Pre-flight PDF (`🖨 PDF`)** via clean `@media print` vector layout.
- **100 % offline `💬 Community` panel** with opt-in anonymous JSON snapshot (`replix-check-community-v1`) and feature-request box.
- **Standalone CLI** (`python -m replix_check`) for Windows, macOS, and Linux (Python 3.10+).
