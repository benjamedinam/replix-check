# Replix Check

Read-only 3D print pre-flight & volumetric flow bottleneck diagnostics inside **OrcaSlicer 2.5+**.  
**Zero permission popups · Zero network access (`Low risk`) · Zero fabricated data.**

## What Replix Check Does

- **8 Physical Pre-flight Checks (`R1.1`–`R1.8`):** abrasive filament (`CF`/`GF`/Glow) vs. brass nozzle, active-slot filament filtering (no false ASA chamber alerts when printing PLA on another slot), layer height ratio, Layer 1 → body thermal jump (`>= 15 °C`), Pressure Advance sanity (`> 0.12`), part fan vs. polymer, engineering chamber check, and sliced flow peaks `>= 90 %` of your profile limit.
- **Live Layer-by-Layer Volumetric Flow Curve:** plots real sliced `mm³/s` per layer against your `filament_max_volumetric_speed`.
- **Max Flowrate Calibration Assistant (`R2`):** interactive caliper slider turning your measured failure height (`mm`) into practical **Quality (70 %)** and **Speed (86 %)** caps ready to copy into OrcaSlicer.
- **Optional Layer 2 (`R3`–`R6`):** attach a real print telemetry `.csv` / `.csv.gz` in memory to separate heater drops (`>= 3 °C` for `>= 30 s`), hotend melt-zone limits, and motion/acceleration slowdowns.
- **1-Page Letter Pre-flight PDF (`🖨 PDF`), 6 Native Themes (`macOS`, `Win 11`, `Orca` × Dark/Light), EN/ES, local printer covers + 1–16 filament color aura, and 100 % offline Community panel.**

## One-Time Automatic Setup (Zero Popups)

Enable **Process (Advanced) → Others → Slicing pipeline → Replix Check (Auto Pre-flight)** once, and every `Slice plate` updates automatically. You can also load any `.gcode` directly from the tab via **📄 G-code**.

---

## Español (México)

Diagnóstico físico de pre-vuelo y cuellos de botella de flujo volumétrico dentro de **OrcaSlicer 2.5+** (**sólo lectura, sin internet, sin popups y cero datos inventados**).

- **8 revisiones físicas (`R1.1`–`R1.8`):** abrasivos en latón, filtrado por slot realmente usado, altura de capa, salto térmico Capa 1 → cuerpo, `Pressure Advance`, ventilador vs. polímero, cámara en materiales técnicos y picos de flujo contra tu límite.
- **Curva real de flujo por capa + Calibración Max Flow (`R2`):** techos de **Calidad (70 %)** y **Velocidad (86 %)** listos para copiar con el vernier.
- **Telemetría CSV opcional (`R3`–`R6`), Mini Ficha PDF de 1 hoja, 6 temas, `EN/ES` y panel Comunidad offline.**
- **Automático (1 sola vez):** `Process (Avanzado) → Others → Slicing pipeline → Replix Check`.

Engineered in Cuautitlán Izcalli, Mexico by **3DREPLIX®** (`Replix Core`) · Apache-2.0 · `@3dreplix` · `3dreplix.com`
