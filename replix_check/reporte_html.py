"""Generador HTML 100 % offline de Replix Check v0.1 — Layout Bento a pantalla completa con 6 temas.

Características clave:
- Un solo layout Bento limpio a pantalla completa (100 % ancho y alto en OrcaSlicer) con 6 temas:
  macOS 27 Glass, Windows 11 Fluent 2 (Mica) y OrcaSlicer 2.5 Nativo, en Oscuro y Claro.
- Cero popups de permisos (`Low risk`): acciones oficiales (`⚙ Perfil`, `📄 G-code`, `📈 CSV`),
  aviso sutil de un solo paso para activar `Slicing pipeline` automático, cero escaneo de `%TEMP%`.
- Gráfica viva en todos los modos:
  * Capa 1 (Slice plate): curva real de flujo volumétrico capa por capa contra el límite del perfil.
  * Calibración Max Flow: escalones de flujo interactivos con el slider de vernier.
  * Capa 2 (G-code vs. Impresión real con CSV): estabilidad térmica real por capa.
- Tira rápida de chequeo físico (PA, Ventilador, Retracción, Capa, Cama, Parámetros) + lista completa
  de avisos R1–R6 + tarjetas con datos reales de plan G-code cuando aún no hay CSV.
- Botón `🖨 PDF` (`@media print` Mini Ficha de Pre-vuelo de 1 hoja Carta estilo `pdf_estilo.py` de Replix Core).
- Panel `💬 Comunidad` 100 % offline (opt-in anónimo: JSON sin nombres de archivo ni secretos + selector
  de resultado + buzón "¿Qué parámetro quieres que midamos?" + `@3dreplix` / `benjamin@3dreplix.com`).
- Guía interactiva plegable ("Qué haces tú · Qué hace Replix — G-code vs. Impresión real").
- Traducción completa ES / EN, escape XSS estricto (`escHtml`) y cero URLs `http://`/`https://` externas.
"""

from __future__ import annotations

import json
from typing import Any

TEMAS_VALIDOS = (
    "macos27-dark",
    "macos27-light",
    "win11-dark",
    "win11-light",
    "orca-dark",
    "orca-light",
)


def _json_seguro_en_script(datos: dict[str, Any]) -> str:
    """Serializa JSON escapando `</` y separadores de línea para incrustar seguro en <script>."""
    crudo = json.dumps(datos, ensure_ascii=False)
    return (
        crudo.replace("</", "<\\/")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def generar_reporte_html(resultado: dict[str, Any], tema_inicial: str = "macos27-dark") -> str:
    """Genera un archivo HTML autocontenido (cero CDN) a pantalla completa con los 6 temas."""
    if tema_inicial not in TEMAS_VALIDOS:
        tema_inicial = "macos27-dark"
    estilo_ini, modo_ini = tema_inicial.split("-", 1)
    datos_json = _json_seguro_en_script(resultado)
    titulo_archivo = str((resultado.get("contexto") or {}).get("archivo_gcode") or "G-code")
    titulo_safe = titulo_archivo.replace("<", "").replace(">", "")

    return (
        _PLANTILLA_HTML.replace("__TITULO__", titulo_safe)
        .replace("__DATOS_JSON__", datos_json)
        .replace("__ESTILO_INI__", estilo_ini)
        .replace("__MODO_INI__", modo_ini)
    )


_PLANTILLA_HTML = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Replix Check — __TITULO__</title>
<style>
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body { width: 100%; height: 100%; min-height: 100vh; -webkit-font-smoothing: antialiased; }
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI Variable", "Segoe UI", Roboto, system-ui, sans-serif;
  transition: background 0.25s ease, color 0.25s ease;
  overflow-x: hidden;
}
.hidden { display: none !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.flex { display: flex; }
.flex-col { flex-direction: column; }
.items-center { align-items: center; }
.justify-between { justify-content: space-between; }
.flex-wrap { flex-wrap: wrap; }
.gap-1 { gap: 4px; }
.gap-2 { gap: 8px; }
.gap-3 { gap: 12px; }
.w-full { width: 100%; }

/* ================= CONTENEDOR A PANTALLA COMPLETA ================= */
.app-shell {
  width: 100%;
  min-height: 100vh;
  padding: 10px 14px 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--bg-app);
  color: var(--txt);
  font-family: var(--font);
  transition: background 0.3s ease, color 0.2s ease;
}

