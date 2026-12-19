# Changelog

All notable changes to **Replix Check** are documented in this file.

## [0.3.0] - 2026-12-18

### Added
- **Single-pass per-layer profiling (`laminadores/orca.py`):** Extends `capas_plan` with steady and burst part-cooling fan % (`M106`/`M106 P0`/`M107`, ignoring auxiliary fans `P2`/`P3`), max extrusion speed (`vel_max_mms`), time-weighted mean volumetric flow (`flujo_medio_mm3s`), extrusion time/volume (`tiempo_extrusion_s`, `vol_extrusion_mm3`, plus `tiempo_extrusion_total_s`), ordered unique `;TYPE:...` line features, filament-change detection (`T0`..`T15`, `M6211`, `; CHANGE_FILAMENT`), and exact UTF-8 byte offsets (`byte_inicio`, `byte_fin`) to align Klipper `virtual_sdcard.file_position`. Preserves exact line endings in `abrir_lineas_gcode` via `newline=""`.
- **Asymmetric Z-height failure inspection (`inspeccion_altura.py`):** Pure module that locates the closest layer to any operator-measured `Z mm` and inspects `[C-5 .. C+2]` against baseline `[C-11 .. C-6]` for observable facts only: `FLUJO_SALTO`, `TEMP_CAMBIO`, `VENTILADOR_CAMBIO` (delta within the user's own G-code), `VELOCIDAD_O_TIPO`, `CAMBIO_FILAMENTO`, `TRASLADO_BAJO`, and `TELEMETRIA_VENTANA`. Honestly reports when G-code did not meaningfully change in that window so mechanical or filament causes are checked instead.
- **Operational margin triangle (`margen_operativo`) & live browser inspection (`diagnostico_cuello.py`, `__main__.py`):** Reports declared profile cap (`DECLARADO`), sliced G-code peak + `%` of extrusion time `>= 85%` of reference (`G-CODE`/`DERIVADO`), and measured ceiling (`MEDIDO` or `NO_EVALUABLE`) with editable target convention (`50%–95%`, default `86%`). Embeds compact `capas_inspeccion` for instant browser-side inspection at any `Z mm`, and adds CLI flag `--measured-flow` / `--flujo-medido`.
- **Klipper `virtual_sdcard.file_position` alignment (`scripts/export_moonraker_csv.py`, `telemetria_csv.py`):** Adds `File_Position` to the standalone Moonraker CSV logger (clarifying live polling records the full print beyond Moonraker's default ~20 min `/server/temperature_store` buffer) and exposes `alinear_telemetria_con_capas(...)`, reporting `alineacion_telemetria` as `POSICION_GCODE` or `CAPA`.
- **1-click anonymized workshop demos (`casos_taller.py`):** Two anonymized real-shop cases built directly through `diagnosticar(...)`: `by object` failure near `Z = 14.4 mm` with filament change (`M6211`) and `PolyLite ASA` Max Flowrate calibration + aligned CSV telemetry (`54` layers, `z_max = 16.84 mm`, `26.6 mm³/s` clean / `27.0 mm³/s` fail at `9.7 mm`, chamber `36 °C`).
- **v0.3.0 minimalist UI (`reporte_html.py`):** Adds the universal height inspection bar (numeric input + slider + clear button + `MEDIDO` tag + coral vertical chart marker + live window breakdown) for any G-code, the compact margin triangle with optional measured-flow input, explicit editable-convention label, and 1-click workshop demo buttons in the initial empty state and `Options` menu with full `ES / EN` parity and zero external URLs (`Low risk` preserved).

## [0.2.1] - 2026-12-18

### Added
- **Sequential (`by object`) low-clearance travel detector (`laminadores/traslados.py`):** Single-pass stdlib check for `print_sequence = by object` G-codes (supporting `G0`/`G1`/`G2`/`G3` straight and curved moves, simultaneous XY+retract moves, post-start crossings, and end-of-G-code travels) that flags travel moves passing `< 1.0 mm` over or colliding with an already-finished object, including right after filament changes (`T0`..`Tn` / `M6211`). Built after hitting `OrcaSlicer #17990` (fixed upstream in OrcaSlicer `v2.5.4`).
- **Multi-material `PLA` on hot bed check:** Flags active `PLA` slots sliced with bed temperature `>= 75 C`.
- **Automatic `nozzle_type` parsing from G-code:** Reads `nozzle_type` (`hardened_steel`, `brass`, `stainless_steel`, `tungsten_carbide`, etc.) and `retract_length` directly from OrcaSlicer G-code metadata when present.
- **Editable Max Flowrate target percentage:** Added a `50%` to `95%` numeric target input alongside the `Quality (70%)` and `Speed (86%)` presets.
- **Standalone Klipper/Moonraker CSV exporter (`scripts/export_moonraker_csv.py`):** Pure-stdlib helper kept outside the OrcaSlicer plugin bundle so the plugin stays network-free (`Low risk`).
- **English CLI flags:** Added `--height-mm`, `--clean-ceiling`, `--profile-flow`, `--printer`, `--nozzle-mm`, `--nozzle-material`, `--colors`, `--printer-image`, `--theme`, `--output`, and `--open` alongside existing Spanish aliases.

### Fixed
- **Flow-cap warning threshold:** Standard slices reaching `90%` to `100%` of `filament_max_volumetric_speed` no longer trigger a warning (OrcaSlicer clamps to that cap by design). Warnings only fire if sliced G-code exceeds the declared cap by `> 15%`.
- **Contextual copy button:** The copy-limit button now appears only on Max Flowrate calibration prints when a new ceiling is calculated.
- **Severe thermal drop, pause-gap, and deviation accuracy (`telemetria_csv.py`, `diagnostico_cuello.py`):** Warmup filtering now applies only until the hotend first reaches target temperature so severe mid-print drops (`> 10 C`) are never discarded; sampling gaps `> 15 s` (e.g., across pauses) reset the sustained-drop timer; transition-only logs report `In transition` instead of `0.0 C`; steady-state reporting uses actual max deviation instead of the 95th percentile; Layer 1 target temperature is seeded before body tracking so Layer 1 to Layer 2 cooldown ramps do not pollute body min/max.
- **Aborted, cancelled, completed print status & CSV isolation (`plugin_orca.py`, `diagnostico_cuello.py`):** Telemetry parsing now respects explicit `COMPLETE` / `CANCELLED` / `ERROR` CSV states alongside layer/progress heuristics, records the last printed Z height on stopped Max Flowrate prints as a reference without fabricating a melt-zone failure until confirmed by caliper, clears stale CSV telemetry automatically when loading a different G-code, and labels faster-than-estimated runs as **Slicer est. high** (`actual s vs estimated s`).
- **Pre-flight rule thresholds:** Raised Layer 1 to body thermal-jump threshold from `15 C` to `20 C`, switched engineering-polymer cooling checks to steady floor fan speed (`> 35%`, ignoring overhang/bridge bursts), and skipped high-PA direct-drive warnings on Bowden profiles (`retract_length >= 3.0 mm`).
- **UI clarity and signed collision badges:** Preserved negative collision distances (`-0.60 mm collision`) in the headline badge, separated CSV telemetry into its own **Print telemetry (CSV)** block, stripped leading 16-char hex hashes from displayed filenames, hid empty physical chips, and positioned the Max Flowrate `Normal profile` badge cleanly above the bars.

## [0.2.0] - 2026-12-14

### Changed
- **Diagnostic UI redesign (Dark & Light):** Borderless 2-column layout derived from the `Replix Check` palette.
- **Single-row top bar & popover:** Moved theme/style/language selectors (`Dark`/`Light`, `Replix`/`Win 11`/`Orca`, `ES`/`EN`), live preset reload, `Attach CSV`, `Community`, and `Guide` into a popover with inline SVG icons.
- **Finding prioritization:** Measured physical findings sort above undeclared optional fields, which live in a dedicated **Not set** section.
- **Volumetric flow & thermal SVG charts:** Two-tone `<clipPath>` curve and minimum `+-3 C` Y-axis scale on thermal telemetry charts.
- **Profile-only initial state:** Clearly indicates when only the active OrcaSlicer preset is loaded before slicing a `.gcode`.

## [0.1.0] - 2026-11-28

### Added
- Native **OrcaSlicer 2.5+** single-file plugin (`dist/replix_check_orca.py`, pure Python stdlib, `dependencies = []`, tested on OrcaSlicer 2.5.1, 2.5.2, and 2.5.3).
- Read-only `Low risk` design: uses `orca.host.preset_bundle()`, local `resources/profiles` printer thumbnails, `SlicingPipelineCapabilityBase` (`psGCodePostProcess`), and in-memory file pickers.
- Pre-flight physical checks, Max Flowrate calibration assistant, optional CSV telemetry diagnostics, 6 themes with `EN / ES` toggle, 1-page printable job sheet, offline `Community` panel, and standalone CLI.
