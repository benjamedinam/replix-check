# Replix Check

Replix Check inspects the G-code OrcaSlicer generates. It explains what changed in your G-code near a failure height (`Z mm`), compares your profile limit against sliced flow and your measured ceiling, flags low-clearance travel between sequential prints, converts Max Flowrate caliper measurements into suggested limits, and compares sliced settings with optional printer CSV logs.

We built it after a filament-change collision damaged a hotend in our workshop. It runs locally inside OrcaSlicer 2.5+, requires no external dependencies (`dependencies = []`), never writes files or makes network requests (`Low risk`), and is released under Apache-2.0.

![Replix Check v0.3.0: Max Flowrate Caliper and CSV Telemetry](docs/assets/preview_max_flow_en.png)

---

## What It Checks

OrcaSlicer already enforces `filament_max_volumetric_speed` and handles standard nozzle checks when configured. Replix Check inspects the resulting `.gcode` (and optional printer telemetry `.csv`) for gaps around slicing and real prints:

### 1. Failure-Height G-code Inspector (`Inspect height (mm)`) & Operational Margin
- Set any failure height (`Z mm`) on **any G-code** (not just calibration tests) to inspect an asymmetric layer window (`C-5 .. C+2` vs. baseline `C-11 .. C-6`) and list observable G-code changes: flow jumps, nozzle/bed target changes, part fan deltas, speed jumps / new critical line types (`Bridge`, `Overhang wall`, `Top surface`, `Solid infill`), filament changes, sequential low-clearance travels, and aligned printer telemetry.
- Groups multi-object sequential prints by object (`obj_idx`) so adjacent objects never contaminate each other's window.
- Compact **Operational Margin** strip separates declared profile cap (`DECLARED` / `G-CODE`), sliced `P98` + `Max` peak + exact segment time `>= 85%` (`G-CODE`), and your optional measured ceiling (`MEASURED`) — never inventing a margin when unmeasured.
- Includes two built-in anonymized workshop recreations (1-click demo) so you can explore the full workflow before slicing.