/* ================= 6 TEMAS (3 ESTILOS × OSCURO / CLARO) ================= */
.app-shell.skin-macos27 {
  --font: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "Segoe UI", system-ui, sans-serif;
  --bg-app: linear-gradient(140deg, #07101d 0%, #0d1528 50%, #0f1021 100%);
  --card: linear-gradient(155deg, rgba(255, 255, 255, 0.14) 0%, rgba(255, 255, 255, 0.05) 100%);
  --pill: rgba(255, 255, 255, 0.10);
  --pill-act: rgba(255, 255, 255, 0.24);
  --bdr: rgba(255, 255, 255, 0.19);
  --rim: rgba(255, 255, 255, 0.40);
  --txt: #ffffff;
  --mut: rgba(255, 255, 255, 0.70);
  --acc: #0a84ff;
  --acc2: #64d2ff;
  --acc-btn: linear-gradient(135deg, #007aff, #38bdf8);
  --acc-txt: #ffffff;
  --ok: #30d158;
  --ok-bg: rgba(48, 209, 88, 0.16);
  --warn: #ffd60a;
  --warn-bg: rgba(255, 214, 10, 0.15);
  --err: #ff453a;
  --err-bg: rgba(255, 69, 58, 0.17);
  --track: rgba(255, 255, 255, 0.14);
  --grid: rgba(255, 255, 255, 0.11);
  --r-card: 18px;
  --r-tile: 14px;
  --r-btn: 999px;
  --blur: blur(30px) saturate(180%);
  --shadow: inset 0 1px 0.5px var(--rim), 0 10px 26px -12px rgba(0, 0, 0, 0.30);
}
.app-shell.skin-macos27.light {
  --bg-app: linear-gradient(145deg, #e0f2fe 0%, #eef2ff 50%, #ecfdf5 100%);
  --card: linear-gradient(155deg, rgba(255, 255, 255, 0.82) 0%, rgba(255, 255, 255, 0.56) 100%);
  --pill: rgba(255, 255, 255, 0.62);
  --pill-act: rgba(255, 255, 255, 0.95);
  --bdr: rgba(255, 255, 255, 0.80);
  --rim: rgba(255, 255, 255, 0.96);
  --txt: #0f172a;
  --mut: rgba(15, 23, 42, 0.66);
  --acc: #007aff;
  --acc2: #0284c7;
  --acc-btn: linear-gradient(135deg, #007aff, #0ea5e9);
  --acc-txt: #ffffff;
  --ok: #15803d;
  --ok-bg: rgba(21, 128, 61, 0.13);
  --warn: #b45309;
  --warn-bg: rgba(180, 83, 9, 0.13);
  --err: #dc2626;
  --err-bg: rgba(220, 38, 38, 0.13);
  --track: rgba(15, 23, 42, 0.10);
  --grid: rgba(15, 23, 42, 0.09);
  --shadow: inset 0 1px 0.5px var(--rim), 0 8px 22px -10px rgba(15, 23, 42, 0.14);
}
.app-shell.skin-win11 {
  --font: "Segoe UI Variable Text", "Segoe UI Variable", "Segoe UI", system-ui, sans-serif;
  --bg-app: #202020;
  --card: rgba(255, 255, 255, 0.055);
  --pill: rgba(255, 255, 255, 0.06);
  --pill-act: rgba(96, 205, 255, 0.18);
  --bdr: rgba(255, 255, 255, 0.09);
  --rim: rgba(255, 255, 255, 0.07);
  --txt: #ffffff;
  --mut: rgba(255, 255, 255, 0.68);
  --acc: #60cdff;
  --acc2: #60cdff;
  --acc-btn: #60cdff;
  --acc-txt: #000000;
  --ok: #6ccb5f;
  --ok-bg: rgba(108, 203, 95, 0.14);
  --warn: #fce100;
  --warn-bg: rgba(252, 225, 0, 0.14);
  --err: #ff99a4;
  --err-bg: rgba(255, 153, 164, 0.16);
  --track: rgba(255, 255, 255, 0.11);
  --grid: rgba(255, 255, 255, 0.08);
  --r-card: 8px;
  --r-tile: 6px;
  --r-btn: 5px;
  --blur: blur(18px) saturate(130%);
  --shadow: 0 2px 10px rgba(0, 0, 0, 0.22);
}
.app-shell.skin-win11.light {
  --bg-app: #f3f3f3;
  --card: rgba(255, 255, 255, 0.88);
  --pill: rgba(0, 0, 0, 0.045);
  --pill-act: rgba(0, 103, 192, 0.12);
  --bdr: rgba(0, 0, 0, 0.09);
  --rim: rgba(255, 255, 255, 0.80);
  --txt: #1a1a1a;
  --mut: rgba(0, 0, 0, 0.64);
  --acc: #0067c0;
  --acc2: #0067c0;
  --acc-btn: #0067c0;
  --acc-txt: #ffffff;
  --ok: #0f7b0f;
  --ok-bg: rgba(15, 123, 15, 0.11);
  --warn: #9d5d00;
  --warn-bg: rgba(157, 93, 0, 0.12);
  --err: #c42b1c;
  --err-bg: rgba(196, 43, 28, 0.12);
  --track: rgba(0, 0, 0, 0.09);
  --grid: rgba(0, 0, 0, 0.08);
  --shadow: 0 2px 8px rgba(15, 23, 42, 0.07);
}
.app-shell.skin-orca {
  --font: "Inter", "Segoe UI", Roboto, system-ui, sans-serif;
  --bg-app: #1c1e21;
  --card: rgba(37, 39, 43, 0.92);
  --pill: #1a1c1e;
  --pill-act: rgba(0, 174, 66, 0.18);
  --bdr: #36393f;
  --rim: rgba(255, 255, 255, 0.04);
  --txt: #e4e6eb;
  --mut: #9ba1a8;
  --acc: #00ae42;
  --acc2: #4ade80;
  --acc-btn: #00ae42;
  --acc-txt: #ffffff;
  --ok: #4ade80;
  --ok-bg: rgba(0, 174, 66, 0.16);
  --warn: #ffb300;
  --warn-bg: rgba(255, 179, 0, 0.14);
  --err: #ff5252;
  --err-bg: rgba(255, 82, 82, 0.16);
  --track: #31343a;
  --grid: rgba(255, 255, 255, 0.055);
  --r-card: 6px;
  --r-tile: 5px;
  --r-btn: 4px;
  --blur: none;
  --shadow: 0 4px 16px rgba(0, 0, 0, 0.24);
}
.app-shell.skin-orca.light {
  --bg-app: #eef1f5;
  --card: rgba(255, 255, 255, 0.96);
  --pill: #eaedf2;
  --pill-act: rgba(0, 156, 59, 0.14);
  --bdr: #d5dae2;
  --rim: rgba(255, 255, 255, 0.80);
  --txt: #1e293b;
  --mut: #64748b;
  --acc: #009c3b;
  --acc2: #008030;
  --acc-btn: #009c3b;
  --acc-txt: #ffffff;
  --ok: #008030;
  --ok-bg: rgba(0, 156, 59, 0.12);
  --warn: #b45309;
  --warn-bg: rgba(180, 83, 9, 0.12);
  --err: #dc2626;
  --err-bg: rgba(220, 38, 38, 0.12);
  --track: #dbe0e8;
  --grid: rgba(15, 23, 42, 0.06);
  --shadow: 0 3px 12px rgba(15, 23, 42, 0.07);
}

/* ================= BARRA SUPERIOR ÚNICA ULTRA-COMPACTA ================= */
.top-toolbar {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
  padding: 8px 14px; border-radius: var(--r-card);
  background: var(--card); backdrop-filter: var(--blur); -webkit-backdrop-filter: var(--blur);
  border: 1px solid var(--bdr); box-shadow: var(--shadow);
}
.tb-cluster { display: flex; flex-wrap: wrap; align-items: center; gap: 7px; }
.tb-sep { width: 1px; height: 20px; background: var(--bdr); margin: 0 3px; }
.live-dot { width: 9px; height: 9px; border-radius: 50%; background: var(--ok); box-shadow: 0 0 0 3px var(--ok-bg); flex-shrink: 0; }
.seg-group {
  display: inline-flex; align-items: center; gap: 2px; padding: 3px;
  border-radius: var(--r-btn); background: var(--pill); border: 1px solid var(--bdr);
}
.mini-btn {
  padding: 5px 12px; border-radius: var(--r-btn); font-size: 13px; font-weight: 600; line-height: 1.35;
  cursor: pointer; border: 1px solid transparent; background: transparent; color: var(--mut);
  transition: all 0.14s ease; white-space: nowrap;
}
.mini-btn:hover { color: var(--txt); background: var(--pill-act); }
.mini-btn.active { background: var(--acc); color: var(--acc-txt); border-color: var(--acc); }
.mini-btn.outlined { border-color: var(--bdr); background: var(--pill); color: var(--txt); }
.mini-btn.outlined:hover { border-color: var(--acc); }
.mini-btn.orca-accent { background: var(--ok-bg); color: var(--ok); border-color: var(--ok); }
.mini-btn.orca-accent:hover { background: var(--ok); color: #000; }

/* ================= TIP SUTIL DE UN SOLO PASO (PIPELINE SIN POPUPS) ================= */
.pipe-tip {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 8px 14px; border-radius: var(--r-tile);
  background: var(--ok-bg); border: 1px solid var(--ok);
  font-size: 13.5px; line-height: 1.45;
}
.pipe-tip code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px; font-weight: 700; padding: 2px 6px; border-radius: 5px;
  background: var(--pill); color: var(--txt);
}

/* ================= PANELES DESPLEGABLES (GUÍA / COMUNIDAD) ================= */
.drawer-panel {
  border-radius: var(--r-card);
  background: var(--card);
  backdrop-filter: var(--blur);
  -webkit-backdrop-filter: var(--blur);
  border: 1px solid var(--acc);
  box-shadow: var(--shadow);
  padding: 14px 16px;
}
.guide-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-top: 10px;
}
@media (max-width: 860px) { .guide-grid { grid-template-columns: 1fr; } }
.guide-step {
  padding: 12px 14px;
  border-radius: var(--r-tile);
  background: var(--pill);
  border: 1px solid var(--bdr);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.guide-num {
  display: inline-flex; align-items: center; justify-content: center;
  width: 24px; height: 24px; border-radius: 50%;
  background: var(--acc); color: var(--acc-txt);
  font-size: 13px; font-weight: 800; flex-shrink: 0;
}
.guide-tag {
  font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
  padding: 2px 8px; border-radius: var(--r-btn); background: var(--ok-bg); color: var(--ok);
}

/* Panel Comunidad (100 % offline) */
.comm-grid {
  display: grid;
  grid-template-columns: 1.45fr 1fr;
  gap: 14px;
  margin-top: 12px;
}
@media (max-width: 860px) { .comm-grid { grid-template-columns: 1fr; } }
.comm-box {
  padding: 13px 15px;
  border-radius: var(--r-tile);
  background: var(--pill);
  border: 1px solid var(--bdr);
  display: flex;
  flex-direction: column;
  gap: 9px;
}
.comm-input {
  width: 100%;
  padding: 8px 11px;
  border-radius: var(--r-tile);
  border: 1px solid var(--bdr);
  background: var(--bg-app);
  color: var(--txt);
  font-family: inherit;
  font-size: 13.5px;
  outline: none;
}
.comm-input:focus { border-color: var(--acc); }
.comm-json {
  max-height: 130px;
  overflow: auto;
  padding: 9px 11px;
  border-radius: 6px;
  border: 1px solid var(--bdr);
  background: rgba(0, 0, 0, 0.22);
  font-size: 12px;
  line-height: 1.42;
  color: var(--txt);
  white-space: pre-wrap;
  word-break: break-word;
}
.light .comm-json { background: rgba(15, 23, 42, 0.06); }
.contact-row {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 9px 12px; border-radius: var(--r-tile);
  background: var(--card); border: 1px solid var(--bdr);
  font-size: 13.5px;
}

/* ================= BENTO PRINCIPAL A PANTALLA COMPLETA ================= */
.bento-main {
  flex: 1;
  display: grid;
  grid-template-columns: minmax(360px, 4.4fr) minmax(460px, 7.6fr);
  gap: 14px;
  min-height: 0;
}
@media (max-width: 860px) { .bento-main { grid-template-columns: 1fr; } }
.bento-card {
  background: var(--card); backdrop-filter: var(--blur); -webkit-backdrop-filter: var(--blur);
  border: 1px solid var(--bdr); box-shadow: var(--shadow); border-radius: var(--r-card); padding: 18px;
}
.bento-right { display: flex; flex-direction: column; gap: 12px; min-height: 0; }

/* Tira de chequeo físico rápido en columna izquierda */
.quick-chips {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.q-chip {
  padding: 8px 11px;
  border-radius: var(--r-tile);
  background: var(--pill);
  border: 1px solid var(--bdr);
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.q-chip.warn { border-color: var(--warn); background: var(--warn-bg); }
.q-chip.err { border-color: var(--err); background: var(--err-bg); }
.q-chip-k { font-size: 11.5px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--mut); }
.q-chip-v { font-size: 15px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.diag-banner {
  display: flex; flex-direction: column; gap: 8px;
  padding: 13px 16px; border-radius: var(--r-tile);
  border: 1px solid var(--bdr); background: var(--card);
  backdrop-filter: var(--blur); -webkit-backdrop-filter: var(--blur);
}
.diag-badge {
  width: 28px; height: 28px; border-radius: 50%;
  display: inline-flex; align-items: center; justify-content: center;
  font-weight: 900; font-size: 15px; flex-shrink: 0;
}
.extra-avisos {
  display: flex; flex-wrap: wrap; gap: 6px;
  padding-top: 8px; border-top: 1px solid var(--bdr);
}
.aviso-pill {
  font-size: 12.5px; font-weight: 600;
  padding: 3px 10px; border-radius: var(--r-btn);
  border: 1px solid var(--warn); background: var(--warn-bg); color: var(--txt);
}
.aviso-pill.rojo { border-color: var(--err); background: var(--err-bg); }

.tiles-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
@media (max-width: 560px) { .tiles-grid { grid-template-columns: 1fr; } }
.hw-tile {
  background: var(--card); backdrop-filter: var(--blur); -webkit-backdrop-filter: var(--blur);
  border: 1px solid var(--bdr); box-shadow: var(--shadow); border-radius: var(--r-tile);
  padding: 14px 16px; display: flex; align-items: center; gap: 14px;
}
.hw-ic {
  width: 44px; height: 44px; border-radius: 50%;
  background: var(--pill); border: 1px solid var(--bdr);
  display: flex; align-items: center; justify-content: center; font-size: 20px; flex-shrink: 0;
}

/* Escenario de impresora transparente + aura 1-16 colores */
.printer-stage {
  position: relative; width: 96px; height: 96px;
  border-radius: var(--r-tile); background: var(--pill); border: 1px solid var(--bdr);
  display: flex; align-items: center; justify-content: center;
  overflow: hidden; flex-shrink: 0; isolation: isolate;
}
.printer-stage-aura {
  position: absolute; inset: -16%; border-radius: inherit;
  filter: blur(18px) saturate(140%); opacity: 0.80; z-index: 0;
  transition: background 0.35s ease; pointer-events: none;
}
.printer-stage-ring {
  position: absolute; inset: 0; border-radius: inherit; padding: 1.5px;
  opacity: 0.88; z-index: 1; pointer-events: none;
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor; mask-composite: exclude;
}
.printer-stage-img {
  position: relative; z-index: 2; width: 88%; height: 88%; object-fit: contain;
  filter: drop-shadow(0 8px 14px rgba(0, 0, 0, 0.42)); transition: transform 0.22s ease;
}
.printer-stage:hover .printer-stage-img { transform: scale(1.05); }
.swatch-row { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.swatch-dot {
  width: 15px; height: 15px; border-radius: 50%;
  border: 1.5px solid rgba(255, 255, 255, 0.42);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.28); display: inline-block; flex-shrink: 0;
}
.light .swatch-dot { border-color: rgba(15, 23, 42, 0.24); box-shadow: 0 1px 2px rgba(15, 23, 42, 0.14); }
.swatch-tag { font-size: 12.5px; font-weight: 700; color: var(--mut); margin-left: 4px; }

.primary-cta {
  width: 100%; padding: 11px 16px; border-radius: var(--r-btn); border: none;
  font-weight: 700; font-size: 15px; color: var(--acc-txt); background: var(--acc-btn);
  cursor: pointer; box-shadow: 0 6px 18px -6px rgba(0, 0, 0, 0.35);
  transition: filter 0.15s ease, transform 0.12s ease;
}
.primary-cta:hover { filter: brightness(1.07); }
.primary-cta:active { transform: scale(0.99); }

input.bento-sl {
  -webkit-appearance: none; appearance: none;
  height: 6px; border-radius: 999px; background: var(--track); outline: none; flex: 1;
}
input.bento-sl::-webkit-slider-thumb {
  -webkit-appearance: none; appearance: none;
  width: 24px; height: 16px; border-radius: 999px;
  background: var(--acc); border: 2px solid #ffffff;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.32); cursor: pointer;
}

.chart-card { flex: 1; min-height: 210px; display: flex; flex-direction: column; justify-content: space-between; }
.chart-wrap { flex: 1; position: relative; min-height: 165px; }

.limits-box {
  padding: 9px 14px; border-radius: var(--r-tile);
  border: 1px solid var(--bdr); background: var(--card); font-size: 13px; color: var(--mut);
}
.brand-mark {
  display: inline-flex; align-items: center; justify-content: center;
  width: 28px; height: 28px; flex-shrink: 0;
}
.brand-sub-pill {
  font-size: 11.5px; font-weight: 700; letter-spacing: 0.01em;
  padding: 2px 8px; border-radius: var(--r-btn);
  background: var(--pill); border: 1px solid var(--bdr); color: var(--mut);
  white-space: nowrap;
}
.footer-bar {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px;
}
.footer-origin {
  font-size: 12px; font-weight: 600; color: var(--mut); white-space: nowrap;
}
details summary { cursor: pointer; font-weight: 600; list-style: none; display: flex; justify-content: space-between; align-items: center; }
details summary::-webkit-details-marker { display: none; }

/* ================= MINI FICHA PDF (1 HOJA CARTA · ESTILO pdf_estilo.py) ================= */
#print-sheet { display: none; }
@media print {
  @page { size: letter portrait; margin: 11mm 12mm; }
  html, body { background: #ffffff !important; color: #14171C !important; height: auto !important; min-height: 0 !important; }
  #app-shell { display: none !important; }
  #print-sheet {
    display: block !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #14171C;
    background: #ffffff;
    font-size: 9.5pt;
    line-height: 1.35;
  }
  .ps-header {
    display: flex; justify-content: space-between; align-items: center;
    padding-bottom: 8px; border-bottom: 2.5px solid #1E5BC6; margin-bottom: 10px;
  }
  .ps-brand { display: flex; align-items: center; gap: 10px; }
  .ps-title { font-size: 13.5pt; font-weight: 800; color: #14171C; letter-spacing: -0.02em; }
  .ps-sub { font-size: 8.2pt; color: #526071; }
  .ps-meta { text-align: right; font-size: 8pt; color: #526071; font-family: ui-monospace, Consolas, monospace; }
  .ps-banner {
    padding: 8px 11px; border-radius: 6px; margin-bottom: 10px;
    border-left: 4px solid #1E5BC6; background: #F4F6F9;
  }
  .ps-banner.ok { border-left-color: #15803D; background: #ECFDF5; }
  .ps-banner.warn { border-left-color: #E8710A; background: #FFF7ED; }
  .ps-banner.err { border-left-color: #DC2626; background: #FEF2F2; }
  .ps-kpis {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 10px;
  }
  .ps-kpi {
    background: #F4F6F9; border: 1px solid #DCE2EA; border-radius: 6px; padding: 7px 9px;
  }
  .ps-kpi-k { font-size: 7.4pt; font-weight: 700; text-transform: uppercase; color: #526071; letter-spacing: 0.04em; }
  .ps-kpi-v { font-size: 12.5pt; font-weight: 800; color: #14171C; margin-top: 2px; font-family: ui-monospace, Consolas, monospace; }
  .ps-kpi-s { font-size: 7.4pt; color: #526071; margin-top: 1px; }
  .ps-sec-title {
    font-size: 8.5pt; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em;
    color: #1E5BC6; margin: 10px 0 5px;
  }
  .ps-chart-box {
    border: 1px solid #DCE2EA; border-radius: 6px; padding: 6px 8px; background: #ffffff;
  }
  .ps-table {
    width: 100%; border-collapse: collapse; font-size: 8.4pt; margin-top: 3px;
  }
  .ps-table th {
    text-align: left; padding: 5px 7px; background: #14171C; color: #ffffff; font-weight: 700; font-size: 7.6pt;
    text-transform: uppercase; letter-spacing: 0.03em;
  }
  .ps-table td { padding: 5px 7px; border-bottom: 1px solid #E2E8F0; vertical-align: top; }
  .ps-table tr:nth-child(even) td { background: #F8FAFC; }
  .ps-tag {
    display: inline-block; padding: 1px 5px; border-radius: 3px; font-size: 7.2pt; font-weight: 700;
    font-family: ui-monospace, Consolas, monospace; background: #E2E8F0; color: #14171C;
  }
  .ps-tag.ok { background: #DCFCE7; color: #166534; }
  .ps-tag.warn { background: #FFEDD5; color: #C2410C; }
  .ps-tag.err { background: #FEE2E2; color: #991B1B; }
  .ps-footer {
    margin-top: 10px; padding-top: 8px; border-top: 1.5px solid #DCE2EA;
    display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 7.6pt; color: #526071;
  }
  .ps-foot-box { background: #F4F6F9; border-radius: 5px; padding: 6px 8px; border: 1px solid #E2E8F0; }
}
</style>
</head>
<body>
<div id="app-shell" class="app-shell skin-macos27">

  <!-- BARRA SUPERIOR ÚNICA Y COMPACTA -->
  <header class="top-toolbar">
    <div class="tb-cluster">
      <span class="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 100 100" width="28" height="28" fill="none">
          <path d="M4,12 Q4,4 12,4 H42 V16 H17 V27 H4 Z" fill="currentColor"/>
          <rect x="19" y="18" width="10" height="9" fill="var(--acc2)"/>
          <rect x="31" y="18" width="11" height="9" fill="var(--acc2)"/>
          <path d="M45,4 H68 Q75,4 75,11 V17 H60 V27 H45 Z" fill="currentColor"/>
          <path d="M4,30 H32 V55 H17 V67 H4 Z" fill="currentColor"/>
          <path d="M35,45 H60 V57 H75 V62 Q75,67 70,67 H60 L67,79 H53 L45,67 H19 V57 H45 V55 H35 Z" fill="currentColor"/>
          <rect x="63" y="20" width="12" height="16" fill="var(--acc2)"/>
          <rect x="63" y="38" width="12" height="16" fill="var(--acc2)"/>
          <path d="M77,20 H84 Q90,20 90,26 V48 Q90,54 84,54 H77 Z" fill="var(--acc2)"/>
          <rect x="4" y="70" width="13" height="26" fill="currentColor"/>
          <path d="M19,70 H32 V90 Q32,96 26,96 H19 Z" fill="currentColor"/>
          <circle cx="79" cy="79" r="18" fill="var(--ok)"/>
          <path d="M71.5,79.5 L76.8,84.8 L87.2,73.5" stroke="#ffffff" stroke-width="5.2" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
      </span>
      <strong style="font-size:16px;letter-spacing:-0.015em;">Replix Check</strong>
      <span class="brand-sub-pill">Replix Core · 3DREPLIX®</span>
      <span class="live-dot"></span>
      <span id="live-status" class="mono" style="font-size:13.5px;color:var(--mut);"></span>

      <!-- Acciones vivas sin popups (sólo visibles dentro del plugin de OrcaSlicer) -->
      <span id="orca-actions" class="tb-cluster hidden" style="margin-left:4px;">
        <span class="tb-sep"></span>
        <button id="btn-prof-orca" class="mini-btn orca-accent" onclick="orcaLeerPerfil()">⚙ Perfil</button>
        <button id="btn-gcode-orca" class="mini-btn outlined" onclick="document.getElementById('in-orca-gcode').click()">📄 G-code</button>
        <button id="btn-csv-orca" class="mini-btn outlined" onclick="document.getElementById('in-orca-csv').click()">📈 CSV</button>
        <input id="in-orca-gcode" type="file" accept=".gcode,.gco,.gz" class="hidden" onchange="orcaSubirArchivo(this, 'cargar_gcode')" />
        <input id="in-orca-csv" type="file" accept=".csv,.gz" class="hidden" onchange="orcaSubirArchivo(this, 'cargar_csv')" />
      </span>
    </div>

    <div class="tb-cluster">
      <button id="b-pdf" class="mini-btn outlined" onclick="exportarPdf()">🖨 PDF</button>
      <button id="b-comm" class="mini-btn outlined" onclick="toggleComm()">💬 Comunidad</button>
      <button id="b-guide" class="mini-btn outlined" onclick="toggleGuide()">? Guía</button>
      <span class="tb-sep"></span>
      <div id="grp-style" class="seg-group">
        <button id="b-macos27" class="mini-btn" onclick="setEstilo('macos27')">macOS</button>
        <button id="b-win11" class="mini-btn" onclick="setEstilo('win11')">Win 11</button>
        <button id="b-orca" class="mini-btn" onclick="setEstilo('orca')">Orca</button>
      </div>
      <div id="grp-mode" class="seg-group">
        <button id="b-dark" class="mini-btn" onclick="setModo('dark')">☾</button>
        <button id="b-light" class="mini-btn" onclick="setModo('light')">☀</button>
      </div>
      <button id="b-lang" class="mini-btn outlined" onclick="toggleLang()">EN</button>
    </div>
  </header>

  <!-- TIP SUTIL (1 SOLA VEZ): ACTIVAR SLICING PIPELINE PARA AUTOMÁTICO SIN POPUPS -->
  <div id="pipe-tip" class="pipe-tip hidden">
    <span id="pipe-tip-txt"></span>
    <button class="mini-btn outlined" onclick="cerrarPipeTip()">✕</button>
  </div>

  <!-- GUÍA INTERACTIVA "QUÉ HACES TÚ / QUÉ HACE REPLIX" (G-CODE VS IMPRESIÓN REAL) -->
  <section id="guide-panel" class="drawer-panel hidden">
    <div class="flex items-center justify-between gap-2">
      <div>
        <strong id="g-title" style="font-size:16px;"></strong>
        <span id="g-sub" style="font-size:13.5px;color:var(--mut);margin-left:10px;"></span>
      </div>
      <button class="mini-btn outlined" onclick="toggleGuide()">✕</button>
    </div>
    <div id="g-steps" class="guide-grid"></div>
  </section>

  <!-- PANEL COMUNIDAD Y APORTES ANÓNIMOS (100 % OFFLINE · LOW RISK) -->
  <section id="community-panel" class="drawer-panel hidden">
    <div class="flex items-center justify-between gap-2">
      <div>
        <strong id="c-title" style="font-size:16px;"></strong>
        <span id="c-sub" style="font-size:13.5px;color:var(--mut);margin-left:10px;"></span>
      </div>
      <button class="mini-btn outlined" onclick="toggleComm()">✕</button>
    </div>
    <div class="comm-grid">
      <!-- Columna izquierda: Aporte anónimo opt-in -->
      <div class="comm-box">
        <div style="font-size:14.5px;font-weight:700;" id="c-left-h"></div>
        <div style="font-size:13px;color:var(--mut);line-height:1.45;" id="c-left-desc"></div>
        <div>
          <div style="font-size:12.5px;font-weight:700;color:var(--mut);margin-bottom:5px;" id="c-out-lbl"></div>
          <div id="c-outcomes" class="flex flex-wrap gap-1"></div>
        </div>
        <div>
          <label for="c-wish" style="display:block;font-size:12.5px;font-weight:700;color:var(--mut);margin-bottom:5px;" id="c-wish-lbl"></label>
          <input id="c-wish" class="comm-input" type="text" maxlength="200" oninput="onWishInput(this.value)" />
        </div>
        <pre id="c-json-preview" class="comm-json mono"></pre>
        <div class="flex flex-wrap items-center gap-2">
          <button id="c-btn-copy" class="mini-btn orca-accent" onclick="copiarAporteJson()"></button>
          <button id="c-btn-dl" class="mini-btn outlined" onclick="descargarAporteJson()"></button>
          <span id="c-feedback" class="mono" style="font-size:12.5px;color:var(--ok);"></span>
        </div>
      </div>

      <!-- Columna derecha: Contacto directo y filosofía -->
      <div class="comm-box justify-between">
        <div class="flex flex-col gap-2">
          <div style="font-size:14.5px;font-weight:700;" id="c-right-h"></div>
          <div style="font-size:13px;color:var(--mut);line-height:1.45;" id="c-right-desc"></div>
          <div class="contact-row">
            <div>
              <div style="font-size:11.5px;color:var(--mut);font-weight:700;" id="c-ig-lbl"></div>
              <div class="mono" style="font-size:14.5px;font-weight:700;">@3dreplix</div>
            </div>
            <button class="mini-btn outlined" onclick="copiarContacto('@3dreplix', this)" id="c-copy-ig"></button>
          </div>
          <div class="contact-row">
            <div>
              <div style="font-size:11.5px;color:var(--mut);font-weight:700;" id="c-mail-lbl"></div>
              <div class="mono" style="font-size:14.5px;font-weight:700;">benjamin@3dreplix.com</div>
            </div>
            <button class="mini-btn outlined" onclick="copiarContacto('benjamin@3dreplix.com', this)" id="c-copy-mail"></button>
          </div>
          <div class="contact-row">
            <div>
              <div style="font-size:11.5px;color:var(--mut);font-weight:700;" id="c-web-lbl"></div>
              <div class="mono" style="font-size:14.5px;font-weight:700;">3dreplix.com</div>
            </div>
            <button class="mini-btn outlined" onclick="copiarContacto('3dreplix.com', this)" id="c-copy-web"></button>
          </div>
        </div>
        <div style="font-size:12.5px;color:var(--mut);padding-top:8px;border-top:1px solid var(--bdr);line-height:1.45;" id="c-privacy"></div>
      </div>
    </div>
  </section>

  <!-- CONTENIDO PRINCIPAL BENTO (100 % PANTALLA) -->
  <main class="bento-main">

    <!-- COLUMNA IZQUIERDA: IMPRESORA + COLORES + ANILLO DE FLUJO + CHEQUEO RÁPIDO + VERNIER -->
    <section class="bento-card flex flex-col justify-between gap-3">
      <div class="flex items-center gap-3">
        <div class="printer-stage js-printer-stage">
          <div class="printer-stage-aura js-printer-aura"></div>
          <div class="printer-stage-ring js-printer-ring"></div>
          <div class="js-printer-media" style="position:relative;z-index:2;width:88%;height:88%;display:flex;align-items:center;justify-content:center;"></div>
        </div>
        <div style="min-width:0;flex:1;">
          <div class="js-impresora" style="font-size:21px;font-weight:800;letter-spacing:-0.02em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;"></div>
          <div class="js-subhw" style="font-size:14px;color:var(--mut);margin-top:3px;"></div>
          <div class="swatch-row js-swatches" style="margin-top:8px;"></div>
        </div>
      </div>

      <!-- Selector Calidad / Velocidad + insignia límite perfil -->
      <div class="flex items-center justify-between gap-2" style="padding-top:8px;border-top:1px solid var(--bdr);">
        <span class="js-prof-badge mono" style="font-size:13.5px;font-weight:700;padding:5px 12px;border-radius:var(--r-btn);background:var(--pill);border:1px solid var(--bdr);"></span>
        <div class="seg-group">
          <button id="btn-gq" class="mini-btn" onclick="setGoal('quality')">Calidad</button>
          <button id="btn-gs" class="mini-btn active" onclick="setGoal('speed')">Velocidad</button>
        </div>
      </div>

      <!-- Anillo central de flujo -->
      <div class="flex flex-col items-center justify-between" style="flex:1;justify-content:center;padding:4px 0;">
        <div style="position:relative;width:228px;height:228px;display:flex;align-items:center;justify-content:center;">
          <svg viewBox="0 0 210 210" width="228" height="228">
            <defs>
              <linearGradient id="ringGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#30d158"/>
                <stop offset="55%" stop-color="#0a84ff"/>
                <stop offset="100%" stop-color="#64d2ff"/>
              </linearGradient>
            </defs>
            <circle cx="105" cy="105" r="84" fill="none" stroke="var(--track)" stroke-width="15"/>
            <circle id="ring-outer" cx="105" cy="105" r="84" fill="none" stroke="url(#ringGrad)" stroke-width="15" stroke-linecap="round" stroke-dasharray="527.8" stroke-dashoffset="527.8" transform="rotate(-90 105 105)"/>
            <circle cx="105" cy="105" r="63" fill="none" stroke="var(--track)" stroke-width="11"/>
            <circle id="ring-inner" cx="105" cy="105" r="63" fill="none" stroke="var(--ok)" stroke-width="11" stroke-linecap="round" stroke-dasharray="395.8" stroke-dashoffset="395.8" transform="rotate(-90 105 105)"/>
          </svg>
          <div style="position:absolute;display:flex;flex-direction:column;align-items:center;text-align:center;">
            <span id="ring-kicker" style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.06em;color:var(--mut);">Tope sano</span>
            <span class="mono js-ring-val" style="font-size:46px;font-weight:800;letter-spacing:-0.04em;line-height:1.05;">—</span>
            <span style="font-size:14px;font-weight:600;color:var(--mut);">mm³/s</span>
          </div>
        </div>
        <div class="flex items-center justify-between w-full mono" style="font-size:13.5px;color:var(--mut);max-width:340px;margin-top:6px;">
          <span><span id="lbl-q">Calidad</span> <b class="js-q" style="color:var(--ok);">—</b></span>
          <span><span id="lbl-s">Velocidad</span> <b class="js-s" style="color:var(--acc2);">—</b></span>
          <span><span id="lbl-f">Falla</span> <b class="js-fail" style="color:var(--err);">—</b></span>
        </div>
      </div>

      <!-- Tira rápida de chequeo físico (datos reales del G-code / perfil) -->
      <div id="quick-chips" class="quick-chips"></div>

      <!-- Control vernier + CTA copiar -->
      <div class="flex flex-col gap-2">
        <div class="js-vernier-row flex items-center gap-2" style="font-size:13.5px;padding:8px 12px;border-radius:var(--r-tile);background:var(--pill);border:1px solid var(--bdr);">
          <span id="lbl-vernier" style="color:var(--mut);font-weight:600;">Vernier</span>
          <input type="range" class="bento-sl js-sl" min="0.5" max="16.5" step="0.1" oninput="onSlider(this.value)" />
          <span class="mono js-h" style="font-weight:700;min-width:62px;text-align:right;">—</span>
        </div>
        <button id="btn-copy" class="primary-cta" onclick="copyOrca()">
          <span id="copy-label"></span>
        </button>
      </div>
    </section>

    <!-- COLUMNA DERECHA: DIAGNÓSTICO + 4 TARJETAS HARDWARE + GRÁFICA -->
    <section class="bento-right">
      <div id="diag-banner" class="diag-banner">
        <div class="flex items-center justify-between gap-3">
          <div class="flex items-center gap-3" style="min-width:0;">
            <span id="diag-dot" class="diag-badge">i</span>
            <div style="min-width:0;">
              <div class="js-bn-titulo" style="font-size:17px;font-weight:800;"></div>
              <div class="js-bn-resumen" style="font-size:14px;color:var(--mut);margin-top:2px;"></div>
            </div>
          </div>
          <span class="mono js-capa-tag" style="font-size:13px;color:var(--mut);white-space:nowrap;"></span>
        </div>
        <div id="extra-avisos" class="extra-avisos hidden"></div>
      </div>

      <div id="hw-tiles" class="tiles-grid"></div>

      <div class="bento-card chart-card">
        <div class="flex flex-wrap justify-between items-center gap-2" style="font-size:15.5px;margin-bottom:10px;">
          <div class="flex items-center gap-2">
            <span id="chart-title" style="font-weight:700;"></span>
            <span id="chart-mode-pills" class="seg-group hidden">
              <button id="cm-thermal" class="mini-btn active" onclick="setChartMode('thermal')"></button>
              <button id="cm-flow" class="mini-btn" onclick="setChartMode('flow')"></button>
            </span>
          </div>
          <span class="mono js-chart-sub" style="font-size:13.5px;color:var(--mut);"></span>
        </div>
        <div class="chart-wrap">
          <canvas id="cv-main" style="width:100%;height:100%;display:block;"></canvas>
        </div>
      </div>
    </section>
  </main>

  <!-- PIE PLEGABLE DE EVIDENCIA, LÍMITES Y ORIGEN MEXICANO -->
  <footer class="limits-box">
    <details>
      <summary class="footer-bar">
        <span><span id="lbl-limits-sum"></span> <span style="opacity:0.7;margin-left:4px;">+</span></span>
        <span id="lbl-brand-origin" class="footer-origin"></span>
      </summary>
      <div id="limits-content" style="margin-top:8px;padding-top:8px;border-top:1px solid var(--bdr);line-height:1.55;"></div>
    </details>
  </footer>

</div>

<!-- HOJA DE IMPRESIÓN / MINI FICHA PDF (1 HOJA CARTA · ESTILO pdf_estilo.py) -->
<section id="print-sheet" aria-hidden="true"></section>

<script>
let DATOS = __DATOS_JSON__;

const NOMBRES_BOQUILLA_ES = {
  "acero_endurecido": "Acero endurecido",
  "laton": "Latón",
  "acero_inoxidable": "Acero inoxidable",
  "carburo_tungsteno": "Carburo de tungsteno",
  "alto_flujo": "Alto flujo",
  "hardened_steel": "Acero endurecido",
  "brass": "Latón",
  "no declarada": "No declarada"
};
const NOMBRES_BOQUILLA_EN = {
  "acero_endurecido": "Hardened steel",
  "laton": "Brass",
  "acero_inoxidable": "Stainless steel",
  "carburo_tungsteno": "Tungsten carbide",
  "alto_flujo": "High flow",
  "hardened_steel": "Hardened steel",
  "brass": "Brass",
  "no declarada": "Not set"
};
const SVG_IMPRESORA_RESPALDO = `<svg viewBox="0 0 120 120" width="82%" height="82%" fill="none">
  <rect x="20" y="16" width="80" height="86" rx="10" stroke="currentColor" stroke-width="4" opacity="0.82"/>
  <rect x="30" y="26" width="60" height="54" rx="5" fill="currentColor" opacity="0.09" stroke="currentColor" stroke-width="2"/>
  <line x1="30" y1="42" x2="90" y2="42" stroke="currentColor" stroke-width="3" opacity="0.65"/>
  <rect x="52" y="36" width="16" height="14" rx="3" fill="currentColor" opacity="0.85"/>
  <path d="M58 50h4l-2 7z" fill="currentColor"/>
  <line x1="36" y1="70" x2="84" y2="70" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" opacity="0.75"/>
  <rect x="38" y="88" width="44" height="6" rx="3" fill="currentColor" opacity="0.5"/>
</svg>`;
const SVG_LOGO_R_PDF = `<svg viewBox="0 0 100 100" width="34" height="34" fill="none">
  <path d="M4,12 Q4,4 12,4 H42 V16 H17 V27 H4 Z" fill="#14171C"/>
  <rect x="19" y="18" width="10" height="9" fill="#1E5BC6"/>
  <rect x="31" y="18" width="11" height="9" fill="#1E5BC6"/>
  <path d="M45,4 H68 Q75,4 75,11 V17 H60 V27 H45 Z" fill="#14171C"/>
  <path d="M4,30 H32 V55 H17 V67 H4 Z" fill="#14171C"/>
  <path d="M35,45 H60 V57 H75 V62 Q75,67 70,67 H60 L67,79 H53 L45,67 H19 V57 H45 V55 H35 Z" fill="#14171C"/>
  <rect x="63" y="20" width="12" height="16" fill="#1E5BC6"/>
  <rect x="63" y="38" width="12" height="16" fill="#1E5BC6"/>
  <path d="M77,20 H84 Q90,20 90,26 V48 Q90,54 84,54 H77 Z" fill="#1E5BC6"/>
  <rect x="4" y="70" width="13" height="26" fill="#14171C"/>
  <path d="M19,70 H32 V90 Q32,96 26,96 H19 Z" fill="#14171C"/>
  <circle cx="79" cy="79" r="18" fill="#15803D"/>
  <path d="M71.5,79.5 L76.8,84.8 L87.2,73.5" stroke="#ffffff" stroke-width="5.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

const I18N = {
  es: {
    profBtn: "⚙ Perfil",
    profTip: "Leer los ajustes actuales de OrcaSlicer (0 permisos)",
    gcodeBtn: "📄 G-code",
    gcodeTip: "Analizar un .gcode local en memoria (0 permisos)",
    csvBtn: "📈 CSV",
    csvTip: "Adjuntar telemetría real .csv/.csv.gz (G-code vs. impresión real)",
    pdfBtn: "🖨 PDF",
    pdfTip: "Imprimir o guardar Mini Ficha de Pre-vuelo (1 hoja Carta)",
    commBtn: "💬 Comunidad",
    commTip: "Aportar dato anónimo (opt-in) o proponer qué medir",
    guideBtn: "? Guía",
    guideTip: "Cómo usar Replix Check (qué haces tú y qué hace Replix)",
    styleTip: "Estilo visual",
    modeTip: "Modo oscuro o claro",
    quality: "Calidad",
    speed: "Velocidad",
    fail: "Falla",
    vernier: "Vernier",
    copyPre: "Copiar",
    copyPost: "mm³/s a OrcaSlicer",
    copyNone: "Copiar ajustes a OrcaSlicer",
    copied: "¡Copiado al portapapeles!",
    copyErr: "No se pudo copiar (bloqueado)",
    ringSafe: "Tope sano",
    ringSlice: "Flujo slice (P98)",
    ringProfile: "Límite perfil",
    ringPreflight: "Pre-vuelo",
    profOver: "Sobrado",
    profEdge: "Al límite",
    profExceed: "Excedido",
    profPrefix: "Límite perfil",
    noFlow: "Sin límite de flujo",
    capa2: "G-code vs. Impresión real",
    capa1: "Pre-vuelo · Sólo G-code",
    compHeater: "Calentador",
    compNozzle: "Boquilla",
    compRhythm: "Ritmo / Ejes",
    compEnv: "Perfil / Entorno",
    planGcodeTag: "Plan G-code",
    planHeaterDet: "Objetivo en G-code · adjunta CSV para medir estabilidad real",
    planRhythmDet: "Plan del G-code · adjunta CSV para comparar tiempo real",
    chartThermal: "G-code vs. Impresión real (temperatura por capa)",
    chartFlowPlan: "Flujo volumétrico del slice por capa (G-code)",
    chartFlowTest: "Escalones de flujo máximo (OrcaSlicer)",
    chartLive: "Curva de flujo y telemetría",
    chartTabThermal: "Térmica (CSV)",
    chartTabFlow: "Flujo slice",
    chartSubNoCsv: "Activa Slicing pipeline o abre 📄 G-code para ver flujo por capa",
    chartEmpty: "Lamina con Slicing pipeline activo o abre un archivo 📄 G-code arriba (0 permisos)",
    chartObj: "Objetivo",
    chartLimit: "Límite perfil",
    chartPeak: "Pico",
    chartLayers: "capas",
    chartSteps: "escalones",
    chartLayerPrefix: "Capa ",
    limitsSum: "Evidencia, reglas aplicadas y límites (sólo lectura · cero datos inventados)",
    brandOrigin: "3DREPLIX® · Marca registrada en México · Replix Core · Cuautitlán Izcalli, Edo. de Méx., México",
    rulesLbl: "Reglas",
    sessionLbl: "Sesión",
    noCsv: "Sin CSV",
    colorOne: "color",
    colorMany: "colores",
    noColor: "Sin color",
    readingProf: "Leyendo perfil vivo de OrcaSlicer...",
    ready: "Listo",
    chipPa: "PA",
    chipFan: "Ventilador",
    chipRet: "Retracción",
    chipLayer: "Capa",
    chipBed: "Cama",
    chipParams: "Parámetros",
    chipOff: "Apagado",
    pipeTipHtml: "Automático sin popups (1 sola vez): activa <code>Process (Avanzado) → Others → Slicing pipeline → Replix Check</code> y cada <b>Slice plate</b> aparecerá solo aquí.",
    guideTitle: "Cómo se usa Replix Check — G-code vs. Impresión real",
    guideSub: "Sólo lectura · 0 permisos extra · nunca toca tu G-code ni tu impresora",
    guideSteps: [
      {
        n: "1", tag: "1 sola vez · 0 popups", title: "Pre-vuelo automático al laminar",
        you: "Tú haces: activa Process (Avanzado) → Others → Slicing pipeline → Replix Check (o usa 📄 G-code).",
        app: "Replix hace: revisa boquilla, material real usado, PA, ventilador, salto térmico y grafica el flujo por capa contra tu límite."
      },
      {
        n: "2", tag: "Calibración", title: "Prueba de Flujo Máximo",
        you: "Tú haces: laminas Calibration → Max Flowrate y mueves el Vernier a la altura donde falló.",
        app: "Replix hace: calcula tu tope físico real y entrega techos de Calidad (70 %) y Velocidad (86 %) listos para copiar."
      },
      {
        n: "3", tag: "Opcional · CSV / PDF", title: "G-code vs. Impresión real",
        you: "Tú haces: adjuntas tu CSV real con 📈 CSV o guardas tu Mini Ficha con 🖨 PDF.",
        app: "Replix hace: compara lo pedido en G-code contra temperatura y tiempo reales para aislar calentador, boquilla o ejes."
      }
    ],
    commTitle: "Comunidad 3DREPLIX® — Aporta datos reales y pide nuevas métricas",
    commSub: "100 % offline · sin red · Cuautitlán Izcalli, México",
    commLeftH: "1. Paquete anónimo de esta lectura (opt-in)",
    commLeftDesc: "Cero nombres de archivo, cero STL, cero IPs ni claves. Sólo física medida (`impresora × boquilla × material × parámetros × resultado`) para construir reglas más precisas entre la comunidad.",
    commOutLbl: "¿Cómo salió esta impresión?",
    commOutcomes: [
      ["ok", "Salió bien ✓"],
      ["underextrusion", "Subextrusión"],
      ["warping", "Warping / despegue"],
      ["thermal_drop", "Caída térmica"],
      ["other", "Otro / sólo pre-vuelo"]
    ],
    commWishLbl: "¿Qué parámetro o falla te gustaría que Replix Check mida?",
    commWishPh: "Ej.: tiempo mínimo por capa, VFA, retracción en PETG, puentes...",
    commCopyBtn: "📋 Copiar JSON anónimo",
    commDlBtn: "💾 Descargar .json",
    commRightH: "2. Habla directo con el creador",
    commRightDesc: "Replix Check no usa IA que adivina: se construye con pruebas físicas y comentarios reales de talleres y makers. Mándanos tu JSON o cuéntanos qué te duele al imprimir:",
    commIgLbl: "Instagram (DM rápido / fotos)",
    commMailLbl: "Correo (enviar JSON o feedback)",
    commWebLbl: "Replix Core & Pasaporte Digital",
    commCopyShort: "Copiar",
    commPrivacy: "Privacidad garantizada: este plugin no tiene acceso a internet (`Low risk`). Nada sale de tu PC a menos que tú lo copies o envíes manualmente.",
    pdfDocTitle: "REPLIX CHECK · MINI FICHA DE PRE-VUELO",
    pdfDocSub: "Análisis determinista de G-code (sólo lectura · cero datos inventados)",
    pdfKpiFlow: "FLUJO / TOPE",
    pdfKpiProfile: "LÍMITE PERFIL",
    pdfKpiTemp: "PLAN TÉRMICO",
    pdfKpiPhys: "AJUSTES FÍSICOS",
    pdfSecChart: "Curva de flujo / proceso",
    pdfSecTable: "Verificaciones físicas y origen del dato",
    pdfColCheck: "Verificación",
    pdfColStatus: "Estado",
    pdfColVal: "Valor / Hallazgo",
    pdfColOrigin: "Origen",
    pdfFootCheckT: "Replix Check (este reporte)",
    pdfFootCheckB: "Diagnóstico local de pre-vuelo y calibración. Sin firma criptográfica; no certifica ni garantiza resistencia mecánica.",
    pdfFootCoreT: "Replix Core · 3DREPLIX® (México)",
    pdfFootCoreB: "Telemetría en vivo capa por capa + trazabilidad de rollo + Pasaporte Digital firmado ECDSA P-256 y RFC 3161 · Cuautitlán Izcalli, México · 3dreplix.com · @3dreplix"
  },
  en: {
    profBtn: "⚙ Profile",
    profTip: "Read live OrcaSlicer sidebar settings (0 permission popups)",
    gcodeBtn: "📄 G-code",
    gcodeTip: "Inspect a local .gcode file in memory (0 permission popups)",
    csvBtn: "📈 CSV",
    csvTip: "Attach real print telemetry .csv/.csv.gz (G-code vs. live print)",
    pdfBtn: "🖨 PDF",
    pdfTip: "Print or save 1-page Letter Pre-flight Sheet",
    commBtn: "💬 Community",
    commTip: "Contribute anonymous metrics (opt-in) or suggest checks",
    guideBtn: "? Guide",
    guideTip: "How Replix Check works (what you do vs. what Replix does)",
    styleTip: "Visual style",
    modeTip: "Dark or Light mode",
    quality: "Quality",
    speed: "Speed",
    fail: "Failure",
    vernier: "Caliper",
    copyPre: "Copy",
    copyPost: "mm³/s to OrcaSlicer",
    copyNone: "Copy settings to OrcaSlicer",
    copied: "Copied to clipboard!",
    copyErr: "Copy blocked by browser",
    ringSafe: "Safe ceiling",
    ringSlice: "Sliced flow (P98)",
    ringProfile: "Profile limit",
    ringPreflight: "Pre-flight",
    profOver: "Comfortable",
    profEdge: "Near limit",
    profExceed: "Exceeded",
    profPrefix: "Profile limit",
    noFlow: "No flow limit",
    capa2: "G-code vs. Real print",
    capa1: "Pre-flight · G-code only",
    compHeater: "Heater",
    compNozzle: "Nozzle",
    compRhythm: "Rhythm / Motion",
    compEnv: "Profile / Env",
    planGcodeTag: "G-code plan",
    planHeaterDet: "Planned G-code target · attach CSV to measure real stability",
    planRhythmDet: "Planned G-code run · attach CSV to compare actual print time",
    chartThermal: "G-code vs. Real print (nozzle temperature by layer)",
    chartFlowPlan: "Sliced volumetric flow by layer (G-code)",
    chartFlowTest: "Max volumetric flow steps (OrcaSlicer)",
    chartLive: "Flow curve & telemetry",
    chartTabThermal: "Thermal (CSV)",
    chartTabFlow: "Slice flow",
    chartSubNoCsv: "Enable Slicing pipeline or open 📄 G-code for layer flow curve",
    chartEmpty: "Slice with Slicing pipeline enabled or open a 📄 G-code above (0 popups)",
    chartObj: "Target",
    chartLimit: "Profile limit",
    chartPeak: "Peak",
    chartLayers: "layers",
    chartSteps: "steps",
    chartLayerPrefix: "Layer ",
    limitsSum: "Evidence, applied rules & limits (read-only · zero fabricated data)",
    brandOrigin: "3DREPLIX® · Registered Trademark · Replix Core · Cuautitlán Izcalli, Mexico",
    rulesLbl: "Rules",
    sessionLbl: "Session",
    noCsv: "No CSV",
    colorOne: "color",
    colorMany: "colors",
    noColor: "No color",
    readingProf: "Reading live OrcaSlicer profile...",
    ready: "Ready",
    chipPa: "PA",
    chipFan: "Fan",
    chipRet: "Retract",
    chipLayer: "Layer",
    chipBed: "Bed",
    chipParams: "Params",
    chipOff: "Off",
    pipeTipHtml: "Auto-analysis with zero popups (one-time setup): enable <code>Process (Advanced) → Others → Slicing pipeline → Replix Check</code> and every <b>Slice plate</b> updates here automatically.",
    guideTitle: "How to use Replix Check — G-code vs. Real print",
    guideSub: "Read-only · 0 extra permissions · never alters your G-code or printer",
    guideSteps: [
      {
        n: "1", tag: "One-time · 0 popups", title: "Auto pre-flight on Slice plate",
        you: "You do: enable Process (Advanced) → Others → Slicing pipeline → Replix Check (or open 📄 G-code).",
        app: "Replix does: checks nozzle compatibility, actually used filament, PA, fan, thermal jump, and plots layer flow vs. limit."
      },
      {
        n: "2", tag: "Calibration", title: "Max Flowrate Test",
        you: "You do: slice Calibration → Max Flowrate and drag the Caliper slider to the failure height.",
        app: "Replix does: computes your real melt ceiling and gives Quality (70%) and Speed (86%) caps ready to copy."
      },
      {
        n: "3", tag: "Optional · CSV / PDF", title: "G-code vs. Real print",
        you: "You do: attach real telemetry via 📈 CSV or save a 1-page Pre-flight Sheet via 🖨 PDF.",
        app: "Replix does: compares planned G-code against measured temperature & print time to isolate heater, nozzle, or motion limits."
      }
    ],
    commTitle: "3DREPLIX® Community — Share real data & request metrics",
    commSub: "100% offline · zero network · Cuautitlán Izcalli, Mexico",
    commLeftH: "1. Anonymous physics snapshot (opt-in)",
    commLeftDesc: "Zero filenames, zero STLs, zero IPs or secrets. Only measured physics (`printer × nozzle × polymer × parameters × outcome`) to improve deterministic rules together.",
    commOutLbl: "How did this print turn out?",
    commOutcomes: [
      ["ok", "Printed well ✓"],
      ["underextrusion", "Under-extrusion"],
      ["warping", "Warping / lift"],
      ["thermal_drop", "Thermal drop"],
      ["other", "Other / pre-flight only"]
    ],
    commWishLbl: "What parameter or failure should Replix Check measure next?",
    commWishPh: "e.g., min layer time, VFA speed bands, PETG stringing, overhangs...",
    commCopyBtn: "📋 Copy anonymous JSON",
    commDlBtn: "💾 Download .json",
    commRightH: "2. Talk directly with the founder",
    commRightDesc: "Replix Check is not a guessing chatbot: it is built from real measured physics and workshop feedback. Send us your JSON or tell us what breaks your prints:",
    commIgLbl: "Instagram (quick DM / print photos)",
    commMailLbl: "Email (send JSON or feedback)",
    commWebLbl: "Replix Core & Digital Passport",
    commCopyShort: "Copy",
    commPrivacy: "Privacy first: this plugin has zero internet access (`Low risk`). Nothing leaves your PC unless you manually copy or send it.",
    pdfDocTitle: "REPLIX CHECK · PRE-FLIGHT SHEET",
    pdfDocSub: "Deterministic G-code physics analysis (read-only · zero fabricated data)",
    pdfKpiFlow: "FLOW / CEILING",
    pdfKpiProfile: "PROFILE LIMIT",
    pdfKpiTemp: "THERMAL PLAN",
    pdfKpiPhys: "PHYSICAL SETTINGS",
    pdfSecChart: "Flow / process curve",
    pdfSecTable: "Physical checks & data origin",
    pdfColCheck: "Check",
    pdfColStatus: "Status",
    pdfColVal: "Value / Finding",
    pdfColOrigin: "Origin",
    pdfFootCheckT: "Replix Check (this sheet)",
    pdfFootCheckB: "Local pre-flight & calibration diagnostics. Unsigned; does not certify or guarantee mechanical strength.",
    pdfFootCoreT: "Replix Core · 3DREPLIX® (Mexico)",
    pdfFootCoreB: "Live layer-by-layer telemetry + spool traceability + ECDSA P-256 & RFC 3161 signed Digital Product Passport · Cuautitlán Izcalli, Mexico · 3dreplix.com · @3dreplix"
  }
};

const state = {
  estilo: "__ESTILO_INI__",
  modo: "__MODO_INI__",
  lang: "es",
  goal: "speed",
  chartMode: "auto",
  guideOpen: false,
  commOpen: false,
  pipeTipDismissed: false,
  commOutcome: "ok",
  commWish: "",
  copiedMsg: "",
  copiedTimer: null,
  orcaVersion: 0,
  fuenteTxt: "",
  alturaMm: (DATOS.flujo || {}).altura_vernier_mm ?? null
};

const TIENE_PUENTE_ORCA = typeof window !== "undefined" && window.orca && typeof window.orca.postMessage === "function";

function escHtml(val) {
  return String(val == null ? "" : val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function t(k) { return (I18N[state.lang] || I18N.es)[k] || k; }

function fmtDurShort(seg) {
  if (!seg || seg <= 0) return "";
  const tot = Math.round(Number(seg));
  const h = Math.floor(tot / 3600);
  const m = Math.floor((tot % 3600) / 60);
  const s = tot % 60;
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m ${s}s`;
  return `${s}s`;
}

function traducirTextoDinamico(txt) {
  if (!txt || state.lang !== "en") return txt || "";
  let out = String(txt);
  out = out.replace(/^Base (?=\d)/, "Layer 1 ");
  out = out.replace(/^Cám (?=\d)/, "Chmb ");
  out = out.replace(/^Plato (\d+)/g, "Plate $1");
  out = out.replace(/ · Plato (\d+)/g, " · Plate $1");

  const pares = [
    ["Perfil vivo · OrcaSlicer", "Live OrcaSlicer profile"],
    ["Perfil vivo de OrcaSlicer", "Live OrcaSlicer profile"],
    ["Slice Orca", "Orca slice"],
    ["Slice detectado", "Slice detected"],
    ["Exportado Orca", "Orca export"],
    ["Capa 2 · CSV:", "Layer 2 · CSV:"],
    ["CSV sin filas activas:", "CSV has no active print rows:"],
    ["Sin telemetría", "No telemetry"],
    ["Sin dato", "No data"],
    ["No declarada", "Not set"],
    ["No declarado", "Not set"],
    ["Correcto", "OK"],
    ["Firme", "Steady"],
    ["Oscila", "Oscillating"],
    ["Lento vs. plan", "Slow vs. plan"],
    ["Con pausa", "Paused"],
    ["Pausada", "Paused"],
    ["Tope físico", "Physical ceiling"],
    ["Transferencia", "Heat transfer"],
    ["Declarada", "Declared"],
    ["Pre-vuelo G-code completado", "G-code pre-flight complete"],
    ["Pre-vuelo:", "Pre-flight:"],
    ["Sin cámara declarada para ", "No chamber temperature set for "],
    ["Salto térmico Capa 1 → cuerpo", "Layer 1 → body thermal jump"],
    ["Diferencia ≥ 15 °C: las primeras capas del cuerpo se imprimen mientras la boquilla sigue ajustando.", "Delta ≥ 15 °C: early body layers print while the hotend is still settling."],
    ["Pressure Advance alto", "High Pressure Advance"],
    ["Valores > 0.12 en extrusor directo pueden abrir huecos en esquinas; confirma si es extrusor Bowden.", "Values > 0.12 on direct-drive extruders can open corner gaps; verify if Bowden."],
    ["Ventilador hasta ", "Part fan up to "],
    ["Enfriamiento alto en polímeros técnicos aumenta riesgo de warping y menor unión entre capas.", "High cooling on engineering polymers increases warping and weakens layer adhesion."],
    ["Ventilador de capa en 0 % para PLA", "Part fan at 0% for PLA"],
    ["Sin enfriamiento en PLA los voladizos y puentes suelen deformarse.", "Without cooling on PLA, overhangs and bridges tend to curl or sag."],
    ["Pico de flujo en capa ", "Flow peak at layer "],
    ["Esta pieza roza el techo de flujo de tu perfil; revisa con Max Flowrate si ves subextrusión.", "This slice approaches your profile flow ceiling; verify with Max Flowrate if under-extruding."],
    ["Boquilla de latón con ", "Brass nozzle with "],
    ["fibra (CF/GF)", "fiber (CF/GF)"],
    ["partículas Glow", "Glow particles"],
    ["Límite de fusión en ", "Melt-zone limit on "],
    ["Cuello de botella térmico", "Thermal bottleneck"],
    ["Límite de ritmo/aceleración", "Motion/acceleration limit"],
    ["Tope medido por vernier:", "Caliper-measured ceiling:"],
    ["Tope medido con vernier.", "Caliper-measured ceiling."],
    ["Tope por vernier (sin telemetría térmica en vivo).", "Caliper ceiling (no live thermal telemetry)."],
    ["Conecta un CSV real para medir estabilidad del calentador.", "Attach a real CSV to measure heater stability."],
    ["Sin CSV real para comparar tiempo ejecutado vs. G-code.", "Attach a real CSV to compare real print time vs. G-code."],
    ["Sin prueba de flujo máximo en esta sesión.", "No Max Flow calibration test in this session."],
    ["Falta medida física de flujo máximo.", "Missing physical Max Flow measurement."],
    ["Sin alertas de pre-vuelo.", "No pre-flight warnings."],
    ["Perfil y entorno dentro de rango.", "Profile & environment within range."],
    ["Impresión normal sin prueba de flujo asociada; se evaluó el G-code sin telemetría en vivo.", "Standard print (no Max Flow test); evaluated G-code without live telemetry."],
    ["Impresión normal sin prueba de flujo asociada; se evaluó el G-code y la telemetría real.", "Standard print (no Max Flow test); evaluated G-code and real telemetry."],
    ["Evaluado sólo con G-code y medida física; conecta CSV para separar calentador vs. zona de fusión.", "Evaluated with G-code + caliper only; attach CSV to separate heater vs. melt zone."],
    ["Replix Check mide y diagnostica el proceso; no certifica ni garantiza resistencia mecánica de piezas.", "Replix Check measures and diagnoses the process; it does not certify or guarantee mechanical strength."],
    ["Los techos de Calidad (70 %) y Velocidad (86 %) son reglas prácticas iniciales (origen: DERIVADO).", "Quality (70%) and Speed (86%) ceilings are practical starting rules (origin: DERIVED)."],
    ["Evaluado en Capa 1 (sólo G-code): sin telemetría térmica ni de ritmo en vivo.", "Evaluated at Layer 1 (G-code only): no live thermal or rhythm telemetry."],
    ["La altura de falla proviene de medición declarada por el operador (vernier/inspección visual).", "Failure height comes from operator-declared measurement (caliper/visual inspection)."],
    ["Calentador firme", "Steady heater"],
    ["y ritmo cumplido", "and rhythm on target"],
    ["la falla en ", "failure at "],
    ["apunta a la zona de fusión.", "points to the melt zone."],
    ["Último escalón sano en ", "Last healthy step on "],
    ["Caída térmica sostenida ≥ 30 s", "Sustained thermal drop ≥ 30 s"],
    ["Oscilación térmica ≥ 3 °C fuera de rampa; revisar PID o corrientes de aire.", "Thermal oscillation ≥ 3 °C; check PID or drafts."],
    ["Desvío máximo ", "Max deviation "],
    [" contra objetivo.", " vs. target."],
    ["Hubo pausa durante la sesión; el ritmo no se evalúa.", "Print was paused; rhythm not evaluated."],
    ["Cámara medida ", "Measured chamber "],
    ["Capa 1 pide ", "Layer 1 asks "],
    ["Cuerpo pide ", "Body asks "],
    [" sobre rango)", " over range)"],
    [" fuera de rango", " out of range"],
    ["Cama a ", "Bed at "],
    [" para ", " for "],
    [" en ", " on "],
    ["aviso(s)", "warning(s)"],
    ["capas", "layers"],
    [" °C mín", " °C min"],
    [" máx", " max"],
    ["acero endurecido", "hardened steel"],
    ["latón", "brass"],
    ["(sin telemetría)", "(no telemetry)"],
    ["Listo", "Ready"],
    ["Actualizado", "Updated"]
  ];
  for (const [es, en] of pares) {
    if (out.includes(es)) out = out.split(es).join(en);
  }
  return out;
}

function fmtBoquilla(v) {
  if (!v) return state.lang === "en" ? "Not set" : "Sin declarar";
  const k = String(v).trim().toLowerCase();
  const mapa = state.lang === "en" ? NOMBRES_BOQUILLA_EN : NOMBRES_BOQUILLA_ES;
  return mapa[k] || v;
}

function setStatusTxt(txt) {
  state.fuenteTxt = txt || "";
  const el = document.getElementById("live-status");
  if (el) el.textContent = traducirTextoDinamico(state.fuenteTxt || ((DATOS.contexto || {}).archivo_gcode || t("ready")));
}

function aplicarNuevosDatos(nuevo, fuente, ver) {
  if (!nuevo || typeof nuevo !== "object") return;
  DATOS = nuevo;
  if (ver != null) state.orcaVersion = ver;
  state.alturaMm = (DATOS.flujo || {}).altura_vernier_mm ?? null;
  document.querySelectorAll(".js-printer-media").forEach(el => { delete el.dataset.renderedImg; });
  if (fuente) setStatusTxt(fuente);
  render();
}

function orcaLeerPerfil() {
  if (!TIENE_PUENTE_ORCA) return;
  setStatusTxt(t("readingProf"));
  window.orca.postMessage({ cmd: "leer_perfil" });
}

function orcaSubirArchivo(inputEl, cmd) {
  if (!TIENE_PUENTE_ORCA || !inputEl || !inputEl.files || !inputEl.files[0]) return;
  const f = inputEl.files[0];
  if (f.size > 25 * 1024 * 1024) {
    setStatusTxt(state.lang === "en" ? "File >25 MB" : "Archivo >25 MB");
    inputEl.value = "";
    return;
  }
  setStatusTxt((state.lang === "en" ? "Reading " : "Analizando ") + f.name + "...");
  const reader = new FileReader();
  reader.onload = () => {
    const res = String(reader.result || "");
    const idx = res.indexOf(",");
    const b64 = idx >= 0 ? res.slice(idx + 1) : res;
    window.orca.postMessage({ cmd, nombre: f.name, b64 });
    inputEl.value = "";
  };
  reader.onerror = () => {
    setStatusTxt(state.lang === "en" ? "File read error" : "Error leyendo archivo");
    inputEl.value = "";
  };
  reader.readAsDataURL(f);
}

function iniciarPuenteOrca() {
  if (!TIENE_PUENTE_ORCA) return;
  const acts = document.getElementById("orca-actions");
  if (acts) acts.classList.remove("hidden");
  if (typeof window.orca.onMessage === "function") {
    window.orca.onMessage(msg => {
      if (!msg || typeof msg !== "object") return;
      if (msg.type === "datos" && msg.datos) {
        aplicarNuevosDatos(msg.datos, msg.fuente || t("ready"), msg.version);
      } else if (msg.type === "estado") {
        setStatusTxt(msg.texto || t("ready"));
      }
    });
  }
  window.orca.postMessage({ cmd: "init", version: state.orcaVersion });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) window.orca.postMessage({ cmd: "sync", version: state.orcaVersion });
  });
  window.addEventListener("focus", () => {
    window.orca.postMessage({ cmd: "sync", version: state.orcaVersion });
  });
}

function hexToRgb(hex) {
  let h = String(hex || "").replace("#", "").trim();
  if (h.length === 3) h = h.split("").map(c => c + c).join("");
  if (!/^[0-9a-fA-F]{6}$/.test(h)) return [96, 205, 255];
  const n = parseInt(h, 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function rgbaStr(hex, alpha, isLight) {
  let [r, g, b] = hexToRgb(hex);
  const lum = 0.299 * r + 0.587 * g + 0.114 * b;
  if (!isLight && lum < 36) { r = 92; g = 104; b = 124; }
  else if (isLight && lum > 236) { r = 148; g = 163; b = 184; }
  return `rgba(${r},${g},${b},${alpha})`;
}

function coloresActivos() {
  const ctx = DATOS.contexto || {};
  const validos = (ctx.colores_filamento || []).filter(c => /^#[0-9a-fA-F]{6}$/.test(String(c))).slice(0, 16);
  return { colores: validos, origen: ctx.colores_origen || "NO_EVALUABLE" };
}

function construirAuraEscenario(colores, isLight) {
  if (!colores.length) {
    const def = isLight ? "rgba(0,103,192,0.22)" : "rgba(96,205,255,0.28)";
    return {
      aura: `radial-gradient(circle, ${def} 0%, transparent 72%)`,
      ring: `linear-gradient(135deg, ${def}, transparent)`
    };
  }
  const aAura = isLight ? 0.44 : 0.64;
  const aRing = isLight ? 0.72 : 0.88;
  if (colores.length === 1) {
    const c1 = rgbaStr(colores[0], aAura, isLight);
    const r1 = rgbaStr(colores[0], aRing, isLight);
    return {
      aura: `radial-gradient(circle at 50% 50%, ${c1} 0%, transparent 74%)`,
      ring: `linear-gradient(135deg, ${r1}, rgba(128,128,128,0.18))`
    };
  }
  const n = colores.length;
  const stopsA = [], stopsR = [];
  for (let i = 0; i < n; i++) {
    const p0 = ((i / n) * 100).toFixed(2);
    const p1 = (((i + 1) / n) * 100).toFixed(2);
    stopsA.push(`${rgbaStr(colores[i], aAura, isLight)} ${p0}% ${p1}%`);
    stopsR.push(`${rgbaStr(colores[i], aRing, isLight)} ${p0}% ${p1}%`);
  }
  return {
    aura: `conic-gradient(from -90deg, ${stopsA.join(", ")})`,
    ring: `conic-gradient(from -90deg, ${stopsR.join(", ")})`
  };
}

function construirFondoApp(colores, isLight, estilo) {
  const list = colores.length ? colores : [isLight ? "#0078D4" : "#60CDFF"];
  const n = Math.min(16, list.length);
  const alphaMap = {
    macos27: isLight ? (n > 4 ? 0.32 : 0.40) : (n > 4 ? 0.36 : 0.44),
    win11: isLight ? (n > 4 ? 0.12 : 0.15) : (n > 4 ? 0.14 : 0.18),
    orca: isLight ? (n > 4 ? 0.09 : 0.11) : (n > 4 ? 0.11 : 0.14)
  };
  const alpha = alphaMap[estilo] || 0.22;
  const rad = n === 1 ? "920px" : (n <= 4 ? "720px" : (n <= 8 ? "520px" : "390px"));
  const capas = [];
  for (let i = 0; i < n; i++) {
    const ang = (i / n) * Math.PI * 2 - Math.PI / 2;
    const rx = n === 1 ? 18 : Math.round(50 + 44 * Math.cos(ang));
    const ry = n === 1 ? 14 : Math.round(50 + 42 * Math.sin(ang));
    capas.push(`radial-gradient(${rad} circle at ${rx}% ${ry}%, ${rgbaStr(list[i], alpha, isLight)}, transparent 58%)`);
  }
  if (estilo === "win11") {
    return { img: `${capas.join(", ")}, linear-gradient(${isLight ? "#f3f3f3,#f3f3f3" : "#202020,#202020"})`, size: "100% 100%" };
  }
  if (estilo === "orca") {
    const base = isLight ? "#eef1f5" : "#1c1e21";
    const grid = isLight ? "rgba(15,23,42,0.045)" : "rgba(255,255,255,0.032)";
    const extras = new Array(n + 1).fill("100% 100%");
    return {
      img: `linear-gradient(${grid} 1px, transparent 1px), linear-gradient(90deg, ${grid} 1px, transparent 1px), ${capas.join(", ")}, linear-gradient(${base},${base})`,
      size: `24px 24px, 24px 24px, ${extras.join(", ")}`
    };
  }
  return {
    img: `${capas.join(", ")}, ${isLight ? "linear-gradient(145deg, #e0f2fe 0%, #eef2ff 50%, #ecfdf5 100%)" : "linear-gradient(140deg, #07101d 0%, #0d1528 50%, #0f1021 100%)"}`,
    size: "100% 100%"
  };
}

function resolverAlturaLocal(escalones, alt) {
  if (!escalones || !escalones.length || alt == null) return null;
  let falla = null, sano = null;
  for (let i = 0; i < escalones.length; i++) {
    const e = escalones[i];
    if (e.z_hasta != null && e.z_hasta >= alt) {
      falla = e; sano = i > 0 ? escalones[i - 1] : null; break;
    }
  }
  if (!falla) { const u = escalones[escalones.length - 1]; return { tope: u.valor, falla: null }; }
  return { tope: sano ? sano.valor : null, falla: falla.valor };
}

function metricasActuales() {
  const esc = (DATOS.prueba && DATOS.prueba.escalones_resumen) || [];
  let tope = (DATOS.flujo || {}).tope_sano_mm3s;
  let falla = (DATOS.flujo || {}).falla_mm3s;
  if (esc.length && state.alturaMm != null) {
    const r = resolverAlturaLocal(esc, state.alturaMm);
    if (r) { tope = r.tope; falla = r.falla; }
  }
  const q = tope != null ? +(tope * 0.70).toFixed(1) : null;
  const s = tope != null ? +(tope * 0.86).toFixed(1) : null;
  const active = state.goal === "quality" ? q : s;
  const pref = (DATOS.flujo || {}).perfil_actual_mm3s;
  const sliceP98 = (DATOS.flujo || {}).flujo_pico_p98_gcode_mm3s;
  let estPref = "NO_EVALUABLE";
  if (tope != null && pref != null) {
    estPref = pref <= s ? "SOBRADO" : (pref <= tope ? "AL_LIMITE" : "EXCEDIDO");
  }
  return { tope, falla, q, s, active, pref, sliceP98, estPref };
}

function valorFlujoCopiar(m) {
  return m.active != null ? m.active : m.pref;
}

function setEstilo(e) { state.estilo = e; render(); }
function setModo(m) { state.modo = m; render(); }
function setGoal(g) { state.goal = g; render(); }
function setChartMode(cm) { state.chartMode = cm; render(); }
function toggleGuide() {
  state.guideOpen = !state.guideOpen;
  if (state.guideOpen) state.commOpen = false;
  render();
}
function toggleComm() {
  state.commOpen = !state.commOpen;
  if (state.commOpen) state.guideOpen = false;
  render();
}
function cerrarPipeTip() { state.pipeTipDismissed = true; render(); }
function toggleLang() { state.lang = state.lang === "es" ? "en" : "es"; render(); }
function setCommOutcome(code) { state.commOutcome = code; renderComunidad(); }
function onWishInput(v) { state.commWish = String(v || "").slice(0, 200); renderComunidadJson(); }
function onSlider(v) {
  state.alturaMm = parseFloat(v);
  document.querySelectorAll(".js-sl").forEach(el => el.value = state.alturaMm);
  render();
}

function mostrarFeedbackCopia(msg) {
  state.copiedMsg = msg;
  if (state.copiedTimer) clearTimeout(state.copiedTimer);
  render();
  state.copiedTimer = setTimeout(() => {
    state.copiedMsg = "";
    state.copiedTimer = null;
    render();
  }, 1300);
}

function copiarTextoConCallback(texto, onOk, onErr) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === "function") {
    navigator.clipboard.writeText(texto).then(
      () => onOk && onOk(),
      () => copiarFallbackTextarea(texto, onOk, onErr)
    );
  } else {
    copiarFallbackTextarea(texto, onOk, onErr);
  }
}

function copiarFallbackTextarea(texto, onOk, onErr) {
  try {
    const ta = document.createElement("textarea");
    ta.value = texto;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    document.body.removeChild(ta);
    if (ok) { if (onOk) onOk(); } else { if (onErr) onErr(); }
  } catch (e) {
    if (onErr) onErr();
  }
}

function copyOrca() {
  const m = metricasActuales();
  const a = DATOS.ajustes_orca || {};
  const lines = [];
  const valFlujo = valorFlujoCopiar(m);
  if (valFlujo != null) lines.push(`filament_max_volumetric_speed = ${valFlujo}`);
  if (a.nozzle_temperature != null) lines.push(`nozzle_temperature = ${a.nozzle_temperature}`);
  if (a.nozzle_temperature_initial_layer_recomendada != null) lines.push(`nozzle_temperature_initial_layer = ${a.nozzle_temperature_initial_layer_recomendada}`);
  copiarTextoConCallback(lines.join("\n"), () => mostrarFeedbackCopia(t("copied")), () => mostrarFeedbackCopia(t("copyErr")));
}

function construirAporteAnonimo() {
  const ctx = DATOS.contexto || {};
  const fl = DATOS.flujo || {};
  const aj = DATOS.ajustes_orca || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const m = metricasActuales();
  const avisos = ((DATOS.semaforo_prevuelo || {}).avisos || []).map(a => a.codigo);
  return {
    schema: "replix-check-community-v1",
    version: DATOS.version || "0.1.0",
    slicer: (ctx.laminador && ctx.laminador.nombre) ? `${ctx.laminador.nombre} ${ctx.laminador.version || ""}`.trim() : "OrcaSlicer",
    printer_model: ctx.impresora || null,
    nozzle_mm: ctx.boquilla_diametro_mm ?? null,
    nozzle_material: ctx.boquilla_material || null,
    polymer_family: ctx.familia_material || null,
    layer_height_mm: ctx.altura_capa_mm ?? null,
    nozzle_temp_c: aj.nozzle_temperature ?? null,
    nozzle_temp_l1_c: aj.nozzle_temperature_initial_layer_actual ?? null,
    bed_temp_c: ctx.cama_temp_c ?? null,
    pa_enabled: !!ctx.pa_activo,
    pa_value: ctx.pa_valor ?? null,
    fan_min_pct: ctx.fan_min_pct ?? null,
    fan_max_pct: ctx.fan_max_pct ?? null,
    retraction_mm: ctx.retraccion_mm ?? null,
    profile_flow_limit_mm3s: fl.perfil_actual_mm3s ?? null,
    slice_flow_p98_mm3s: fl.flujo_pico_p98_gcode_mm3s ?? null,
    slice_flow_max_mm3s: gFlow.pico_max_mm3s ?? null,
    measured_safe_ceiling_mm3s: m.tope ?? null,
    params_read_count: ctx.total_parametros_gcode ?? null,
    warnings: avisos,
    outcome: state.commOutcome,
    feature_request: state.commWish.trim() || null
  };
}

function renderComunidadJson() {
  const pre = document.getElementById("c-json-preview");
  if (pre) pre.textContent = JSON.stringify(construirAporteAnonimo(), null, 2);
}

function renderComunidad() {
  const panel = document.getElementById("community-panel");
  const btn = document.getElementById("b-comm");
  panel.classList.toggle("hidden", !state.commOpen);
  btn.classList.toggle("active", state.commOpen);
  btn.textContent = t("commBtn");
  btn.title = t("commTip");
  if (!state.commOpen) return;

  document.getElementById("c-title").textContent = t("commTitle");
  document.getElementById("c-sub").textContent = t("commSub");
  document.getElementById("c-left-h").textContent = t("commLeftH");
  document.getElementById("c-left-desc").textContent = t("commLeftDesc");
  document.getElementById("c-out-lbl").textContent = t("commOutLbl");
  document.getElementById("c-wish-lbl").textContent = t("commWishLbl");
  const wishEl = document.getElementById("c-wish");
  wishEl.placeholder = t("commWishPh");
  if (wishEl.value !== state.commWish) wishEl.value = state.commWish;
  document.getElementById("c-btn-copy").textContent = t("commCopyBtn");
  document.getElementById("c-btn-dl").textContent = t("commDlBtn");
  document.getElementById("c-right-h").textContent = t("commRightH");
  document.getElementById("c-right-desc").textContent = t("commRightDesc");
  document.getElementById("c-ig-lbl").textContent = t("commIgLbl");
  document.getElementById("c-mail-lbl").textContent = t("commMailLbl");
  document.getElementById("c-web-lbl").textContent = t("commWebLbl");
  ["c-copy-ig", "c-copy-mail", "c-copy-web"].forEach(id => {
    const el = document.getElementById(id);
    if (el && !el.dataset.tempLbl) el.textContent = t("commCopyShort");
  });
  document.getElementById("c-privacy").textContent = t("commPrivacy");

  const outs = I18N[state.lang].commOutcomes || [];
  document.getElementById("c-outcomes").innerHTML = outs.map(([code, lbl]) =>
    `<button class="mini-btn outlined${state.commOutcome === code ? " active" : ""}" onclick="setCommOutcome('${escHtml(code)}')">${escHtml(lbl)}</button>`
  ).join("");
  renderComunidadJson();
}

function copiarAporteJson() {
  const txt = JSON.stringify(construirAporteAnonimo(), null, 2);
  const fb = document.getElementById("c-feedback");
  copiarTextoConCallback(
    txt,
    () => { if (fb) { fb.textContent = t("copied"); setTimeout(() => { fb.textContent = ""; }, 1800); } },
    () => { if (fb) fb.textContent = t("copyErr"); }
  );
}

function descargarAporteJson() {
  const txt = JSON.stringify(construirAporteAnonimo(), null, 2);
  try {
    const blob = new Blob([txt], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "replix_check_aporte_anonimo.json";
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 500);
  } catch (e) {
    copiarAporteJson();
  }
}

function copiarContacto(valor, btnEl) {
  copiarTextoConCallback(valor, () => {
    if (!btnEl) return;
    btnEl.dataset.tempLbl = "1";
    btnEl.textContent = "✓";
    setTimeout(() => { delete btnEl.dataset.tempLbl; btnEl.textContent = t("commCopyShort"); }, 1200);
  });
}

function construirSvgPrint(m) {
  const gTerm = DATOS.grafica_termica || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const pr = DATOS.prueba || {};
  const W = 680, H = 148, pL = 38, pR = 16, pT = 14, pB = 22;
  const pw = W - pL - pR, ph = H - pT - pB;

  if (gTerm.disponible && gTerm.puntos && gTerm.puntos.length >= 2) {
    const pts = gTerm.puntos;
    const temps = pts.map(p => Number(p.boq_real_c)).filter(v => !isNaN(v));
    const obj = Number(gTerm.objetivo_c || temps[0] || 200);
    const minT = Math.floor(Math.min(...temps, obj) - 3);
    const maxT = Math.ceil(Math.max(...temps, obj) + 2);
    const xOf = i => (pL + (i / (pts.length - 1)) * pw).toFixed(1);
    const yOf = v => (pT + (1 - (v - minT) / Math.max(1, maxT - minT)) * ph).toFixed(1);
    const poly = pts.map((p, i) => `${xOf(i)},${yOf(Number(p.boq_real_c))}`).join(" ");
    const yObj = yOf(obj);
    return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="145">
      <line x1="${pL}" y1="${yObj}" x2="${W - pR}" y2="${yObj}" stroke="#15803D" stroke-width="1.2" stroke-dasharray="4 3"/>
      <polyline fill="none" stroke="#1E5BC6" stroke-width="2" points="${poly}"/>
      <text x="${W - pR}" y="${Math.max(11, Number(yObj) - 3)}" text-anchor="end" font-size="9" font-family="monospace" fill="#15803D">${escHtml(t("chartObj"))}: ${obj.toFixed(0)} °C</text>
      <text x="${pL}" y="${H - 5}" font-size="9" font-family="monospace" fill="#526071">${escHtml(t("chartLayerPrefix") + pts[0].capa)}</text>
      <text x="${W - pR}" y="${H - 5}" text-anchor="end" font-size="9" font-family="monospace" fill="#526071">${escHtml(t("chartLayerPrefix") + pts[pts.length - 1].capa)}</text>
    </svg>`;
  }

  if (gFlow.disponible && gFlow.puntos && gFlow.puntos.length >= 2) {
    const pts = gFlow.puntos;
    const lim = Number(gFlow.limite_perfil_mm3s || 0);
    const vals = pts.map(p => Number(p.flujo_mm3s || 0));
    const maxF = Math.max(...vals, lim * 1.1, 10);
    const xOf = i => (pL + (i / Math.max(1, pts.length - 1)) * pw).toFixed(1);
    const yOf = v => (pT + (1 - Math.max(0, v) / maxF) * ph).toFixed(1);
    const poly = pts.map((p, i) => `${xOf(i)},${yOf(Number(p.flujo_mm3s || 0))}`).join(" ");
    const area = `${poly} ${xOf(pts.length - 1)},${pT + ph} ${xOf(0)},${pT + ph}`;
    const limSvg = lim > 0
      ? `<line x1="${pL}" y1="${yOf(lim)}" x2="${W - pR}" y2="${yOf(lim)}" stroke="#15803D" stroke-width="1.4" stroke-dasharray="5 3"/>
         <text x="${W - pR}" y="${Math.max(11, Number(yOf(lim)) - 3)}" text-anchor="end" font-size="9" font-weight="bold" font-family="monospace" fill="#15803D">${escHtml(t("chartLimit"))}: ${lim.toFixed(1)} mm³/s</text>`
      : "";
    return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="145">
      <line x1="${pL}" y1="${pT + ph}" x2="${W - pR}" y2="${pT + ph}" stroke="#DCE2EA" stroke-width="1"/>
      <polygon fill="#1E5BC6" fill-opacity="0.12" points="${area}"/>
      <polyline fill="none" stroke="#1E5BC6" stroke-width="1.9" points="${poly}"/>
      ${limSvg}
      <text x="${pL - 5}" y="${pT + 8}" text-anchor="end" font-size="8.5" font-family="monospace" fill="#526071">${Math.round(maxF)}</text>
      <text x="${pL - 5}" y="${pT + ph}" text-anchor="end" font-size="8.5" font-family="monospace" fill="#526071">0</text>
      <text x="${pL}" y="${H - 5}" font-size="9" font-family="monospace" fill="#526071">${escHtml(t("chartLayerPrefix") + pts[0].capa)}</text>
      <text x="${W - pR}" y="${H - 5}" text-anchor="end" font-size="9" font-family="monospace" fill="#526071">${escHtml(t("chartLayerPrefix") + pts[pts.length - 1].capa)}</text>
    </svg>`;
  }

  if (pr.reconocida && pr.escalones_resumen && pr.escalones_resumen.length) {
    const esc = pr.escalones_resumen;
    const maxV = Math.max(...esc.map(e => Number(e.valor || 0)), 1);
    const bw = Math.max(2, pw / esc.length - 1.5);
    const rects = esc.map((e, i) => {
      const x = (pL + (i / esc.length) * pw).toFixed(1);
      const bh = ((Number(e.valor || 0) / maxV) * ph).toFixed(1);
      const y = (pT + ph - Number(bh)).toFixed(1);
      const fallado = state.alturaMm != null && e.z_hasta != null && e.z_hasta >= state.alturaMm;
      return `<rect x="${x}" y="${y}" width="${bw.toFixed(1)}" height="${bh}" fill="${fallado ? "#DC2626" : "#1E5BC6"}" fill-opacity="${fallado ? "0.4" : "0.85"}"/>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="145">
      ${rects}
      <text x="${pL}" y="${H - 5}" font-size="9" font-family="monospace" fill="#526071">${escHtml(String(esc[0].valor || "") + " mm³/s")}</text>
      <text x="${W - pR}" y="${H - 5}" text-anchor="end" font-size="9" font-family="monospace" fill="#526071">${escHtml(String(esc[esc.length - 1].valor || "") + " mm³/s")}</text>
    </svg>`;
  }

  return `<div style="padding:18px;text-align:center;font-size:8.5pt;color:#526071;">${escHtml(t("chartEmpty"))}</div>`;
}

function construirHojaPdf() {
  const sheet = document.getElementById("print-sheet");
  if (!sheet) return;
  const ctx = DATOS.contexto || {};
  const bn = DATOS.cuello_botella || {};
  const aj = DATOS.ajustes_orca || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const m = metricasActuales();
  const fmt = v => v != null ? Number(v).toFixed(1) : "—";
  const avisos = (DATOS.semaforo_prevuelo || {}).avisos || [];

  const sevCls = bn.severidad === "ROJO" ? "err" : (bn.severidad === "AMARILLO" ? "warn" : (bn.severidad === "OK" ? "ok" : ""));
  const kpiFlowVal = m.tope != null ? `${fmt(m.tope)} mm³/s` : (m.sliceP98 != null ? `P98 ${fmt(m.sliceP98)}` : "—");
  const kpiFlowSub = m.tope != null
    ? `${t("quality")} ${fmt(m.q)} · ${t("speed")} ${fmt(m.s)} [DERIVADO]`
    : (gFlow.pico_max_mm3s != null ? `${t("chartPeak")} ${fmt(gFlow.pico_max_mm3s)} mm³/s (L${gFlow.capa_pico_max || "?"}) [G-CODE]` : "[NO_EVALUABLE]");

  const kpiProfVal = m.pref != null ? `${fmt(m.pref)} mm³/s` : "—";
  const kpiProfSub = (m.sliceP98 != null && m.pref) ? `${Math.round((m.sliceP98 / m.pref) * 100)} % P98 / perfil [G-CODE]` : "[G-CODE]";

  const tC1 = aj.nozzle_temperature_initial_layer_actual;
  const tC = aj.nozzle_temperature;
  const kpiTempVal = tC != null ? `${Math.round(tC)} °C` : "—";
  const kpiTempSub = `C1 ${tC1 != null ? Math.round(tC1) + "°" : "—"} · ${t("chipBed")} ${ctx.cama_temp_c != null ? Math.round(ctx.cama_temp_c) + "°" : "—"} [G-CODE]`;

  const paTxt = ctx.pa_activo ? (ctx.pa_valor != null ? Number(ctx.pa_valor).toFixed(3) : "On") : t("chipOff");
  const fanTxt = (ctx.fan_min_pct != null || ctx.fan_max_pct != null)
    ? `${Math.round(ctx.fan_min_pct ?? 0)}–${Math.round(ctx.fan_max_pct ?? ctx.fan_min_pct ?? 0)}%`
    : "—";
  const retTxt = ctx.retraccion_mm != null ? `${Number(ctx.retraccion_mm).toFixed(1)} mm` : "—";
  const kpiPhysVal = `PA ${paTxt}`;
  const kpiPhysSub = `${t("chipFan")} ${fanTxt} · ${t("chipRet")} ${retTxt} [G-CODE]`;

  const filas = [];
  if (avisos.length) {
    avisos.forEach(a => {
      const cls = a.severidad === "ROJO" ? "err" : "warn";
      filas.push(`<tr>
        <td><b>${escHtml(traducirTextoDinamico(a.titulo))}</b></td>
        <td><span class="ps-tag ${cls}">${escHtml(a.severidad)}</span></td>
        <td>${escHtml(traducirTextoDinamico(a.detalle))}</td>
        <td><span class="ps-tag">${escHtml(a.origen || "G-CODE")}</span></td>
      </tr>`);
    });
  } else {
    filas.push(`<tr>
      <td><b>${escHtml(t("compEnv"))}</b></td>
      <td><span class="ps-tag ok">OK</span></td>
      <td>${escHtml(traducirTextoDinamico("Sin alertas de pre-vuelo."))}</td>
      <td><span class="ps-tag">G-CODE</span></td>
    </tr>`);
  }
  const comps = DATOS.componentes || {};
  [[t("compHeater"), comps.calentador], [t("compNozzle"), comps.boquilla], [t("compRhythm"), comps.ritmo]].forEach(([nom, c]) => {
    if (!c) return;
    const cls = c.estado === "OK" ? "ok" : (c.estado === "ERROR" ? "err" : (c.estado === "AVISO" ? "warn" : ""));
    const etq = nom === t("compNozzle") ? fmtBoquilla(c.etiqueta) : traducirTextoDinamico(c.etiqueta || "—");
    filas.push(`<tr>
      <td><b>${escHtml(nom)}</b></td>
      <td><span class="ps-tag ${cls}">${escHtml(etq)}</span></td>
      <td>${escHtml(traducirTextoDinamico((c.valor && c.valor !== "—" ? c.valor + " · " : "") + (c.detalle || "")))}</td>
      <td><span class="ps-tag">${escHtml(c.origen || "NO_EVALUABLE")}</span></td>
    </tr>`);
  });

  const durTxt = fmtDurShort(ctx.duracion_planeada_s);
  const subMeta = [
    ctx.impresora || "OrcaSlicer",
    `${fmtBoquilla(ctx.boquilla_material)}${ctx.boquilla_diametro_mm ? " " + ctx.boquilla_diametro_mm + " mm" : ""}`,
    traducirTextoDinamico(ctx.material || "—"),
    ctx.total_capas ? `${ctx.total_capas} ${t("chartLayers")}` : "",
    durTxt,
    ctx.filamento_estimado_g ? `${Number(ctx.filamento_estimado_g).toFixed(1)} g` : ""
  ].filter(Boolean).join(" · ");

  sheet.innerHTML = `
    <div class="ps-header">
      <div class="ps-brand">
        ${SVG_LOGO_R_PDF}
        <div>
          <div class="ps-title">${escHtml(t("pdfDocTitle"))}</div>
          <div class="ps-sub">${escHtml(t("pdfDocSub"))}</div>
        </div>
      </div>
      <div class="ps-meta">
        <div><b>${escHtml(ctx.archivo_gcode || "OrcaSlicer")}</b></div>
        <div>SHA-256: ${escHtml(ctx.sha256_16 || "—")} · ${escHtml((DATOS.generado_utc || "").replace("T", " ").replace("Z", " UTC"))}</div>
      </div>
    </div>

    <div class="ps-banner ${sevCls}">
      <div style="font-weight:800;font-size:10.5pt;">${escHtml(traducirTextoDinamico(bn.titulo || "—"))}</div>
      <div style="font-size:8.4pt;color:#334155;margin-top:2px;">${escHtml(subMeta)}</div>
      <div style="font-size:8.2pt;color:#526071;margin-top:2px;">${escHtml(traducirTextoDinamico(bn.resumen || ""))}</div>
    </div>

    <div class="ps-kpis">
      <div class="ps-kpi"><div class="ps-kpi-k">${escHtml(t("pdfKpiFlow"))}</div><div class="ps-kpi-v">${escHtml(kpiFlowVal)}</div><div class="ps-kpi-s">${escHtml(kpiFlowSub)}</div></div>
      <div class="ps-kpi"><div class="ps-kpi-k">${escHtml(t("pdfKpiProfile"))}</div><div class="ps-kpi-v">${escHtml(kpiProfVal)}</div><div class="ps-kpi-s">${escHtml(kpiProfSub)}</div></div>
      <div class="ps-kpi"><div class="ps-kpi-k">${escHtml(t("pdfKpiTemp"))}</div><div class="ps-kpi-v">${escHtml(kpiTempVal)}</div><div class="ps-kpi-s">${escHtml(kpiTempSub)}</div></div>
      <div class="ps-kpi"><div class="ps-kpi-k">${escHtml(t("pdfKpiPhys"))}</div><div class="ps-kpi-v">${escHtml(kpiPhysVal)}</div><div class="ps-kpi-s">${escHtml(kpiPhysSub)}</div></div>
    </div>

    <div class="ps-sec-title">${escHtml(t("pdfSecChart"))}</div>
    <div class="ps-chart-box">${construirSvgPrint(m)}</div>

    <div class="ps-sec-title">${escHtml(t("pdfSecTable"))}</div>
    <table class="ps-table">
      <thead>
        <tr>
          <th style="width:26%;">${escHtml(t("pdfColCheck"))}</th>
          <th style="width:14%;">${escHtml(t("pdfColStatus"))}</th>
          <th>${escHtml(t("pdfColVal"))}</th>
          <th style="width:15%;">${escHtml(t("pdfColOrigin"))}</th>
        </tr>
      </thead>
      <tbody>${filas.join("")}</tbody>
    </table>

    <div class="ps-footer">
      <div class="ps-foot-box">
        <div style="font-weight:800;color:#14171C;margin-bottom:2px;">${escHtml(t("pdfFootCheckT"))}</div>
        <div>${escHtml(t("pdfFootCheckB"))}</div>
      </div>
      <div class="ps-foot-box">
        <div style="font-weight:800;color:#1E5BC6;margin-bottom:2px;">${escHtml(t("pdfFootCoreT"))}</div>
        <div>${escHtml(t("pdfFootCoreB"))}</div>
      </div>
    </div>
  `;
}

function exportarPdf() {
  construirHojaPdf();
  if (typeof window.print === "function") {
    window.print();
  }
}

function renderImpresoraYColores(isLight) {
  const ctx = DATOS.contexto || {};
  const imgInfo = ctx.imagen_impresora || {};
  const { colores, origen } = coloresActivos();
  const { aura, ring } = construirAuraEscenario(colores, isLight);

  document.querySelectorAll(".js-printer-media").forEach(el => {
    if (el.dataset.renderedImg === (imgInfo.data_uri || "SVG")) return;
    el.dataset.renderedImg = imgInfo.data_uri || "SVG";
    if (imgInfo.disponible && imgInfo.data_uri) {
      const img = document.createElement("img");
      img.className = "printer-stage-img";
      img.src = imgInfo.data_uri;
      img.alt = ctx.impresora || "3D Printer";
      el.innerHTML = "";
      el.appendChild(img);
    } else {
      el.innerHTML = SVG_IMPRESORA_RESPALDO;
    }
  });

  document.querySelectorAll(".js-printer-aura").forEach(el => { el.style.background = aura; });
  document.querySelectorAll(".js-printer-ring").forEach(el => { el.style.background = ring; });

  const shell = document.getElementById("app-shell");
  const fondo = construirFondoApp(colores, isLight, state.estilo);
  shell.style.backgroundImage = fondo.img;
  shell.style.backgroundSize = fondo.size;

  const origenSafe = escHtml(origen);
  const htmlSwatches = colores.length
    ? colores.map((c, idx) => `<span class="swatch-dot" style="background:${escHtml(c)};" title="T${idx + 1} · ${escHtml(c)} (${origenSafe})"></span>`).join("") +
      `<span class="swatch-tag mono">${colores.length} ${escHtml(colores.length === 1 ? t("colorOne") : t("colorMany"))}</span>`
    : `<span class="swatch-tag mono">${escHtml(t("noColor"))}</span>`;
  document.querySelectorAll(".js-swatches").forEach(el => { el.innerHTML = htmlSwatches; });
}

function renderQuickChips() {
  const ctx = DATOS.contexto || {};
  const avisos = (DATOS.semaforo_prevuelo || {}).avisos || [];
  const cods = new Set(avisos.map(a => a.codigo));

  const paVal = ctx.pa_activo
    ? (ctx.pa_valor != null ? Number(ctx.pa_valor).toFixed(3) : "On")
    : (ctx.pa_valor != null ? `${t("chipOff")} (${Number(ctx.pa_valor).toFixed(2)})` : t("chipOff"));
  const fanVal = (ctx.fan_min_pct != null || ctx.fan_max_pct != null)
    ? (ctx.fan_min_pct === ctx.fan_max_pct || ctx.fan_max_pct == null
      ? `${Math.round(ctx.fan_min_pct ?? ctx.fan_max_pct)} %`
      : `${Math.round(ctx.fan_min_pct ?? 0)}–${Math.round(ctx.fan_max_pct)} %`)
    : "—";
  const retVal = ctx.retraccion_mm != null ? `${Number(ctx.retraccion_mm).toFixed(1)} mm` : "—";
  const capVal = ctx.altura_capa_mm != null ? `${Number(ctx.altura_capa_mm).toFixed(2)} mm` : "—";
  const bedVal = ctx.cama_temp_c != null ? `${Math.round(ctx.cama_temp_c)} °C` : "—";
  const parVal = ctx.total_parametros_gcode ? `${ctx.total_parametros_gcode}` : "—";

  const chips = [
    [t("chipPa"), paVal, cods.has("PA_ALTO_POSIBLE_BOWDEN") ? "warn" : ""],
    [t("chipFan"), fanVal, (cods.has("VENTILADOR_ALTO_TECNICO") || cods.has("VENTILADOR_APAGADO_PLA")) ? "warn" : ""],
    [t("chipRet"), retVal, ""],
    [t("chipLayer"), capVal, cods.has("CAPA_EXCEDE_BOQUILLA") ? "err" : (cods.has("CAPA_ALTA_BOQUILLA") ? "warn" : "")],
    [t("chipBed"), bedVal, cods.has("CAMA_FRIA_MATERIAL_TECNICO") ? "err" : ""],
    [t("chipParams"), parVal, ""],
  ];
  document.getElementById("quick-chips").innerHTML = chips.map(([k, v, cls]) => `
    <div class="q-chip ${cls}">
      <span class="q-chip-k">${escHtml(k)}</span>
      <span class="q-chip-v mono">${escHtml(v)}</span>
    </div>
  `).join("");
}

function renderGuia() {
  const panel = document.getElementById("guide-panel");
  const btn = document.getElementById("b-guide");
  panel.classList.toggle("hidden", !state.guideOpen);
  btn.classList.toggle("active", state.guideOpen);
  btn.textContent = t("guideBtn");
  btn.title = t("guideTip");
  if (!state.guideOpen) return;
  document.getElementById("g-title").textContent = t("guideTitle");
  document.getElementById("g-sub").textContent = t("guideSub");
  const pasos = I18N[state.lang].guideSteps;
  document.getElementById("g-steps").innerHTML = pasos.map(p => `
    <div class="guide-step">
      <div class="flex items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <span class="guide-num">${escHtml(p.n)}</span>
          <strong style="font-size:14.5px;">${escHtml(p.title)}</strong>
        </div>
        <span class="guide-tag">${escHtml(p.tag)}</span>
      </div>
      <div style="font-size:13.5px;line-height:1.45;">${escHtml(p.you)}</div>
      <div style="font-size:13px;color:var(--mut);line-height:1.45;">${escHtml(p.app)}</div>
    </div>
  `).join("");
}

function render() {
  const m = metricasActuales();
  const ctx = DATOS.contexto || {};
  const comps = DATOS.componentes || {};
  const bn = DATOS.cuello_botella || {};
  const pr = DATOS.prueba || {};
  const aj = DATOS.ajustes_orca || {};
  const isLight = state.modo === "light";

  document.documentElement.lang = state.lang;
  const shell = document.getElementById("app-shell");
  shell.className = `app-shell skin-${state.estilo}${isLight ? " light" : ""}`;

  ["macos27", "win11", "orca"].forEach(k => {
    document.getElementById("b-" + k).classList.toggle("active", state.estilo === k);
  });
  document.getElementById("b-dark").classList.toggle("active", !isLight);
  document.getElementById("b-light").classList.toggle("active", isLight);
  document.getElementById("b-lang").textContent = state.lang === "es" ? "EN" : "ES";
  document.getElementById("btn-gq").classList.toggle("active", state.goal === "quality");
  document.getElementById("btn-gs").classList.toggle("active", state.goal === "speed");

  // Textos y tooltips traducibles EN/ES
  const bProf = document.getElementById("btn-prof-orca");
  if (bProf) { bProf.textContent = t("profBtn"); bProf.title = t("profTip"); }
  const bGc = document.getElementById("btn-gcode-orca");
  if (bGc) { bGc.textContent = t("gcodeBtn"); bGc.title = t("gcodeTip"); }
  const bCsv = document.getElementById("btn-csv-orca");
  if (bCsv) { bCsv.textContent = t("csvBtn"); bCsv.title = t("csvTip"); }
  const bPdf = document.getElementById("b-pdf");
  if (bPdf) { bPdf.textContent = t("pdfBtn"); bPdf.title = t("pdfTip"); }
  document.getElementById("grp-style").title = t("styleTip");
  document.getElementById("grp-mode").title = t("modeTip");
  document.getElementById("btn-gq").textContent = t("quality");
  document.getElementById("btn-gs").textContent = t("speed");
  document.getElementById("lbl-q").textContent = t("quality");
  document.getElementById("lbl-s").textContent = t("speed");
  document.getElementById("lbl-f").textContent = t("fail");
  document.getElementById("lbl-vernier").textContent = t("vernier");
  document.getElementById("lbl-limits-sum").textContent = t("limitsSum");
  document.getElementById("lbl-brand-origin").textContent = t("brandOrigin");

  // Tip sutil 1 sola vez si está en Orca sin Slicing pipeline activo y sin slice aún
  const esSliceReal = !!(ctx.total_capas && ctx.total_capas > 0 && m.sliceP98 != null);
  const mostrarPipeTip = TIENE_PUENTE_ORCA && !state.pipeTipDismissed && ctx.pipeline_activo === false && !esSliceReal;
  const tipEl = document.getElementById("pipe-tip");
  tipEl.classList.toggle("hidden", !mostrarPipeTip);
  if (mostrarPipeTip) {
    document.getElementById("pipe-tip-txt").innerHTML = t("pipeTipHtml");
  }

  renderGuia();
  renderComunidad();
  renderImpresoraYColores(isLight);
  renderQuickChips();

  const fmt = v => v != null ? Number(v).toFixed(1) : "—";
  setStatusTxt(state.fuenteTxt || ctx.archivo_gcode || t("ready"));
  document.querySelectorAll(".js-impresora").forEach(e => e.textContent = ctx.impresora || (state.lang === "en" ? "Printer" : "Impresora"));
  const boqTxt = `${fmtBoquilla(ctx.boquilla_material)}${ctx.boquilla_diametro_mm ? " " + ctx.boquilla_diametro_mm + " mm" : ""}`;
  const extraSlice = ctx.total_capas ? ` · ${ctx.total_capas} ${t("chartLayers")}${ctx.filamento_estimado_g ? " · " + Number(ctx.filamento_estimado_g).toFixed(1) + " g" : ""}` : "";
  document.querySelectorAll(".js-subhw").forEach(e => e.textContent = `${boqTxt} · ${traducirTextoDinamico(ctx.material || "Material")}${extraSlice}`);
  document.querySelectorAll(".js-capa-tag").forEach(e => e.textContent = DATOS.capa_evaluacion === "CAPA_2_TELEMETRIA" ? t("capa2") : t("capa1"));
  document.querySelectorAll(".js-q").forEach(e => e.textContent = fmt(m.q));
  document.querySelectorAll(".js-s").forEach(e => e.textContent = fmt(m.s));
  document.querySelectorAll(".js-fail").forEach(e => e.textContent = fmt(m.falla));
  document.querySelectorAll(".js-h").forEach(e => e.textContent = state.alturaMm != null ? state.alturaMm.toFixed(1) + " mm" : "—");
  document.querySelectorAll(".js-bn-titulo").forEach(e => e.textContent = traducirTextoDinamico(bn.titulo || "—"));
  document.querySelectorAll(".js-bn-resumen").forEach(e => e.textContent = traducirTextoDinamico(bn.resumen || ""));

  // Mostrar todos los avisos de pre-vuelo si hay más de uno (R1.1..R1.8)
  const avisos = (DATOS.semaforo_prevuelo || {}).avisos || [];
  const extraAv = document.getElementById("extra-avisos");
  if (avisos.length > 1) {
    extraAv.classList.remove("hidden");
    extraAv.innerHTML = avisos.map(a =>
      `<span class="aviso-pill${a.severidad === "ROJO" ? " rojo" : ""}" title="${escHtml(traducirTextoDinamico(a.detalle))}">${escHtml(traducirTextoDinamico(a.titulo))}</span>`
    ).join("");
  } else {
    extraAv.classList.add("hidden");
    extraAv.innerHTML = "";
  }

  // Botón copiar (nunca destruye nodos del DOM)
  const valCopy = valorFlujoCopiar(m);
  const copyLbl = document.getElementById("copy-label");
  if (state.copiedMsg) {
    copyLbl.textContent = state.copiedMsg;
  } else if (valCopy != null) {
    copyLbl.textContent = `${t("copyPre")} ${fmt(valCopy)} ${t("copyPost")}`;
  } else {
    copyLbl.textContent = t("copyNone");
  }

  // Anillo central: tope medido > flujo pico P98 del slice > límite del perfil
  const ringVal = m.tope != null ? m.tope : (esSliceReal ? m.sliceP98 : m.pref);
  document.getElementById("ring-kicker").textContent = m.tope != null ? t("ringSafe") : (esSliceReal ? t("ringSlice") : (m.pref != null ? t("ringProfile") : t("ringPreflight")));
  document.querySelectorAll(".js-ring-val").forEach(e => e.textContent = fmt(ringVal));
  const escalaAnillo = Math.max(30, m.tope || 0, m.pref || 0, m.sliceP98 || 0);
  const outerVal = m.tope != null ? m.tope : (esSliceReal ? m.sliceP98 : 0);
  document.getElementById("ring-outer").setAttribute("stroke-dashoffset", (527.8 * (1 - Math.min(1, (outerVal || 0) / escalaAnillo))).toFixed(1));
  document.getElementById("ring-inner").setAttribute("stroke-dashoffset", (395.8 * (1 - Math.min(1, (m.pref || 0) / escalaAnillo))).toFixed(1));

  // Insignia de límite real del perfil vs demanda
  const pctUso = (esSliceReal && m.pref && m.pref > 0) ? Math.round((m.sliceP98 / m.pref) * 100) : null;
  const txtProf = m.estPref === "SOBRADO" ? `${t("profPrefix")} ${fmt(m.pref)} · ${t("profOver")}`
    : m.estPref === "AL_LIMITE" ? `${t("profPrefix")} ${fmt(m.pref)} · ${t("profEdge")}`
    : m.estPref === "EXCEDIDO" ? `${t("profPrefix")} ${fmt(m.pref)} · ${t("profExceed")}`
    : (m.pref != null ? `${t("profPrefix")} ${fmt(m.pref)} mm³/s${pctUso != null ? " (" + pctUso + "%)" : ""}` : t("noFlow"));
  document.querySelectorAll(".js-prof-badge").forEach(e => {
    e.textContent = txtProf;
    e.style.color = m.estPref === "SOBRADO" ? "var(--ok)" : (m.estPref === "EXCEDIDO" ? "var(--err)" : (m.estPref === "AL_LIMITE" ? "var(--warn)" : "var(--mut)"));
  });

  // Banner diagnóstico
  const dot = document.getElementById("diag-dot");
  const ban = document.getElementById("diag-banner");
  if (bn.severidad === "ROJO") {
    dot.textContent = "!"; dot.style.background = "var(--err)"; dot.style.color = "#fff"; ban.style.borderColor = "var(--err)";
  } else if (bn.severidad === "AMARILLO") {
    dot.textContent = "!"; dot.style.background = "var(--warn)"; dot.style.color = "#000"; ban.style.borderColor = "var(--warn)";
  } else if (bn.severidad === "OK") {
    dot.textContent = "✓"; dot.style.background = "var(--ok)"; dot.style.color = "#000"; ban.style.borderColor = "var(--ok)";
  } else {
    dot.textContent = "i"; dot.style.background = "var(--acc)"; dot.style.color = "var(--acc-txt)"; ban.style.borderColor = "var(--bdr)";
  }

  // Vernier slider
  const tieneVernier = pr.reconocida && pr.tipo === "FLUJO_MAXIMO" && pr.escalones_resumen && pr.escalones_resumen.length > 0;
  document.querySelectorAll(".js-vernier-row").forEach(e => e.classList.toggle("hidden", !tieneVernier));
  if (tieneVernier) {
    const zMax = Math.max(...pr.escalones_resumen.map(x => x.z_hasta || 0), 10);
    document.querySelectorAll(".js-sl").forEach(el => {
      el.max = zMax.toFixed(1);
      if (state.alturaMm != null) el.value = state.alturaMm;
    });
  }

  // 4 tarjetas de hardware (2×2): cuando no hay CSV, muestra el Plan G-code real claramente etiquetado (cero datos inventados)
  const calView = { ...(comps.calentador || {}) };
  if (calView.estado === "NO_EVALUABLE" && (aj.nozzle_temperature != null || aj.nozzle_temperature_initial_layer_actual != null)) {
    const tC = aj.nozzle_temperature ?? aj.nozzle_temperature_initial_layer_actual;
    const t1 = aj.nozzle_temperature_initial_layer_actual;
    calView.etiqueta = t("planGcodeTag");
    calView.valor = (t1 != null && tC != null && Math.round(t1) !== Math.round(tC))
      ? `${Math.round(t1)}→${Math.round(tC)} °C`
      : `${Math.round(tC)} °C`;
    calView.detalle = t("planHeaterDet");
  }
  const ritView = { ...(comps.ritmo || {}) };
  if (ritView.estado === "NO_EVALUABLE" && (ctx.duracion_planeada_s || ctx.total_capas)) {
    const dur = fmtDurShort(ctx.duracion_planeada_s);
    ritView.etiqueta = t("planGcodeTag");
    ritView.valor = dur || `${ctx.total_capas} ${t("chartLayers")}`;
    ritView.detalle = t("planRhythmDet");
  }

  const listaComps = [
    [t("compHeater"), "🔥", calView],
    [t("compNozzle"), "🔩", comps.boquilla || {}],
    [t("compRhythm"), "⏱", ritView],
    [t("compEnv"), "⚠", comps.entorno || {}],
  ];
  document.getElementById("hw-tiles").innerHTML = listaComps.map(([nom, ic, c]) => {
    const col = c.estado === "OK" ? "var(--ok)" : (c.estado === "ERROR" ? "var(--err)" : (c.estado === "AVISO" ? "var(--warn)" : "var(--acc2)"));
    const etq = escHtml(nom === t("compNozzle") ? fmtBoquilla(c.etiqueta) : traducirTextoDinamico(c.etiqueta));
    const valTxt = escHtml(traducirTextoDinamico(c.valor));
    const detTxt = escHtml(traducirTextoDinamico(c.detalle));
    return `<div class="hw-tile">
      <div class="hw-ic">${ic}</div>
      <div style="min-width:0;flex:1;">
        <div class="flex justify-between items-center gap-2">
          <span style="font-size:13.5px;color:var(--mut);font-weight:600;">${escHtml(nom)}</span>
          <span style="font-size:13px;font-weight:700;color:${col};white-space:nowrap;">${etq}</span>
        </div>
        <div class="mono" style="font-size:22px;font-weight:800;letter-spacing:-0.02em;margin-top:2px;">${valTxt}</div>
        <div style="font-size:13px;color:var(--mut);margin-top:3px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;" title="${detTxt}">${detTxt}</div>
      </div>
    </div>`;
  }).join("");

  // Gráfica: determinar modo activo
  const gTerm = DATOS.grafica_termica || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const tieneTerm = !!(gTerm.disponible && gTerm.puntos && gTerm.puntos.length >= 2);
  const tieneFlowPlan = !!(gFlow.disponible && gFlow.puntos && gFlow.puntos.length >= 2);

  const pills = document.getElementById("chart-mode-pills");
  pills.classList.toggle("hidden", !(tieneTerm && tieneFlowPlan));
  document.getElementById("cm-thermal").textContent = t("chartTabThermal");
  document.getElementById("cm-flow").textContent = t("chartTabFlow");

  let modoGraf = "empty";
  if (tieneTerm && (state.chartMode === "thermal" || state.chartMode === "auto")) modoGraf = "thermal";
  else if (tieneVernier) modoGraf = "steps";
  else if (tieneFlowPlan) modoGraf = "flow";
  else if (tieneTerm) modoGraf = "thermal";

  document.getElementById("cm-thermal").classList.toggle("active", modoGraf === "thermal");
  document.getElementById("cm-flow").classList.toggle("active", modoGraf === "flow");

  if (modoGraf === "thermal") {
    document.getElementById("chart-title").textContent = t("chartThermal");
    document.querySelectorAll(".js-chart-sub").forEach(e => e.textContent = `${t("chartObj")} ${gTerm.objetivo_c || "—"} °C · ${gTerm.puntos.length} ${t("chartLayers")}`);
  } else if (modoGraf === "steps") {
    document.getElementById("chart-title").textContent = t("chartFlowTest");
    document.querySelectorAll(".js-chart-sub").forEach(e => e.textContent = `${pr.num_escalones} ${t("chartSteps")} · ${pr.escalon_min} → ${pr.escalon_max} mm³/s`);
  } else if (modoGraf === "flow") {
    document.getElementById("chart-title").textContent = t("chartFlowPlan");
    const limTxt = gFlow.limite_perfil_mm3s != null ? ` · ${t("chartLimit")} ${fmt(gFlow.limite_perfil_mm3s)}` : "";
    const pkTxt = gFlow.pico_max_mm3s != null ? ` · ${t("chartPeak")} ${fmt(gFlow.pico_max_mm3s)}` : "";
    document.querySelectorAll(".js-chart-sub").forEach(e => e.textContent = `P98 ${fmt(gFlow.pico_p98_mm3s)}${pkTxt}${limTxt} · ${gFlow.puntos.length} ${t("chartLayers")}`);
  } else {
    document.getElementById("chart-title").textContent = t("chartLive");
    document.querySelectorAll(".js-chart-sub").forEach(e => e.textContent = t("chartSubNoCsv"));
  }

  // Pie de límites con escape XSS estricto
  const limHtml = (DATOS.limites || []).map(l => `<div>• ${escHtml(traducirTextoDinamico(l))}</div>`).join("") +
    `<div class="mono" style="margin-top:5px;opacity:0.75;">${escHtml(t("rulesLbl"))}: ${escHtml((DATOS.reglas_disparadas || []).join(", "))} · ${escHtml(t("sessionLbl"))}: ${escHtml(ctx.session_id || t("noCsv"))} · SHA-256: ${escHtml(ctx.sha256_16 || "—")}</div>`;
  document.getElementById("limits-content").innerHTML = limHtml;

  requestAnimationFrame(() => drawChart(m, modoGraf));
}

function drawChart(m, modoGraf) {
  const cv = document.getElementById("cv-main");
  if (!cv) return;
  const r = cv.getBoundingClientRect();
  if (r.width < 20 || r.height < 20) return;
  const dpr = window.devicePixelRatio || 1;
  cv.width = Math.floor(r.width * dpr);
  cv.height = Math.floor(r.height * dpr);
  const c = cv.getContext("2d");
  c.scale(dpr, dpr);
  const w = r.width, h = r.height;
  c.clearRect(0, 0, w, h);

  const cs = getComputedStyle(document.getElementById("app-shell"));
  const colLine = cs.getPropertyValue("--acc2").trim() || "#64d2ff";
  const colOk = cs.getPropertyValue("--ok").trim() || "#30d158";
  const colErr = cs.getPropertyValue("--err").trim() || "#ff453a";
  const colGrid = cs.getPropertyValue("--grid").trim() || "rgba(255,255,255,0.1)";
  const colTxt = cs.getPropertyValue("--mut").trim() || "rgba(255,255,255,0.6)";

  if (modoGraf === "thermal") {
    const g = DATOS.grafica_termica || {};
    const pts = g.puntos || [];
    const pad = { l: 42, r: 16, t: 12, b: 22 }, pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const temps = pts.map(p => p.boq_real_c).filter(v => v != null);
    const obj = g.objetivo_c || temps[0];
    const minT = Math.floor(Math.min(...temps, obj) - 3);
    const maxT = Math.ceil(Math.max(...temps, obj) + 2);
    const xOf = i => pad.l + (i / (pts.length - 1)) * pw;
    const yOf = tVal => pad.t + (1 - (tVal - minT) / Math.max(1, maxT - minT)) * ph;

    c.strokeStyle = colGrid; c.lineWidth = 1;
    [minT + 1, Math.round((minT + maxT) / 2), obj].forEach(tv => {
      const y = yOf(tv);
      c.beginPath(); c.moveTo(pad.l, y); c.lineTo(w - pad.r, y); c.stroke();
      c.fillStyle = colTxt; c.font = "13px ui-monospace, monospace"; c.textAlign = "right";
      c.fillText(tv + "°", pad.l - 6, y + 4);
    });

    c.setLineDash([4, 4]); c.strokeStyle = colTxt; c.globalAlpha = 0.55;
    c.beginPath(); c.moveTo(pad.l, yOf(obj)); c.lineTo(w - pad.r, yOf(obj)); c.stroke();
    c.setLineDash([]); c.globalAlpha = 1;

    const isErr = (DATOS.componentes.calentador || {}).estado === "ERROR";
    c.strokeStyle = isErr ? colErr : colLine; c.lineWidth = 2.5; c.beginPath();
    pts.forEach((p, i) => {
      const x = xOf(i), y = yOf(p.boq_real_c);
      if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
    });
    c.stroke();

    c.fillStyle = colTxt; c.font = "13px ui-monospace, monospace"; c.textAlign = "left";
    c.fillText(t("chartLayerPrefix") + pts[0].capa, pad.l, h - 4);
    c.textAlign = "right";
    c.fillText(t("chartLayerPrefix") + pts[pts.length - 1].capa, w - pad.r, h - 4);
    return;
  }

  if (modoGraf === "steps") {
    const esc = (DATOS.prueba || {}).escalones_resumen || [];
    const pad = { l: 42, r: 16, t: 16, b: 26 }, pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const maxV = Math.max(...esc.map(e => e.valor || 0), 1);
    const bw = Math.max(2, pw / esc.length - 1.5);
    esc.forEach((e, i) => {
      const x = pad.l + (i / esc.length) * pw;
      const bh = ((e.valor || 0) / maxV) * ph;
      const fallado = state.alturaMm != null && e.z_hasta != null && e.z_hasta >= state.alturaMm;
      c.fillStyle = fallado ? colErr : colLine;
      c.globalAlpha = fallado ? 0.35 : 0.88;
      c.fillRect(x, pad.t + ph - bh, bw, bh);
    });
    c.globalAlpha = 1;
    c.fillStyle = colTxt; c.font = "13px ui-monospace, monospace"; c.textAlign = "left";
    c.fillText((esc[0].valor || "") + " mm³/s", pad.l, h - 4);
    c.textAlign = "right";
    c.fillText((esc[esc.length - 1].valor || "") + " mm³/s", w - pad.r, h - 4);
    return;
  }

  if (modoGraf === "flow") {
    const g = DATOS.grafica_flujo_capas || {};
    const pts = g.puntos || [];
    const pad = { l: 46, r: 16, t: 18, b: 26 }, pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    const lim = g.limite_perfil_mm3s || 0;
    const vals = pts.map(p => p.flujo_mm3s || 0);
    const maxF = Math.max(...vals, lim * 1.08, 10);
    const xOf = i => pad.l + (i / Math.max(1, pts.length - 1)) * pw;
    const yOf = fVal => pad.t + (1 - Math.max(0, fVal) / maxF) * ph;

    c.strokeStyle = colGrid; c.lineWidth = 1;
    [0, Math.round(maxF / 2), Math.round(maxF)].forEach(v => {
      const y = yOf(v);
      c.beginPath(); c.moveTo(pad.l, y); c.lineTo(w - pad.r, y); c.stroke();
      c.fillStyle = colTxt; c.font = "13px ui-monospace, monospace"; c.textAlign = "right";
      c.fillText(v + "", pad.l - 6, y + 4);
    });

    c.beginPath();
    pts.forEach((p, i) => {
      const x = xOf(i), y = yOf(p.flujo_mm3s);
      if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
    });
    c.lineTo(xOf(pts.length - 1), pad.t + ph);
    c.lineTo(xOf(0), pad.t + ph);
    c.closePath();
    c.fillStyle = colLine;
    c.globalAlpha = 0.16;
    c.fill();
    c.globalAlpha = 1;

    c.strokeStyle = colLine; c.lineWidth = 2.4; c.beginPath();
    pts.forEach((p, i) => {
      const x = xOf(i), y = yOf(p.flujo_mm3s);
      if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
    });
    c.stroke();

    if (lim > 0) {
      const yLim = yOf(lim);
      c.setLineDash([5, 4]); c.strokeStyle = colOk; c.lineWidth = 1.8; c.globalAlpha = 0.88;
      c.beginPath(); c.moveTo(pad.l, yLim); c.lineTo(w - pad.r, yLim); c.stroke();
      c.setLineDash([]); c.globalAlpha = 1;
      c.fillStyle = colOk; c.font = "bold 13px ui-monospace, monospace"; c.textAlign = "right";
      c.fillText(`${t("chartLimit")}: ${Number(lim).toFixed(1)} mm³/s`, w - pad.r, Math.max(pad.t + 12, yLim - 5));
    }

    c.fillStyle = colTxt; c.font = "13px ui-monospace, monospace"; c.textAlign = "left";
    c.fillText(t("chartLayerPrefix") + pts[0].capa, pad.l, h - 4);
    c.textAlign = "right";
    c.fillText(t("chartLayerPrefix") + pts[pts.length - 1].capa, w - pad.r, h - 4);
    return;
  }

  c.fillStyle = colTxt; c.font = "15px system-ui, sans-serif"; c.textAlign = "center";
  c.fillText(t("chartEmpty"), w / 2, h / 2);
}

window.addEventListener("resize", render);
window.addEventListener("beforeprint", construirHojaPdf);
render();
iniciarPuenteOrca();
</script>
</body>
</html>
"""
