# Replix Check v0.2

**Catch volumetric flow spikes, brass-nozzle wear, and risky print settings *before* you hit Print — right inside OrcaSlicer 2.5+.**  
**100 % Offline · Zero Permission Popups (`Low risk`) · Strictly Read-Only · Zero AI Guesswork.**

![Replix Check v0.2 Dark Mode](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_dark_en.png)

![Replix Check v0.2 Light Mode](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_light_en.png)

![Replix Check v0.2 Max Flowrate Caliper](https://raw.githubusercontent.com/benjamedinam/replix-check/main/docs/assets/preview_max_flow_en.png)

## 💬 We Want Your Feedback — Drop a Comment!

We are actively building **Replix Check** together with the OrcaSlicer community and we genuinely want to hear from you!  
**Leave a comment below** telling us:
- What **printer & filament** you tested it on (did it catch a real issue?).
- What **physical pre-flight check or calibration helper** you want next in **v0.3**.
- Any UI tweaks, edge cases, or ideas — we read and reply to every comment!

## ✨ What's New in v0.2.0
- **Clean, distraction-free UI (Dark & Light):** Borderless engineering layout that fits `1366×780` and compact `1100×660` windows with zero scrolling or cut-off cards.
- **Two-tone Volumetric Flow Curve:** Blue below your profile limit, coral above — instantly showing the exact excess layer range (`layers 18–24`, `+33 %`) with one-click copy.
- **Slot-specific abrasive alerts:** Points directly to the culprit slot (e.g. `ASA-CF (T1)`) with a contextual fix button instead of generic noise.
- **Accessible Max Flowrate Caliper:** Vertical `Fail` cutoff line + hatched failure bars + clear **Quality (70 %)** vs **Speed (86 %)** recommendations.
- **Honest initial state + 1-click Community footer:** Clear profile-only guidance before slicing, plus instant access to feedback & links at the bottom right.

## What Replix Check Does
- **8 Deterministic Pre-flight Checks (`R1.1`–`R1.8`):** abrasive filament (`CF`/`GF`/Glow) vs. brass nozzle, active-slot filtering (AMS/MMU safe), layer height ratio, Layer 1 → body thermal jump (`>= 15 °C`), Pressure Advance (`> 0.12`), part fan vs. polymer, missing chamber/nozzle fields cleanly separated under **Not set**, and sliced volumetric flow peaks `>= 90 %` of your profile limit.
- **Max Flowrate Calibration (`R2`):** Slide the caliper to the failure height (`mm`) and copy practical **Quality (70 %)** or **Speed (86 %)** flow ceilings straight into OrcaSlicer.
- **Optional Layer 2 CSV Telemetry (`R3`–`R6`):** Attach a Klipper/Moonraker or Replix Core print log `.csv` in memory (`Options → Attach CSV`) to separate heater drops, hotend melt-zone limits, and motion/acceleration slowdowns.
- **1-Page Letter PDF (`PDF`), 6 Themes (`Replix`, `Win 11`, `Orca` × Dark/Light), `EN / ES`, and 100 % Offline Community Panel.**

## One-Time Automatic Setup (Zero Popups)
Enable **Process (Advanced) → Others → Slicing pipeline → Replix Check (Auto Pre-flight)** once, and every `Slice plate` updates automatically. You can also load any `.gcode` directly from **Open G-code**.

## Privacy & Security (`Low risk`)
`dependencies = []` (100 % Python standard library), zero network calls, zero file writes, zero `%TEMP%` scanning, zero external CDNs, open-source **Apache-2.0**.  
Source code & issues: `github.com/benjamedinam/replix-check`

---

## Español (México)

Diagnóstico físico de pre-vuelo y cuellos de botella de flujo volumétrico dentro de **OrcaSlicer 2.5+** (**sólo lectura, sin internet, sin popups y cero datos inventados**).

- **¡Queremos leer tu opinión!** Déjanos un **comentario aquí abajo** con tu impresora, filamento y qué te gustaría que agreguemos en **v0.3**.
- **8 revisiones físicas (`R1.1`–`R1.8`):** boquilla de latón con filamento abrasivo exacto por slot, filtrado por slot usado, altura de capa, salto térmico Capa 1 → cuerpo, `Pressure Advance`, ventilador vs. polímero, datos sin declarar y curva real de flujo capa por capa.
- **Calibración Max Flowrate (`R2`)** con marcador accesible de falla y techos de **Calidad (70 %)** / **Velocidad (86 %)**, **Capa 2 opcional con CSV (`R3`–`R6`)**, **PDF de 1 hoja**, **6 temas** y cambio **`ES / EN`**.
- **Automático (1 sola vez):** `Process (Avanzado) → Others → Slicing pipeline → Replix Check`.

Engineered in Cuautitlán Izcalli, Mexico by **3DREPLIX®** (`Replix Core`) · Apache-2.0 · `@3dreplix` · `3dreplix.com`
