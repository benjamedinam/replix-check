# Changelog

All notable changes to **Replix Check** are documented in this file.

## [0.4.1] - 2027-01-01

### Fixed & Hardened
- **Exact 2D supercover & full XY-capsule clearance (`laminadores/traslados.py`, `laminadores/orca.py`):** Replaced naive spatial-cell sampling with exact 2D supercover cell traversal so diagonal segments crossing cell corners never escape indexing; minimized travel `Z` across the full XY contact interval (`dist <= 0.6 mm` nozzle radius) instead of only centerline/endpoints; switched unlabeled object Z-drop detection (`>= 0.15 mm`) to integer microns (`>= 150 µm`) to prevent IEEE-754 float misses (`0.35 -> 0.20 mm`).
- **Curved microsegments, flow histogram & stationary purges (`laminadores/orca.py`):** Integrated extruded microsegments (`>= 0.05 mm`) into volumetric flow, duration, and histogram metrics so fine curved toolpaths no longer report zero time or miss over-cap flows; refined histogram resolution to `0.01 mm³/s` to eliminate mid-bin rounding drops; excluded zero-XY stationary purges from Layer 1 and object bounding footprints.
- **Abrasive filament & multi-material per-slot checks (`laminadores/base.py`, `diagnostico_cuello.py`):** Recognized numeric fiber suffixes (`PA6-CF20`, `PA6-GF25`, etc.) while preventing false abrasive warnings on `Polycarbonate`; evaluated steady cooling fan and Pressure Advance per active slot so `PLA` cooling never triggers false technical-polymer fan alerts on `ASA`.
- **Plate switching, stale CSV & diff preservation (`plugin_orca.py`):** Cleared attached CSV telemetry on plate/project change or slice invalidation; kept `ultimo_laminado_comparable` separate from live `PERFIL` so slicing followed by export still computes `2→0 crossings` diffs; bound `PlateSelected` invalidation against delayed `psGCodePostProcess` workers so switching plates before hook entry cannot publish a previous plate's report.
- **Dock thermal cards, caliper bounds & multi-slot PDF honesty (`diagnostico_cuello.py`, `panel_dock.py`, `reporte_html.py`):** Surfaced CSV thermal/melt-zone/runtime diagnoses inside the Dock cards (eliminating `Review` + `No conflicts`), replaced `6c` with explicit `6 layers` / `6 capas`, rejected out-of-range Max Flowrate caliper heights (`> z_max`) and disabled Copy, promoted live-loaded Max Flowrate + steady CSV sessions to `ZONA_FUSION_BOQUILLA` on height change, marked mixed multi-slot caps (`16/30`) as `Not comparable` in Margin Triangle, Flow Chart, and 1-page PDF (no false `158 %`), and expanded telemetry height-report container (`176px`) to prevent clipping.
- **Docs & OrcaCloud listing (`docs/ORCACLOUD_DESCRIPTION.md`, `README.md`):** Updated `docs/ORCACLOUD_DESCRIPTION.md` from `v0.2.1` to `v0.4.1` with fresh screenshots and calibrated opening copy matching verified offline behavior.

## [0.4.0] - 2026-12-31

### Added
- **Docked Quick Panel (`panel_dock.py`, `UiDockPanel` ~310 px):** Opens automatically inside OrcaSlicer (`on_load`) alongside Preview/Prepare with a clean 2-level workflow:
  - **Live Profile state (before slicing):** Displays active printer, filament colors, nozzle diameter/material, layer height, flow cap, nozzle/bed targets, and 1-click actions (`Open full diagnostics`, `Open G-code`, `Z height`).
  - **Live G-code verdict (`Review` / `Warning` / `Ready`):** Shows the top 2 physical findings with SVG hero graphics (X-Z collision preview, fan, temperature, or flow gauge), a 2×2 real metrics grid (`Peak flow`, `Height · Layers`, `Nozzle / Bed`, `Time · Mode`), and direct jumps into Level 2 (`Z height` or `View chart & details`).
  - **In-RAM slice-to-slice diff:** When you fix a conflict and re-slice/export, shows concrete progress (e.g., `2→0 crossings`).
  - **Non-spam native notifications:** Deduplicated OrcaSlicer toast on real risks only (zero notifications when green; graceful fallback to a standard window on OrcaSlicer 2.5.0 without `create_dock_panel`).
- **X-Z Elevation & Layer 1 X-Y Trajectory Diagrams (`laminadores/orca.py`, `reporte_html.py`):** Visualizes finished objects, magnified X-Z collision paths with signed clearance badges (e.g., `-1.60 mm`), Layer 1 X-Y bed footprint, height-to-base ratio (`H/base`), and a dedicated **Extrusion time per layer (`s`)** sub-view.
- **Exact OrcaSlicer Setting Paths (`diagnostico_cuello.py`):** Actionable card (`What to check in OrcaSlicer`) pointing to verified OrcaSlicer UI paths in both English and Spanish (e.g., `Process › Others › Special mode`, `Filament › Cooling` / `Refrigeración`) with concrete `From → To` hints and a visible `v0.4.0` version badge in both panels.

### Fixed & Hardened
- **Guaranteed `Low risk` without permission popups:** Kept automatic G-code inspection strictly inside the official `psGCodePostProcess` slicing pipeline hook (export/send) plus in-memory `Open G-code`, with zero `threading.Thread`, zero `%TEMP%` scanning, and zero disk reads outside the hook. Invalidates stale reports automatically when switching plates, cancelling, or slicing without the hook enabled.
- **Sequential (`by object`) geometry & collision hardening (`laminadores/traslados.py`, `laminadores/orca.py`):** Detects pure vertical Z descents, short sequential objects (`>= 0.15 mm` Z drop without `; printing object` labels), `G2`/`G3` arc bounding boxes, and nearly-parallel diagonal travels that cross high early and collide at the endpoint.
- **Multi-slot flow honesty (`laminadores/base.py`, `diagnostico_cuello.py`, `reporte_html.py`):** Resolves `filament_max_volumetric_speed` strictly from active slots with positive limits (`> 0`), never borrows slot 1's cap for an uncapped slot 2, never emits `0.0` as a profile limit, flags uncapped active slots explicitly, and keeps Level 1 Dock and Level 2 Margin Triangle 100 % consistent (`Not comparable`).
- **HTML/JS injection & state hardening (`panel_dock.py`, `reporte_html.py`, `plugin_orca.py`):** Switched template substitution to single-pass `re.sub` (preventing token injection from filenames/metadata), escaped `<!--` in inline JSON, serialized post-slice state updates atomically with plate selection, and aligned Dock status when only optional chamber temperature is unset (`Ready` unless `print_sequence` or real risks are flagged).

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
