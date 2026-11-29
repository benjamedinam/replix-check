# Replix Check

**Read-only 3D print pre-flight & volumetric flow bottleneck diagnostics inside OrcaSlicer 2.5+.**  
*Zero fabricated data · Zero permission popups · Zero cloud uploads · 100 % Python standard library.*

Built by **3DREPLIX®** (`Replix Core`) — Engineered in Cuautitlán Izcalli, Mexico.

---

## What Replix Check Does (EN)

Most slicer tools either guess with AI chatbots or wait until a print fails on camera. **Replix Check** runs **deterministic physics** directly inside OrcaSlicer before and after you print, telling you the exact origin of every number (`G-CODE`, `MEASURED`, `DECLARED`, `DERIVED`, or `NOT EVALUABLE`):

### 1. Automatic Physical Pre-flight (`R1.1`–`R1.8`) — Any Printer, G-code Only
- **Abrasive vs. brass check:** Flags `CF` / `GF` / `Glow` filaments paired with a brass nozzle.
- **Active-slot aware:** Multi-color / AMS / MMU profiles only evaluate the slots actually extruded (`> 0.01 g`), avoiding false chamber warnings when slot 1 is ASA but the part only prints PLA in slot 4.
- **Layer height vs. nozzle diameter:** Flags layers `> 75 %` (warning) and `> 90 %` (critical).
- **Thermal & environment checks:** Layer 1 → body jump `>= 15 °C`, cold bed or missing chamber for `ASA`/`ABS`/`PA`/`PC`/`PPA`, and temperature outside your declared TDS range.
- **Pressure Advance & cooling sanity:** Flags `PA > 0.12` (common Bowden value accidentally left on direct-drive), high part cooling (`> 45 %`) on engineering polymers, or `0 %` fan on `PLA`.
- **Layer-by-layer volumetric flow curve:** Plots real sliced flow (`mm³/s`) per layer against your `filament_max_volumetric_speed` ceiling and alerts when any layer hits `>= 90 %` of your limit.

### 2. Max Flowrate Calibration (`R2`)
- Recognizes OrcaSlicer's **Max Flowrate** test automatically.
- Drag the interactive **Caliper (Vernier)** slider to the failure height (`mm`) and get practical **Quality (70 %)** and **Speed (86 %)** volumetric ceilings ready to copy into OrcaSlicer in one click.

### 3. Optional Layer 2: G-code vs. Real Print (`R3`–`R6`)
- Attach a real print telemetry `.csv` / `.csv.gz` (from **Replix Core** or Klipper logs) in memory (`📈 CSV`) to separate whether your real bottleneck is:
  - **Heater (`R3`):** Sustained drop `>= 3.0 °C` for `>= 30 s`.
  - **Nozzle / melt zone (`R4`):** Heater steady & rhythm on target, physical limit reached in hotend.
  - **Motion / acceleration (`R5`):** Actual print time `> 5 %` slower than G-code plan without pauses.
  - **Thermal stability & chamber (`R6`):** Oscillation `>= 3.0 °C` or measured chamber below reference.

### 4. Built-in UI & Export Features
- **6 native themes** (`macOS 27 Glass`, `Windows 11 Fluent 2`, `OrcaSlicer 2.5 Native` × Dark / Light) with **English & Spanish (`EN / ES`)** toggle.
- **Real local printer image** (reads OrcaSlicer's bundled printer covers) + live **1–16 filament color aura**.
- **`🖨 PDF` 1-page Letter Pre-flight Sheet:** Clean vector SVG flow chart, 4 KPIs, and physical check table ready to save or print.
- **`💬 Community` (100 % offline opt-in):** Copy or download an anonymous physics JSON snapshot (zero filenames, zero STLs, zero IPs/secrets) or suggest new parameters to measure.

---

## Security & `Low Risk` Architecture

| Guarantee | How Replix Check enforces it |
|---|---|
| **Zero internet access** | No `urllib`, `http`, `requests`, or `socket` calls anywhere. Zero external CDNs. |
| **Zero permission popups** | Uses only `orca.host.preset_bundle()`, Orca's `resources/profiles` covers, the pre-approved `Slicing pipeline` hook, and browser `<input type="file">` in memory. Never scans `%TEMP%`. |
| **Strictly read-only** | Never modifies `.gcode`, never writes files, never sends commands to printers. |
| **Zero third-party packages** | `dependencies = []` — 100 % Python standard library, single readable `.py` file (`dist/replix_check_orca.py`), no `exec`/`eval`/`subprocess`. |

---

## Installation (OrcaSlicer 2.5.1 / 2.5.2 / 2.5.3+)

### Option A — OrcaCloud Plugin Hub (Recommended)
1. Open OrcaSlicer 2.5+ → **`File → Plugins → Browse plugins`**.
2. Search **`Replix Check`** and click **Subscribe / Install**.
3. Open the new **`Replix Check`** tab next to `Project`.

### Option B — Local Manual Install
1. Download `dist/replix_check_orca.py` and `dist/icon.png` from Releases.
2. Copy both files into your OrcaSlicer plugin folder:
   - **Windows:** `%APPDATA%\OrcaSlicer\orca_plugins\replix_check\`
   - **macOS:** `~/Library/Application Support/OrcaSlicer/orca_plugins/replix_check/`
   - **Linux:** `~/.config/OrcaSlicer/orca_plugins/replix_check/`
3. Restart OrcaSlicer and enable **Replix Check** in **`File → Plugins`**.

### Optional One-Time Setup for Automatic Slicing (Zero Popups)
To inspect every `Slice plate` automatically without opening files manually:
> **`Process` (toggle Advanced ON) → `Others` → `Slicing pipeline` → select `Replix Check (Auto Pre-flight)`**

*(You can also open any `.gcode` directly from the **`📄 G-code`** button inside the tab at any time.)*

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

**Replix Check** es el plugin abierto y de **sólo lectura** de **Replix Core** (**3DREPLIX®**, Cuautitlán Izcalli, México) para **OrcaSlicer 2.5+**:
- **Cero popups y `Low risk`:** 100 % biblioteca estándar de Python, sin internet, sin modificar tu G-code ni mandar órdenes a la impresora.
- **Pre-vuelo físico (`R1.1`–`R1.8`):** detecta boquilla de latón con fibra/Glow, altura de capa excesiva, salto térmico Capa 1 → cuerpo, `Pressure Advance` alto, ventilador incompatible con ASA/ABS/PLA, cámara faltante (sólo en los slots realmente usados) y gráfica real de flujo volumétrico capa por capa contra el límite de tu perfil.
- **Calibración de Flujo Máximo (`R2`):** desliza el Vernier a la altura de falla y obtén techos de **Calidad (70 %)** y **Velocidad (86 %)** listos para copiar a OrcaSlicer.
- **G-code vs. Impresión real (`R3`–`R6`, opcional con CSV):** cruza tu G-code contra telemetría real para separar si limita el calentador, la boquilla o los ejes.
- **Incluye `🖨 PDF` (Mini Ficha Carta de 1 hoja), 6 temas (macOS, Win 11, Orca), `EN/ES` y panel `💬 Comunidad` offline.**

### Contacto y Comunidad
- **Instagram:** `@3dreplix`
- **Correo:** `benjamin@3dreplix.com`
- **Web:** `3dreplix.com`
- **Licencia:** Apache-2.0
