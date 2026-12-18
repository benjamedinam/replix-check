# Replix Check v0.2.1

Replix Check inspects the G-code OrcaSlicer generates. It flags low-clearance travel between sequential prints, converts Max Flowrate test measurements into suggested filament limits, and compares sliced settings with optional printer CSV logs.

We built it after a filament-change collision damaged a hotend in our workshop. It runs locally inside OrcaSlicer 2.5+, requires no external dependencies, and never modifies your G-code (`Low risk`).

![Replix Check v0.2.1: Max Flowrate Caliper and CSV Telemetry](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_max_flow_en.png)

## What It Checks

OrcaSlicer already enforces `filament_max_volumetric_speed` and standard nozzle checks when configured. Replix Check covers the gaps around sliced G-code and post-print data:

1. **Sequential (`by object`) low-clearance travel check:** Scans `print_sequence = by object` G-code (including `G2`/`G3` arcs and retract-while-travel moves) and flags travel moves crossing under `1.0 mm` over an already-finished object, including right after a filament change. Built after our shop hit [OrcaSlicer #17990](https://github.com/OrcaSlicer/OrcaSlicer/issues/17990) (fixed upstream in `v2.5.4`), and useful on older versions, custom filament-change G-code, or tight layouts.
2. **Interactive Max Flowrate caliper:** Auto-detects OrcaSlicer's Max Flowrate calibration print. Slide to the height (`mm`) where defects start to read the last clean step and copy a practical cap back into OrcaSlicer, with presets at 70% (Quality) and 86% (Speed) plus an editable target percentage (50% to 95%).
3. **Cross-setting pre-flight checks (active slots only):** Inspects only filament slots that actually extrude (`> 0.01 g`) and reads `nozzle_type` directly from G-code when present. Catches abrasive filaments (`CF`/`GF`/Glow) on brass, `PLA` on a `>= 75 C` multi-material bed, steady part cooling fan `> 35%` on `ABS`/`ASA`/`PA`/`PC`/`PPA` (ignoring overhang/bridge bursts), `0%` fan on `PLA`, Layer 1 to body drops `>= 20 C`, high direct-drive PA (`> 0.12`, skipped on Bowden `retract >= 3.0 mm`), and layer height vs. nozzle diameter. Undeclared optional fields stay separated under **Not set**.
4. **Optional post-print CSV audit:** Attach a **Klipper/Moonraker** or **Replix Core** `.csv` / `.csv.gz` log in memory (`Options -> Attach CSV`) to separate sustained heater temperature drops (`>= 3 C` for `>= 30 s`), melt-zone/extruder ceilings, chamber baseline checks, stopped-early/cancelled prints (noting the last recorded layer height without assuming a flow failure until confirmed), and slicer runtime-estimate drift. The repo includes a standalone `scripts/export_moonraker_csv.py` helper kept outside the plugin so the plugin itself stays strictly offline.
5. **Printable 1-page job sheet (`PDF`) and optional JSON snapshot:** Formats a clean Letter sheet via your browser's print / Save-as-PDF dialog, and optionally copies or downloads an anonymous JSON summary in the browser via **Community** (the plugin Python code itself never writes files to disk).

![Replix Check v0.2.1: Sequential By-Object Low-Clearance Travel Warning](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_light_en.png)

## One-Time Automatic Setup

Enable **Process (Advanced) -> Others -> Slicing pipeline -> Replix Check (Auto Pre-flight)** once, and every `Slice plate` updates automatically. You can also load any `.gcode` manually via **Open G-code**.

Includes 6 themes (`Replix`, `Win 11`, `Orca` in Dark and Light) and an instant `EN / ES` toggle.

## About & Feedback

Replix Check is the free, open-source (Apache-2.0) offline pre-flight preview extracted from **Replix Core**, the print-logging tool we build and run in our workshop (**3DREPLIX**, Mexico).

Source code, Moonraker CSV helper, and issue tracker: `https://github.com/benjamedinam/replix-check`

If a check missed something on your printer/filament or gave a false positive, open an issue or leave a comment with your setup.

---

## Español (México)

Replix Check inspecciona el G-code que genera OrcaSlicer 2.5+: detecta traslados bajos entre piezas secuenciales (`by object`), convierte medidas de **Max Flowrate** en techos sugeridos con porcentaje objetivo editable y compara opcionalmente el G-code contra un CSV real de telemetría.

- **Traslados bajos por objeto (`by object`):** detecta cruces a `< 1.0 mm` o colisiones sobre piezas terminadas (misma clase que `OrcaSlicer #17990`, incluyendo arcos `G2`/`G3`).
- **Vernier Max Flowrate:** desliza a la altura de falla (`mm`) y copia el tope con objetivo editable (preajustes de 70 % Calidad y 86 % Velocidad, ajustable de 50 % a 95 %).
- **Pre-vuelo entre ajustes (sólo slots activos):** abrasivos en latón (lee `nozzle_type` del G-code), `PLA` en cama `>= 75 C`, ventilador constante `> 35 %` en `ABS`/`ASA`/`PA`, saltos Capa 1 -> cuerpo `>= 20 C`, `PA` alto en extrusor directo y altura de capa vs. boquilla.
- **Telemetría CSV opcional:** adjunta un `.csv` de Klipper/Moonraker (`scripts/export_moonraker_csv.py` en el repo) o de **Replix Core** para distinguir caída térmica de calentador, zona de fusión/extrusor o impresión cancelada/detenida antes.
- **Automático (1 sola vez):** `Process (Avanzado) -> Others -> Slicing pipeline -> Replix Check`.
- Local, biblioteca estándar de Python, sólo lectura (`Low risk`) · Apache-2.0 · Previo abierto de **Replix Core** (**3DREPLIX**, México).