### 2. Sequential (`by object`) Low-Clearance Travel Check
- Scans `print_sequence = by object` G-code in a single pass (including `G2`/`G3` arc extrusion and curved arc travels, `G90`/`G91`/`G92` physical coordinates, simultaneous XY+retract moves, post-start crossings, and end-of-print travels) and flags travel moves passing under `1.0 mm` over an already-finished object, including right after a toolchange (`T0`..`Tn` or `M6211`).
- Explicitly warns if a very dense file exceeds the 250,000-segment 2D map cap so incomplete geometric coverage never produces a blind green pass.
- Built from a real multi-color `by object` collision in our shop that snapped a hotend heatbreak ([OrcaSlicer #17990](https://github.com/OrcaSlicer/OrcaSlicer/issues/17990), fixed upstream in OrcaSlicer `v2.5.4`). Still catches regressions, older slicer versions, custom filament-change G-code, and tight object layouts.

![Replix Check v0.3.0: Sequential By-Object Collision Check in Light Mode](docs/assets/preview_light_en.png)

### 3. Interactive Max Flowrate Caliper
- Auto-detects OrcaSlicer's built-in **Max Flowrate** calibration print and automates the height-to-flow lookup from Orca's calibration workflow.
- Slide the caliper to the height (`mm`) where defects begin to read the last clean step (`mm3/s`) and copy a practical cap back into OrcaSlicer.
- Includes **Quality (70%)** and **Speed (86%)** presets plus an editable target percentage (`50%` to `95%`).
- If an attached telemetry CSV shows the print was cancelled or stopped early, Replix Check notes the last recorded layer height as a reference without inventing a melt-zone failure until you confirm the defect height on the part.

### 4. Cross-Setting Pre-Flight Checks (Active Slots Only)
- Reads `nozzle_type`, `retract_length`, `layer_height`, bed temperature, and `print_sequence` directly from the sliced G-code when present.
- Evaluates only filament slots that actually extrude (`> 0.01 g`), avoiding warnings from idle AMS/MMU slots:
  - Abrasive filaments (`CF`, `GF`, Glow) paired with a brass nozzle.
  - `PLA` loaded on a `>= 75 C` multi-material bed.
  - Steady part cooling fan `> 35%` on `ABS`, `ASA`, `PA`, `PC`, or `PPA` (using the steady floor fan speed so bridge/overhang bursts do not trigger false alarms) and `0%` fan on `PLA`.
  - Layer 1 to body nozzle temperature jump `>= 20 C`.
  - High Pressure Advance (`> 0.12`, skipped on Bowden setups with `retract_length >= 3.0 mm`).
  - Layer height `> 75%` or `> 90%` of nozzle diameter, and cold beds on engineering polymers.
  - Sliced G-code flow exceeding the declared `filament_max_volumetric_speed` by `> 15%` (for multi-slot mismatches or post-processing scripts), while standard slices clamped to the profile stay quiet.
- Undeclared optional inputs (such as chamber temperature on an unheated printer) are grouped separately under **Not set**.

![Replix Check v0.3.0: Standard Print Pre-Flight in Dark Mode](docs/assets/preview_dark_en.png)

### 5. Optional Post-Print Telemetry Comparison (CSV + Klipper `File_Position`)
- Once G-code leaves the slicer, OrcaSlicer cannot observe what happened on the printer.
- Load an optional `.csv` / `.csv.gz` log in memory via **Options -> Attach CSV** to align samples with exact G-code layers via Klipper's `File_Position` byte offset (with mixed fallback to `Current_Layer`) and review telemetry separately from pre-flight findings:
  - **Heater:** Flags sustained nozzle temperature drops (`>= 3.0 C` below target for `>= 30 s`, including severe drops `> 10 C` after warmup) or steady-state oscillation (`>= 3.0 C`), excluding Layer 1 to Layer 2 intentional cooldown ramps, and reports actual max deviation.
  - **Melt zone vs. extruder:** When no sustained heater drop is detected on a Max Flowrate print, flags the measured ceiling as a likely melt-zone or extruder-slip limit.
  - **Runtime:** Respects explicit `COMPLETE` / `CANCELLED` states when present, flags real prints `> 5%` slower than planned (motion/acceleration limits), marks aborted prints as **Stopped early**, and notes **Slicer est. high** when a print finishes much faster than Orca's estimate.
  - **Chamber:** Flags measured chamber temperatures below typical engineering-polymer baselines (`ASA`/`ABS`/`PA`/`PC`).

#### Recording CSV Logs from Klipper / Moonraker
To keep the OrcaSlicer plugin free of network code (`Low risk`), the Klipper/Moonraker CSV logger lives as a standalone stdlib script in this repository (`scripts/export_moonraker_csv.py`):

```bash
python scripts/export_moonraker_csv.py \
  --host 192.168.1.50 \
  --output print_log.csv \
  --stop-when-done
```

`--host` accepts a bare hostname/IP, `host:port`, or a full `http(s)://...` URL. Pass `--chamber-sensor "temperature_sensor chamber"` if your Klipper config exposes a chamber thermistor, then load `print_log.csv` inside Replix Check via **Options -> Attach CSV**.

### 6. Printable 1-Page Job Sheet & UI
- **PDF & optional JSON export:** Clicking **PDF** opens your browser's native print / Save-as-PDF dialog with a clean 1-page Letter sheet; **Community** also offers an opt-in browser-triggered JSON copy/download. The plugin Python code itself never writes files to disk.
- **6 themes (`Replix`, `Win 11`, `Orca` in Dark and Light)** + instant `EN / ES` language switch under **Options**.
- Fits `1366x768` and compact `1100x660` laptop panes without horizontal overflow.

---

## Security & Architecture

| Guarantee | Implementation |
|---|---|
| **Offline plugin** | No `urllib`, `http`, `requests`, or `socket` calls inside `dist/replix_check_orca.py`. No external CDNs. |
| **No permission popups** | Uses only `orca.host.preset_bundle()`, local Orca `resources/profiles` printer covers, the opt-in `Slicing pipeline` hook, and in-memory `<input type="file">`. Never scans `%TEMP%`. |
| **Read-only plugin** | Never modifies `.gcode`, never writes files from Python, never sends commands to printers (PDF print and optional anonymous JSON download are browser-initiated only). |
| **Pure Python stdlib** | `dependencies = []`, single readable `.py` file (`dist/replix_check_orca.py`), no `exec`, `eval`, or `subprocess`. |

---

## Installation (OrcaSlicer 2.5+)

### Option A: OrcaCloud Plugin Hub (Recommended)
1. Open OrcaSlicer 2.5+ -> **File -> Plugins -> Browse plugins**.
2. Search **Replix Check** and click **Subscribe / Install**.
3. Open the **Replix Check** tab next to `Project`.

### Option B: Local Manual Install
1. Download `replix_check_any.py` (or `dist/replix_check_orca.py`) and `icon.png` from Releases.
2. Copy them into your OrcaSlicer plugins folder (or use **File -> Plugins -> Install local plugin**):
   - **Windows:** `%APPDATA%\OrcaSlicer\orca_plugins\replix_check\`
   - **macOS:** `~/Library/Application Support/OrcaSlicer/orca_plugins/replix_check/`
   - **Linux:** `~/.config/OrcaSlicer/orca_plugins/replix_check/`
3. Restart OrcaSlicer and enable **Replix Check**.

### Optional One-Time Setup for Automatic Slicing
To update the report automatically after every `Slice plate`:
> **Process (Advanced ON) -> Others -> Slicing pipeline -> select `Replix Check (Auto Pre-flight)`**

You can also inspect any `.gcode` manually at any time via **Open G-code**.

---

## Standalone CLI Usage (Python 3.10+, No Dependencies)

```bash
# Pre-flight + optional Max Flowrate caliper height
python -m replix_check \
  --gcode path/to/max_flow.gcode.gz \
  --height-mm 9.7 \
  --profile-flow 19.0 \
  --nozzle-material acero_endurecido \
  --printer "Elegoo Centauri Carbon 2" \
  --output preflight_report.html

# Compare G-code against a real printer telemetry CSV
python -m replix_check \
  --gcode path/to/max_flow.gcode.gz \
  --csv path/to/print_log.csv \
  --height-mm 9.7 \
  --temp-min 230 --temp-max 260 \
  --output telemetry_report.html
```

*(Spanish CLI aliases such as `--altura-mm` and `--salida` remain supported for backward compatibility.)*

### Run Tests & Rebuild Single-File Plugin

```bash
python -m unittest discover -s tests -v
python scripts/empaquetar_plugin_orca.py
```

---

## Scope & About

- Replix Check inspects G-code settings and attached telemetry logs; it does not certify or guarantee mechanical part strength.
- **Replix Check** (this repository, Apache-2.0) is the free, open-source offline pre-flight preview extracted from **Replix Core**, the internal print-logging tool built and used at **3DREPLIX** (Cuautitlán Izcalli, Mexico).

## Feedback & Contact

If you hit a false positive, a missing check, or a printer/slicer quirk, open a GitHub Issue with your printer, material, and a small G-code snippet.

- **GitHub Issues:** `https://github.com/benjamedinam/replix-check/issues`
- **Workshop:** `3dreplix.com` · Instagram `@3dreplix` · `benjamin@3dreplix.com`
- **License:** Apache-2.0

---

## Resumen en Español (México)

**Replix Check v0.3.0** es el previo abierto, gratuito y de sólo lectura de **Replix Core** (**3DREPLIX**, Cuautitlán Izcalli, México) para **OrcaSlicer 2.5+**:

- **¿Falló a una altura? (`Z mm`):** inspecciona una ventana asimétrica (`C-5 .. C+2`) sobre cualquier G-code (separado por pieza en `by object`) y muestra qué cambió realmente en flujo, temperatura, ventilador, velocidad, tramos críticos, cambios de filamento y telemetría.
- **Triángulo de margen operativo:** separa perfil declarado, `P98` / `Máx` del G-code con % de tiempo real por segmentos y tu techo medido opcional (nunca inventa margen sin prueba física).
- **Traslados bajos por objeto (`by object`):** detecta cruces a `< 1.0 mm` o colisiones sobre piezas terminadas (misma clase que `OrcaSlicer #17990`, incluyendo arcos `G2`/`G3`, `G92` físico y aviso explícito si la cobertura geométrica es parcial).
- **Vernier interactivo Max Flowrate:** desliza a la altura de falla (`mm`) y copia el tope con objetivo editable (preajustes de 70 % Calidad y 86 % Velocidad, ajustable de 50 % a 95 %).
- **Pre-vuelo entre ajustes (sólo slots activos):** abrasivos vs. latón (leyendo `nozzle_type` del G-code), `PLA` en cama `>= 75 C`, ventilador constante `> 35 %` en `ABS`/`ASA`/`PA`, salto térmico Capa 1 -> cuerpo `>= 20 C`, `PA` alto en extrusor directo y altura de capa vs. boquilla.
- **Telemetría CSV opcional con `File_Position`:** compara tu G-code contra un CSV real de Klipper/Moonraker (`scripts/export_moonraker_csv.py`) o **Replix Core** alineado por byte del G-code para separar caída térmica de calentador, zona de fusión/extrusor o impresión cancelada/detenida antes.
- Local, biblioteca estándar de Python, sin red, recreaciones anonimizadas de taller en 1 clic y `Low risk`.
