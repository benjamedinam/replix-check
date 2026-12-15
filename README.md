# Replix Check

**Catch volumetric flow spikes, brass-nozzle wear, and risky print settings *before* you hit Print — right inside OrcaSlicer 2.5+.**  
*100 % Offline · Zero Permission Popups (`Low risk`) · Strictly Read-Only · Zero AI Guesswork · Pure Python stdlib.*

Built by **3DREPLIX®** (`Replix Core`) — Engineered in Cuautitlán Izcalli, Mexico.

![Replix Check v0.2 — Dark Mode Volumetric Flow Spike Diagnostics](docs/assets/preview_dark_en.png)

| Light Mode (EN / ES) | Max Flowrate Caliper + Layer-2 Telemetry |
|---|---|
| ![Replix Check v0.2 — Light Mode](docs/assets/preview_light_en.png) | ![Replix Check v0.2 — Max Flowrate Caliper](docs/assets/preview_max_flow_en.png) |

---

## 💬 We Want Your Feedback! (Drop a Comment / Issue)

**Replix Check** is 100 % free, open-source (Apache-2.0), and shaped directly by real 3D printing makers and engineers.  
**Tell us what you think!** Leave a comment on OrcaCloud or open a GitHub Issue with:
- Your **printer + material** and whether the warnings caught something real.
- Any **missing physical check** you want in `v0.3` (cooling, retraction, overhangs, extrusion width, PA, etc.).
- UI/UX ideas or bugs — we read and reply to every single comment.

*(You can also click **Community** at the bottom-right inside the plugin to copy an optional anonymous JSON snapshot — zero filenames, zero STLs, zero network calls.)*

---

## What Problem Does It Solve?

Most slicer plugins either guess with LLMs or wait until spaghetti shows up on camera. **Replix Check** runs **deterministic physics** directly on your active OrcaSlicer preset and sliced `.gcode`, showing the exact origin of every number (`G-CODE`, `MEASURED`, `DECLARED`, `DERIVED`, or `NOT EVALUABLE`):

### 1. Automatic Physical Pre-flight (`R1.1`–`R1.8`) — Any Printer, G-code Only
- **Layer-by-layer volumetric flow curve:** Plots real sliced `mm³/s` per layer against your `filament_max_volumetric_speed`, highlighting the exact excess layer span (`+33 %`, layers `18–24`) with one-click copy.
- **Slot-aware abrasive check:** Flags the exact `CF` / `GF` / `Glow` slot (e.g. `ASA-CF (T1)`) paired with a brass nozzle — and gives a contextual fix guide instead of noisy alerts.
- **Active-slot filtering (AMS / MMU):** Only checks filament slots actually extruded (`> 0.01 g`), avoiding false ASA chamber alerts when slot 1 is ASA but your part prints PLA in slot 4.
- **Thermal, PA, fan & layer geometry:** Catches Layer 1 → body jump `>= 15 °C`, layer height `> 75 %` / `> 90 %` of nozzle diameter, `Pressure Advance > 0.12` (direct-drive sanity check), high part fan (`> 45 %`) on engineering polymers, `0 %` fan on `PLA`, cold beds, and undeclared chamber/nozzle fields cleanly separated under **Not set**.

### 2. Max Flowrate Calibration (`R2`)
- Auto-detects OrcaSlicer's built-in **Max Flowrate** test.
- Slide the **Failure height (Caliper)** control to where print defects begin (`mm`) — with an accessible vertical `Fail` marker and hatched fail bars — to get practical **Quality (70 %)** and **Speed (86 %)** caps ready to paste into OrcaSlicer.

### 3. Optional Layer 2: G-code vs. Real Print Telemetry (`R3`–`R6`)
- *What does "Attach CSV" mean?* It's 100 % optional. If you log real printer temperatures/layers during a print (from **Klipper/Moonraker** or **Replix Core**), attach the `.csv` / `.csv.gz` in memory (`Options → Attach CSV`) to separate whether your bottleneck is:
  - **Heater (`R3`):** Sustained nozzle drop `>= 3.0 °C` for `>= 30 s`.
  - **Hotend melt zone (`R4`):** Heater steady (`±3 °C` chart scale, no false sawtooth) and no motion slowdown — physical limit reached in the nozzle.
  - **Motion / acceleration (`R5`):** Actual print time `> 5 %` slower than G-code plan without pauses (and transparent `actual vs. planned` time when faster than estimated).
  - **Thermal stability & chamber (`R6`):** Oscillation `>= 3.0 °C` or measured chamber below reference.

### 4. Built for Daily Use Inside OrcaSlicer
- **Minimalist v0.2 UI (Dark & Light):** Fits cleanly in `1366×780` and compact `1100×660` laptop panes with zero horizontal clipping and zero forced scroll.
- **6 themes (`Replix`, `Win 11`, `Orca` × Dark/Light)** + instant **`EN / ES`** switch under **Options**.
- **1-page Letter PDF (`PDF`):** Clean vector SVG chart + physical check table ready to save or print.
- **One-click `Community` footer:** Access `@3dreplix`, `benjamin@3dreplix.com`, `3dreplix.com`, and offline anonymous JSON feedback in one click.

