![Replix Check v0.4.1 Docked Quick Panel](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_dock_en.png)

Catch risky travels and compare sliced flow with your measured limits. Replix Check adds a compact **Docked Quick Panel** beside your plate in OrcaSlicer 2.5+ (plus a full diagnostic view) to inspect ASCII G-code, point to verified OrcaSlicer settings to review, and compare your profile against your physical Max Flowrate test or optional printer CSV logs.

Built after a multi-color `by object` collision snapped a hotend in our workshop (`OrcaSlicer #17990`). **100% offline, pure Python stdlib, read-only (`Low risk`), English & Spanish UI built in.**

### What's New in v0.4.1
- **Docked Quick Panel (`~310 px`):** Shows your live OrcaSlicer profile before slicing, then switches to a clear `Review` / `Check` / `Ready` card with peak flow, height & layers, temps, print time, SVG preview, and slice-to-slice progress (`2→0 crossings`).
- **X-Z Elevation & Layer 1 X-Y Maps:** Visualizes finished sequential objects, magnified low-clearance travels (`-1.60 mm`), Layer 1 footprint, `H/base` ratio, and extrusion time per layer.
- **Verified OrcaSlicer Setting Paths:** Supported findings show the matching EN/ES OrcaSlicer menu path (`Process › Others › Special mode`, `Filament › Cooling`) and suggested adjustment.

![X-Z Sequential Interference & OrcaSlicer Setting Path](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_dark_en.png)

### Key Checks (Active Filament Slots Only)
- **Sequential (`by object`) interference check:** Scans `print_sequence = by object` ASCII G-code (2D supercover grid, full XY nozzle-radius capsule clearance, vertical Z descents, short parts `>= 0.15 mm`, `G2`/`G3` arcs, and diagonal hits) and flags `< 1.0 mm` travels over finished objects.
- **Failure-Height Inspector (`Z mm`) & Margin Triangle:** Enter where a print failed to see what changed around that layer (`C-5 .. C+2`) and compare profile cap, sliced `P98`/`Max` flow, and your measured limit without mixing caps across multi-material slots.
- **Interactive Max Flowrate Caliper:** Slide to the defect height (`mm`) for `Quality (70%)`, `Speed (86%)`, or custom `50–95%` caps.
- **Cross-setting pre-flight & optional CSV audit:** Abrasive fibers (`CF`/`GF`/`CF20`/`GF25`/Glow) vs. brass without false positives on `Polycarbonate`, per-slot cooling fan and PA checks, PLA on `>= 75 °C` bed, Layer 1 temp jumps, 1-page PDF job sheet, and optional Klipper/Moonraker CSV comparison (`File_Position` aligned).

![Light Mode & Sequential Check](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_light_en.png)

![Max Flowrate Caliper & Optional CSV Telemetry](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_max_flow_en.png)

### Quick Setup
1. Enable **Replix Check** — the Quick Panel opens automatically beside your plate with your active profile.
2. *(Optional for auto-update on export/send):* **Process (Advanced) → Others → Slicing pipeline → `Replix Check (Auto Pre-flight)`** (runs via OrcaSlicer's official `psGCodePostProcess` export/send hook), or inspect any ASCII `.gcode` manually anytime via **Open G-code**.

Source code, standalone Moonraker CSV logger & issues (Apache-2.0): https://github.com/benjamedinam/replix-check  
Built at **3DREPLIX®** (Mexico) — open-source preview extracted from **Replix Core**.

**What printer and filament are you running, and what check should we add for v0.5?** Drop a comment below!