---

## Security & `Low Risk` Architecture

| Guarantee | How Replix Check enforces it |
|---|---|
| **Zero internet access** | No `urllib`, `http`, `requests`, or `socket` calls anywhere. Zero external CDNs. |
| **Zero permission popups** | Uses only `orca.host.preset_bundle()`, Orca's local `resources/profiles` covers, the pre-approved `Slicing pipeline` hook, and in-memory `<input type="file">`. Never scans `%TEMP%`. |
| **Strictly read-only** | Never modifies `.gcode`, never writes files, never sends commands to printers. |
| **Zero third-party packages** | `dependencies = []` — 100 % Python standard library, single readable `.py` file (`dist/replix_check_orca.py`), no `exec`/`eval`/`subprocess`. |

---

## Installation (OrcaSlicer 2.5.1 / 2.5.2 / 2.5.3+)

### Option A — OrcaCloud Plugin Hub (Recommended)
1. Open OrcaSlicer 2.5+ → **`File → Plugins → Browse plugins`**.
2. Search **`Replix Check`** and click **Subscribe / Install**.
3. Open the new **`Replix Check`** tab next to `Project`.

### Option B — Local Manual Install
1. Download `replix_check_any.py` (or `dist/replix_check_orca.py`) and `icon.png` from Releases.
2. Copy into your OrcaSlicer plugin folder (or use `File → Plugins → Install local plugin`):
   - **Windows:** `%APPDATA%\OrcaSlicer\orca_plugins\replix_check\`
   - **macOS:** `~/Library/Application Support/OrcaSlicer/orca_plugins/replix_check/`
   - **Linux:** `~/.config/OrcaSlicer/orca_plugins/replix_check/`
3. Restart OrcaSlicer and enable **Replix Check**.

### Optional One-Time Setup for Automatic Slicing (Zero Popups)
To inspect every `Slice plate` automatically without opening files manually:
> **`Process` (toggle Advanced ON) → `Others` → `Slicing pipeline` → select `Replix Check (Auto Pre-flight)`**

*(You can also open any `.gcode` directly from the **`Open G-code`** button inside the tab at any time.)*

---

## Standalone CLI Usage (Python 3.10+, No Dependencies)

```bash
# Layer 1: G-code pre-flight + optional Max Flow caliper height
python -m replix_check \
  --gcode path/to/max_flow.gcode.gz \
  --altura-mm 9.7 \
  --boquilla-material acero_endurecido \
  --impresora "Elegoo Centauri Carbon 2" \
  --salida preflight_report.html

# Layer 2: G-code vs. real print telemetry CSV
python -m replix_check \
  --gcode path/to/max_flow.gcode.gz \
  --csv path/to/telemetry.csv.gz \
  --altura-mm 9.7 \
  --boquilla-material acero_endurecido \
  --temp-min 230 --temp-max 260 \
  --salida layer2_report.html
```

### Run Unit Tests & Rebuild Single-File Plugin
```bash
python -m unittest discover -s tests -v
python scripts/empaquetar_plugin_orca.py
```

---

## Honest Limits & Replix Core

- **Replix Check** measures and diagnoses the slicing/printing process; it **does not certify or guarantee mechanical strength** of printed parts.
- **Replix Check** (open source, Apache-2.0) provides local pre-flight & calibration diagnostics without cryptographic signing.
- **Replix Core** (private production platform by **3DREPLIX®**) adds live MQTT/Moonraker telemetry capture, spool/drying traceability, and ECDSA P-256 + RFC 3161 signed Digital Product Passports.

---

## Resumen en Español (México)

**Replix Check v0.2** es el plugin gratuito, abierto y de **sólo lectura** de **Replix Core** (**3DREPLIX®**, Cuautitlán Izcalli, México) para **OrcaSlicer 2.5+**:
- **Cero popups y `Low risk`:** 100 % biblioteca estándar de Python, sin internet, sin modificar tu G-code ni mandar órdenes a la impresora.
- **Pre-vuelo físico (`R1.1`–`R1.8`):** detecta boquilla de latón con filamento abrasivo exacto (por slot), altura de capa excesiva, salto térmico Capa 1 → cuerpo, `Pressure Advance` alto, ventilador incompatible con ASA/ABS/PLA, cámara faltante (sólo en los slots usados) y gráfica real de flujo volumétrico capa por capa con zona exacta de exceso.
- **Calibración Max Flowrate (`R2`):** desliza el Vernier a la altura de falla y obtén techos de **Calidad (70 %)** y **Velocidad (86 %)** con marcador accesible de corte.
- **Capa 2 opcional con CSV (`R3`–`R6`):** cruza tu G-code contra telemetría real para separar calentador, boquilla o ejes.
- **¡Queremos leer tu opinión!** Déjanos un comentario en OrcaCloud o un Issue en GitHub con tu impresora, material y qué revisión física te gustaría ver en `v0.3`.

### Contacto y Comunidad
- **Instagram:** `@3dreplix`
- **Correo:** `benjamin@3dreplix.com`
- **Web:** `3dreplix.com`
- **Licencia:** Apache-2.0
