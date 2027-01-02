"""Generador HTML del Panel Rápido acoplable (`UiDockPanel` · 296 px) — Replix Check v0.4.0.

Nivel 1 minimalista pero sustancioso pensado para vivir acoplado a la derecha
junto al visor 3D de OrcaSlicer (`Preparar` / `Previsualización`) mediante
`orca.host.ui.create_dock_panel`:
- Se actualiza automáticamente al laminar (push desde `SlicingJobComplete` + respaldo `dock_sync`).
- Antes de laminar (`Perfil`): muestra escáner pre-vuelo activo, métricas reales 2x2 del perfil
  (impresora, boquilla, capa, techo de flujo, temperaturas, colores de filamento) y qué revisa
  dentro de Detalles, además de carga directa de `.gcode` en memoria.
- Después de laminar (`LISTO`/`AVISO`/`REVISAR`): mini-dibujo SVG protagonista + máximo 2 hallazgos
  + rejilla 2x2 de datos reales del G-code + cinta de invitación a Nivel 2 (`Altura Z` y `Ver detalles →`).
- 100 % offline, biblioteca estándar, cero URLs externas, cero emojis crudos, `Low risk`.
"""

from __future__ import annotations

import json
import re
from typing import Any

from replix_check.diagnostico_cuello import construir_resumen_tarjetita


def _dock_json_seguro(datos: dict[str, Any]) -> str:
    crudo = json.dumps(datos, ensure_ascii=False)
    return (
        crudo.replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def generar_html_dock(
    resultado: dict[str, Any],
    tema_inicial: str = "dark",
    idioma_inicial: str = "es",
) -> str:
    """Genera el HTML autocontenido del panel acoplado de ~296 px."""
    modo = "light" if str(tema_inicial).lower().endswith("light") else "dark"
    lang = "en" if str(idioma_inicial).lower().startswith("en") else "es"
    paquete = dict(resultado or {})
    if "resumen_tarjetita" not in paquete:
        paquete["resumen_tarjetita"] = construir_resumen_tarjetita(paquete)
    datos_json = _dock_json_seguro(paquete)
    mapa_sub = {
        "__DOCK_DATOS__": datos_json,
        "__DOCK_MODO__": modo,
        "__DOCK_LANG__": lang,
    }
    return re.sub(
        r"__DOCK_DATOS__|__DOCK_MODO__|__DOCK_LANG__",
        lambda m: mapa_sub[m.group(0)],
        _PLANTILLA_DOCK_HTML,
    )


_PLANTILLA_DOCK_HTML = r"""<!DOCTYPE html>
<html lang="es-MX" data-theme="__DOCK_MODO__">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Replix Check v0.4.1</title>
<style>
:root {
  --bg: #171A1F;
  --panel: #1F2227;
  --panel-alt: #262A31;
  --plot-bg: #15181C;
  --border: #333942;
  --border-strong: #454E5A;
  --text: #F2F5F9;
  --text-2: #B4BFCB;
  --text-3: #83909F;
  --accent: #70CEFB;
  --accent-bg: rgba(112, 206, 251, 0.13);
  --accent-border: rgba(112, 206, 251, 0.36);
  --brand-green: #10B981;
  --ok: #53D39B;
  --ok-bg: rgba(83, 211, 155, 0.13);
  --ok-border: rgba(83, 211, 155, 0.35);
  --warn: #EDBE72;
  --warn-bg: rgba(237, 190, 114, 0.13);
  --warn-border: rgba(237, 190, 114, 0.36);
  --danger: #FF8C61;
  --danger-bg: rgba(255, 140, 97, 0.14);
  --danger-border: rgba(255, 140, 97, 0.44);
}
html[data-theme="light"] {
  --bg: #F4F5F7;
  --panel: #FFFFFF;
  --panel-alt: #F4F6F8;
  --plot-bg: #F7FAFC;
  --border: #D9E0E7;
  --border-strong: #C2CCD6;
  --text: #18202A;
  --text-2: #4D5B6A;
  --text-3: #647382;
  --accent: #0077A8;
  --accent-bg: rgba(0, 119, 168, 0.10);
  --accent-border: rgba(0, 119, 168, 0.32);
  --ok: #087B4D;
  --ok-bg: rgba(8, 123, 77, 0.10);
  --ok-border: rgba(8, 123, 77, 0.30);
  --warn: #9A5F00;
  --warn-bg: rgba(154, 95, 0, 0.10);
  --warn-border: rgba(154, 95, 0, 0.30);
  --danger: #C23B1A;
  --danger-bg: rgba(194, 59, 26, 0.09);
  --danger-border: rgba(194, 59, 26, 0.34);
}
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 100%;
  min-height: 100%;
  overflow-x: hidden;
  background: var(--panel);
  color: var(--text);
  font-family: "Segoe UI", system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
  font-size: 12.5px;
  line-height: 1.3;
  font-variant-numeric: tabular-nums;
  -webkit-font-smoothing: antialiased;
}
.dock-wrap {
  width: 100%;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.dock-head {
  padding: 9px 11px;
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 5px;
}
.dock-brand {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.dock-name {
  font-size: 13px;
  font-weight: 700;
  letter-spacing: -0.01em;
  white-space: nowrap;
}
.dock-name span { color: var(--accent); }
.dock-ver {
  font-size: 10.5px;
  font-weight: 600;
  color: var(--text-3);
}
.head-right {
  display: flex;
  align-items: center;
  gap: 4px;
}
.pill {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}
.pill.danger { background: var(--danger-bg); border: 1px solid var(--danger-border); color: var(--danger); }
.pill.warn { background: var(--warn-bg); border: 1px solid var(--warn-border); color: var(--warn); }
.pill.ok { background: var(--ok-bg); border: 1px solid var(--ok-border); color: var(--ok); }
.pill.info { background: var(--accent-bg); border: 1px solid var(--accent-border); color: var(--accent); }
.mini-btn {
  width: 23px;
  height: 23px;
  border-radius: 5px;
  border: 1px solid var(--border);
  background: var(--panel-alt);
  color: var(--text-2);
  font-size: 10.5px;
  font-weight: 700;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.mini-btn:hover { border-color: var(--border-strong); color: var(--text); }
.dock-diff {
  margin: 8px 11px 0;
  padding: 4px 8px;
  border-radius: 6px;
  background: var(--ok-bg);
  border: 1px solid var(--ok-border);
  color: var(--ok);
  font-size: 11px;
  font-weight: 700;
}
.dock-notice {
  margin: 6px 11px 0;
  padding: 5px 8px;
  border-radius: 6px;
  background: var(--warn-bg);
  border: 1px solid var(--warn-border);
  color: var(--warn);
  font-size: 11px;
  line-height: 1.28;
}
.dock-viz {
  margin: 7px 11px 0;
  background: var(--plot-bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 6px 8px 5px;
}
.dock-viz > svg { width: 100%; height: auto; display: block; }
.viz-hero-row {
  display: flex;
  align-items: center;
  gap: 9px;
}
.dock-viz .viz-hero-svg { width: 46px; height: 42px; display: block; flex-shrink: 0; }
.viz-hero-txt { min-width: 0; flex: 1; }
.viz-hero-t1 {
  font-size: 12px;
  font-weight: 700;
  color: var(--text);
  display: flex;
  align-items: center;
  gap: 6px;
}
.live-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ok);
  box-shadow: 0 0 0 3px var(--ok-bg);
  flex-shrink: 0;
}
.live-dot.busy { background: var(--accent); box-shadow: 0 0 0 3px var(--accent-bg); }
.viz-hero-t2 { font-size: 11px; color: var(--text-2); margin-top: 2px; line-height: 1.3; }
.dock-list {
  padding: 6px 11px 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.dock-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 8px;
  border-radius: 7px;
  background: var(--panel-alt);
  border: 1px solid var(--border);
}
.dock-item.danger { border-left: 3px solid var(--danger); }
.dock-item.warn { border-left: 3px solid var(--warn); }
.dock-item.ok { border-left: 3px solid var(--ok); }
.dock-item.info { border-left: 3px solid var(--accent); }
.dock-ico {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.dock-ico svg { width: 14px; height: 14px; stroke: currentColor; }
.dock-ico.danger { background: var(--danger-bg); color: var(--danger); }
.dock-ico.warn { background: var(--warn-bg); color: var(--warn); }
.dock-ico.ok { background: var(--ok-bg); color: var(--ok); }
.dock-ico.accent { background: var(--accent-bg); color: var(--accent); }
.dock-txt { min-width: 0; flex: 1; }
.dock-t1 { font-size: 12px; font-weight: 700; color: var(--text); line-height: 1.22; }
.dock-t2 { font-size: 11px; color: var(--text-2); margin-top: 2px; line-height: 1.24; }
.swatches {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  margin-top: 4px;
  flex-wrap: wrap;
}
.swatch {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  border: 1px solid rgba(255,255,255,0.28);
  display: inline-block;
}
.dock-grid {
  margin: 6px 11px 0;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 5px;
}
.m-cell {
  background: var(--plot-bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 4px 7px;
  min-width: 0;
}
.m-lbl {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--text-3);
}
.m-val {
  font-size: 12px;
  font-weight: 700;
  color: var(--text);
  margin-top: 1px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.m-val.ok { color: var(--ok); }
.m-val.warn { color: var(--warn); }
.m-val.danger { color: var(--danger); }
.dock-caps {
  margin: 6px 11px 0;
  padding: 6px 8px;
  border-radius: 7px;
  background: var(--panel-alt);
  border: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.caps-hd {
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--accent);
}
.cap-row {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 11px;
  color: var(--text-2);
  line-height: 1.25;
}
.cap-row strong { color: var(--text); font-weight: 650; }
.cap-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--accent);
  flex-shrink: 0;
}
.dock-teaser {
  margin: 6px 11px 0;
  padding: 5px 8px;
  border-radius: 6px;
  background: var(--accent-bg);
  border: 1px solid var(--accent-border);
  color: var(--text-2);
  font-size: 11px;
  line-height: 1.28;
}
.dock-teaser strong { color: var(--text); }
.dock-extra {
  padding: 5px 11px 0;
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  color: var(--text-3);
}
.dock-foot {
  padding: 7px 11px 8px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.dock-btns {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 6px;
}
.dock-btns-3 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px;
}
.btn-z {
  height: 31px;
  padding: 0 9px;
  border-radius: 6px;
  border: 1px solid var(--border-strong);
  background: var(--panel-alt);
  color: var(--text);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  white-space: nowrap;
}
.btn-z:hover { border-color: var(--accent); color: var(--accent); }
.btn-z svg { width: 12px; height: 12px; stroke: currentColor; }
.btn-main {
  height: 32px;
  width: 100%;
  border-radius: 6px;
  border: none;
  background: var(--accent);
  color: #08131A;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
}
html[data-theme="light"] .btn-main { color: #FFFFFF; }
.btn-main:hover { filter: brightness(1.06); }
.btn-main.subtle {
  background: var(--accent-bg);
  color: var(--accent);
  border: 1px solid var(--accent-border);
}
.btn-main.subtle:hover { background: var(--accent); color: #08131A; }
html[data-theme="light"] .btn-main.subtle:hover { color: #FFFFFF; }
.dock-subfoot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 10.5px;
  color: var(--text-3);
}
.hidden-file { display: none; }
</style>
</head>
<body>
<div id="dock-root" class="dock-wrap"></div>
<input id="dock-file-gcode" class="hidden-file" type="file" accept=".gcode,.gco,.g,.gz" onchange="dockOnGcodeFile(this)" />
<script>
let DOCK_DATOS = __DOCK_DATOS__;
let DOCK_VERSION = 0;
let DOCK_LAMINANDO = false;
let DOCK_AVISO = "";
const DOCK_MAX_UPLOAD_BYTES = 25 * 1024 * 1024;
const dockState = {
  modo: "__DOCK_MODO__",
  lang: "__DOCK_LANG__",
};

const DOCK_LOGO_SVG = `<svg width="20" height="20" viewBox="0 0 120 120" fill="none" aria-hidden="true">
  <rect x="6" y="4" width="12" height="106" rx="2.5" fill="var(--text)"/>
  <path d="M 22 4 H 70 C 90 4 102 15 102 33 C 102 51 90 62 70 62 H 22 Z M 35 16 V 50 H 67 C 81 50 88 44 88 33 C 88 22 81 16 67 16 Z" fill="var(--text)"/>
  <rect x="52" y="18" width="29" height="28" rx="4" fill="#70CEFB"/>
  <path d="M 22 70 H 50 L 72 110 H 55 L 36 77 H 22 Z" fill="var(--text)"/>
  <circle cx="94" cy="94" r="21" fill="#10B981" stroke="var(--panel)" stroke-width="5"/>
  <path d="M 84 94.5 L 91.5 102 L 105.5 86.5" stroke="#FFFFFF" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>`;

const DOCK_IC = {
  collision: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 2l4 4-4 4"/><path d="M3 11v-1a4 4 0 0 1 4-4h14"/><path d="M7 22l-4-4 4-4"/><path d="M21 13v1a4 4 0 0 1-4 4H3"/></svg>`,
  fan: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 12c0-3 2.5-5 5-5 2.2 0 4 1.8 4 4 0 2.5-2 4.5-5 4.5H12"/><path d="M12 12c0 3-2.5 5-5 5-2.2 0-4-1.8-4-4 0-2.5 2-4.5 5-4.5h4"/><circle cx="12" cy="12" r="1.5"/></svg>`,
  nozzle: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 3h10v6l-3 5v4l-2 3-2-3v-4l-3-5V3z"/></svg>`,
  temp: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/></svg>`,
  flow: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a9 9 0 1 0 9 9"/><path d="M12 12l6-4"/></svg>`,
  layers: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>`,
  ok: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8.5 12.2l2.3 2.3 4.8-5"/></svg>`,
  warn: `<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
};

function dockEsc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function dockPost(msg) {
  try {
    if (window.orca && typeof window.orca.postMessage === "function") {
      window.orca.postMessage(msg);
    }
  } catch (e) {}
}

function dockToggleLang() {
  dockState.lang = dockState.lang === "en" ? "es" : "en";
  renderDock();
}

function dockToggleTema() {
  dockState.modo = dockState.modo === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", dockState.modo);
  renderDock();
}

function dockAbrirDetalles(foco) {
  dockPost({ cmd: "ver_detalles", foco: foco || "" });
}

function dockAbrirGcode() {
  const inp = document.getElementById("dock-file-gcode");
  if (inp) { inp.value = ""; inp.click(); }
}

function dockOnGcodeFile(inp) {
  const f = inp && inp.files && inp.files[0];
  if (!f) return;
  if (f.size > DOCK_MAX_UPLOAD_BYTES) {
    DOCK_AVISO = dockState.lang === "en" ? "G-code file exceeds 25 MB limit." : "El archivo G-code supera el límite de 25 MB.";
    renderDock();
    return;
  }
  DOCK_AVISO = "";
  const rd = new FileReader();
  rd.onload = () => {
    const res = String(rd.result || "");
    const idx = res.indexOf(",");
    const b64 = idx >= 0 ? res.slice(idx + 1) : res;
    dockPost({ cmd: "cargar_gcode", nombre: f.name, b64 });
  };
  rd.readAsDataURL(f);
}

function fmtDurCorto(seg) {
  const s = Number(seg || 0);
  if (!isFinite(s) || s <= 0) return "—";
  const totMin = Math.floor(s / 60);
  const h = Math.floor(totMin / 60);
  const m = totMin % 60;
  return h > 0 ? `${h}h ${m}m` : `${Math.max(1, m)}m`;
}

function fmtBoquillaCorta(mat, isEn) {
  const low = String(mat || "").toLowerCase();
  if (!low || low.includes("no declar")) return isEn ? "Not set" : "Sin tipo";
  if (low.includes("endurec") || low.includes("hardened")) return isEn ? "Hardened" : "Endurecido";
  if (low.includes("laton") || low.includes("latón") || low.includes("brass")) return isEn ? "Brass" : "Latón";
  if (low.includes("inox") || low.includes("stainless")) return isEn ? "Stainless" : "Inox";
  return String(mat).slice(0, 14);
}

function renderDockViz(tarj, geom, ctx) {
  const isEn = dockState.lang === "en";
  const tipo = tarj.dibujo_tipo || "listo";
  const met = tarj.metricas || {};
  const est = tarj.estado || "LISTO";

  if (tipo === "choque") {
    const holg = met.holgura_mm != null ? `${Number(met.holgura_mm).toFixed(2)} mm` : "—";
    const cruces = (geom && geom.cruces) || [];
    const c0 = cruces[0] || {};
    const zEfC = (c0.z_pieza_sobre != null && c0.holgura_mm != null)
      ? (Number(c0.z_pieza_sobre) + Number(c0.holgura_mm))
      : ((c0.z0 != null && c0.z1 != null) ? Math.min(Number(c0.z0), Number(c0.z1)) : (c0.z0 != null ? Number(c0.z0) : (c0.z1 != null ? Number(c0.z1) : null)));
    const zTxt = zEfC != null ? `Z ${zEfC.toFixed(1)} mm` : (isEn ? "By object" : "Por objeto");
    const badgeCh = holg !== "—" ? `${zTxt} · ${holg}` : zTxt;
    return `<div class="dock-viz"><svg viewBox="0 0 264 76" aria-hidden="true">
      <line x1="12" y1="68" x2="252" y2="68" stroke="var(--border-strong)" stroke-width="1.5"/>
      <rect x="30" y="20" width="66" height="48" rx="2.5" fill="var(--panel-alt)" stroke="var(--text-3)" stroke-width="1.4"/>
      <text x="63" y="47" text-anchor="middle" fill="var(--text-2)" font-size="9.5" font-weight="600">${isEn ? "Part 1" : "Pieza 1"}</text>
      <rect x="162" y="28" width="66" height="40" rx="2.5" fill="rgba(112,206,251,0.14)" stroke="var(--accent)" stroke-width="1.4"/>
      <text x="195" y="51" text-anchor="middle" fill="var(--accent)" font-size="9.5" font-weight="600">${isEn ? "Part 2" : "Pieza 2"}</text>
      <rect x="54" y="20" width="42" height="9" fill="var(--danger-bg)" stroke="var(--danger)" stroke-width="1.1"/>
      <line x1="58" y1="28" x2="164" y2="28" stroke="var(--danger)" stroke-width="2.2" stroke-dasharray="4 3"/>
      <path d="M53 10 H63 V18 L58 25 L53 18 Z" fill="var(--danger)"/>
      <rect x="96" y="4" width="122" height="17" rx="4" fill="var(--danger-bg)" stroke="var(--danger)" stroke-width="1"/>
      <text x="157" y="15.5" text-anchor="middle" fill="var(--danger)" font-size="9.5" font-weight="700">${dockEsc(badgeCh)}</text>
    </svg></div>`;
  }

  if (tipo === "ventilador") {
    const fVal = ctx.fan_max_pct != null ? `${Math.round(Number(ctx.fan_max_pct))}%` : "—";
    const mat = ctx.familia_material || ctx.material || "—";
    return `<div class="dock-viz"><svg viewBox="0 0 264 76" aria-hidden="true">
      <line x1="12" y1="68" x2="252" y2="68" stroke="var(--border-strong)" stroke-width="1.5"/>
      <path d="M40 68 L48 22 L120 22 L128 68 Z" fill="var(--panel-alt)" stroke="var(--text-3)" stroke-width="1.4"/>
      <path d="M36 62 Q43 52 50 56" fill="none" stroke="var(--warn)" stroke-width="2.2" stroke-linecap="round"/>
      <text x="84" y="48" text-anchor="middle" fill="var(--text-2)" font-size="9.5" font-weight="600">${dockEsc(mat)}</text>
      <path d="M150 28 C166 28, 174 20, 192 20" fill="none" stroke="var(--warn)" stroke-width="2" stroke-dasharray="4 3"/>
      <path d="M150 40 C166 40, 174 36, 194 36" fill="none" stroke="var(--warn)" stroke-width="2"/>
      <path d="M150 52 C166 52, 174 54, 190 54" fill="none" stroke="var(--warn)" stroke-width="2" stroke-dasharray="4 3"/>
      <rect x="200" y="21" width="52" height="32" rx="6" fill="var(--warn-bg)" stroke="var(--warn)"/>
      <text x="226" y="36" text-anchor="middle" fill="var(--warn)" font-size="11" font-weight="700">${dockEsc(fVal)}</text>
      <text x="226" y="47" text-anchor="middle" fill="var(--text-3)" font-size="8">FAN</text>
    </svg></div>`;
  }

  if (tipo === "temperatura") {
    const tNoz = met.boquilla_temp_c != null ? `${Math.round(Number(met.boquilla_temp_c))}°C` : "—";
    const tBed = met.cama_temp_c != null ? `${Math.round(Number(met.cama_temp_c))}°C` : "—";
    const colT = est === "REVISAR" ? "var(--danger)" : "var(--warn)";
    const bgT = est === "REVISAR" ? "var(--danger-bg)" : "var(--warn-bg)";
    return `<div class="dock-viz"><svg viewBox="0 0 264 76" aria-hidden="true">
      <rect x="16" y="14" width="110" height="48" rx="6" fill="${bgT}" stroke="${colT}" stroke-width="1.2"/>
      <text x="71" y="33" text-anchor="middle" fill="var(--text-3)" font-size="8.5">${isEn ? "NOZZLE" : "BOQUILLA"}</text>
      <text x="71" y="51" text-anchor="middle" fill="${colT}" font-size="15" font-weight="700">${dockEsc(tNoz)}</text>
      <rect x="138" y="14" width="110" height="48" rx="6" fill="var(--panel-alt)" stroke="var(--border-strong)" stroke-width="1.2"/>
      <text x="193" y="33" text-anchor="middle" fill="var(--text-3)" font-size="8.5">${isEn ? "BED" : "CAMA"}</text>
      <text x="193" y="51" text-anchor="middle" fill="var(--text)" font-size="15" font-weight="700">${dockEsc(tBed)}</text>
    </svg></div>`;
  }

  if (tipo === "perfil") {
    const busy = DOCK_LAMINANDO;
    const autoOn = Boolean(met.pipeline_activo);
    const t1 = busy
      ? (isEn ? "Slicing plate..." : "Laminando placa...")
      : (autoOn
          ? (isEn ? "Pre-flight ready on export/print" : "Listo al exportar o enviar")
          : (isEn ? "Ready to check your G-code" : "Listo para revisar tu G-code"));
    const t2 = busy
      ? (isEn ? "Export/send or open .gcode after slicing." : "Exporta/envía o abre tu .gcode al terminar.")
      : (autoOn
          ? (isEn ? "Runs on export/send via Slicing pipeline, or open a .gcode." : "Se actualiza al exportar o enviar (Slicing pipeline), o abre un .gcode.")
          : (isEn ? "Enable Slicing pipeline (export/send) or open a .gcode now." : "Activa Slicing pipeline (exportar/enviar) o abre un .gcode."));
    return `<div class="dock-viz">
      <div class="viz-hero-row">
        <svg class="viz-hero-svg" viewBox="0 0 56 52" aria-hidden="true">
          <rect x="6" y="43" width="44" height="4" rx="2" fill="var(--border-strong)"/>
          <path d="M16 43 L20 26 H36 L40 43 Z" fill="var(--accent-bg)" stroke="var(--accent)" stroke-width="1.4"/>
          <line x1="18" y1="35" x2="38" y2="35" stroke="var(--accent)" stroke-width="1.2" stroke-dasharray="3 2"/>
          <path d="M23 5 H33 V13 L28 20 L23 13 Z" fill="${busy ? "var(--warn)" : "var(--accent)"}"/>
          <circle cx="43" cy="14" r="7" fill="var(--ok-bg)" stroke="var(--ok)" stroke-width="1.3"/>
          <path d="M40 14 L42.2 16.2 L46.2 11.8" fill="none" stroke="var(--ok)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div class="viz-hero-txt">
          <div class="viz-hero-t1"><span class="live-dot${busy ? " busy" : ""}"></span>${dockEsc(t1)}</div>
          <div class="viz-hero-t2">${dockEsc(t2)}</div>
        </div>
      </div>
    </div>`;
  }

  // Arco de flujo real (sin datos inventados: si falta pico o límite comparable, muestra resumen numérico honesto)
  const pico = met.pico_mm3s != null ? Number(met.pico_mm3s) : null;
  const lim = (met.limite_comparable !== false && met.limite_mm3s != null && Number(met.limite_mm3s) > 0) ? Number(met.limite_mm3s) : null;
  const subCap = met.capas ? `${met.capas} ${isEn ? "layers" : "capas"}` : "—";
  const subZ = met.z_max_mm != null ? `${Number(met.z_max_mm).toFixed(1)} mm` : "—";
  if (pico == null || lim == null) {
    return `<div class="dock-viz"><svg viewBox="0 0 264 64" aria-hidden="true">
      <text x="16" y="24" fill="var(--text-3)" font-size="9">${isEn ? "OBSERVED PEAK FLOW" : "PICO DE FLUJO OBSERVADO"}</text>
      <text x="16" y="47" fill="var(--text)" font-size="16" font-weight="700">${pico != null ? `${pico.toFixed(1)} mm³/s` : "—"}</text>
      <text x="168" y="28" fill="var(--text)" font-size="11.5" font-weight="700">${dockEsc(subCap)}</text>
      <text x="168" y="43" fill="var(--text-3)" font-size="9.5">${dockEsc(subZ)}</text>
      <text x="168" y="56" fill="var(--text-3)" font-size="8.5">${isEn ? "No comparable cap" : "Sin tope comparable"}</text>
    </svg></div>`;
  }
  const ratioRaw = pico / lim;
  const ratio = Math.min(1, Math.max(0.05, ratioRaw));
  const arcCol = ratioRaw > 1.0 ? "var(--danger)" : (ratioRaw >= 0.85 ? "var(--warn)" : "var(--ok)");
  const r = 46, cx = 86, cy = 62;
  const ang = Math.PI * (1 - ratio);
  const ex = cx + r * Math.cos(ang);
  const ey = cy - r * Math.sin(ang);
  const pctTxt = `${Math.round(ratioRaw * 100)}%`;
  const mgn = met.margen_pct != null ? `${met.margen_pct >= 0 ? "+" : ""}${Math.round(Number(met.margen_pct))}%` : pctTxt;
  const mgnLbl = met.margen_pct != null ? (isEn ? "Margin" : "Margen") : (isEn ? "Of limit" : "Del límite");
  return `<div class="dock-viz"><svg viewBox="0 0 264 76" aria-hidden="true">
    <path d="M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}" fill="none" stroke="var(--border)" stroke-width="8.5" stroke-linecap="round"/>
    <path d="M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${ex.toFixed(1)} ${ey.toFixed(1)}" fill="none" stroke="${arcCol}" stroke-width="8.5" stroke-linecap="round"/>
    <text x="${cx}" y="50" text-anchor="middle" fill="var(--text)" font-size="16" font-weight="700">${pico.toFixed(1)}</text>
    <text x="${cx}" y="63" text-anchor="middle" fill="var(--text-3)" font-size="9">${`${isEn ? "of" : "de"} ${lim.toFixed(1)} mm³/s`}</text>
    <text x="168" y="27" fill="${arcCol}" font-size="15.5" font-weight="700">${dockEsc(mgn)}</text>
    <text x="168" y="39" fill="var(--text-3)" font-size="9">${dockEsc(mgnLbl)}</text>
    <text x="168" y="56" fill="var(--text)" font-size="11.5" font-weight="700">${dockEsc(subCap)}</text>
    <text x="168" y="67" fill="var(--text-3)" font-size="9">${dockEsc(subZ)}</text>
  </svg></div>`;
}

function renderDockMetricsGrid(tarj, ctx, isEn) {
  const met = tarj.metricas || {};
  const est = tarj.estado || "LISTO";
  const bDiam = met.boquilla_diametro_mm != null ? `${Number(met.boquilla_diametro_mm).toFixed(1)} mm` : "—";
  const bTipo = fmtBoquillaCorta(met.boquilla_material, isEn);
  const capaTxt = met.altura_capa_mm != null ? `${Number(met.altura_capa_mm).toFixed(2)} mm` : "—";
  const limComp = (met.limite_comparable !== false && met.limite_mm3s != null && Number(met.limite_mm3s) > 0) ? Number(met.limite_mm3s) : null;
  const limTxt = limComp != null ? `${limComp.toFixed(1)} mm³/s` : (isEn ? "Not set" : "Sin tope");
  const tNoz = met.boquilla_temp_c != null ? `${Math.round(Number(met.boquilla_temp_c))}°` : "—";
  const tBed = met.cama_temp_c != null ? `${Math.round(Number(met.cama_temp_c))}°` : "—";
  const tempsTxt = (tNoz !== "—" || tBed !== "—") ? `${tNoz} / ${tBed} C` : "—";

  if (est === "PERFIL") {
    return `<div class="dock-grid">
      <div class="m-cell"><div class="m-lbl">${isEn ? "Nozzle" : "Boquilla"}</div><div class="m-val">${dockEsc(`${bDiam} · ${bTipo}`)}</div></div>
      <div class="m-cell"><div class="m-lbl">${isEn ? "Layer height" : "Altura capa"}</div><div class="m-val">${dockEsc(capaTxt)}</div></div>
      <div class="m-cell"><div class="m-lbl">${isEn ? "Flow cap" : "Techo flujo"}</div><div class="m-val">${dockEsc(limTxt)}</div></div>
      <div class="m-cell"><div class="m-lbl">${isEn ? "Nozzle / Bed" : "Boquilla / Cama"}</div><div class="m-val">${dockEsc(tempsTxt)}</div></div>
    </div>`;
  }

  const picoNum = met.pico_mm3s != null ? Number(met.pico_mm3s) : null;
  const picoVal = picoNum != null
    ? `${picoNum.toFixed(1)}${limComp != null ? ` / ${limComp.toFixed(0)}` : ""} mm³/s`
    : limTxt;
  const capasSuf = met.capas
    ? ` · ${met.capas} ${isEn ? (Number(met.capas) === 1 ? "layer" : "layers") : (Number(met.capas) === 1 ? "capa" : "capas")}`
    : "";
  const hCapas = (met.z_max_mm != null || met.capas != null)
    ? `${met.z_max_mm != null ? `${Number(met.z_max_mm).toFixed(1)} mm` : "—"}${capasSuf}`
    : capaTxt;
  const durTxt = fmtDurCorto(met.duracion_planeada_s);
  const tieneFan = met.fan_max_pct != null;
  const cuartoLbl = tieneFan
    ? (isEn ? "Time · Fan" : "Tiempo · Fan")
    : (met.secuencia ? (isEn ? "Time · Mode" : "Tiempo · Modo") : (isEn ? "Est. time" : "Tiempo est."));
  const cuartoVal = tieneFan
    ? `${durTxt} · ${Math.round(Number(met.fan_max_pct))}%`
    : (met.secuencia ? `${durTxt} · ${met.secuencia === "by object" ? (isEn ? "By object" : "Por objeto") : (isEn ? "By layer" : "Por capa")}` : durTxt);
  let picoCls = "";
  if (picoNum != null && limComp != null) {
    const rr = picoNum / limComp;
    picoCls = rr > 1.0 ? "danger" : (rr >= 0.85 ? "warn" : "ok");
  }

  return `<div class="dock-grid">
    <div class="m-cell"><div class="m-lbl">${isEn ? "Peak flow" : "Pico flujo"}</div><div class="m-val ${picoCls}">${dockEsc(picoVal)}</div></div>
    <div class="m-cell"><div class="m-lbl">${isEn ? "Height · Layers" : "Altura · Capas"}</div><div class="m-val">${dockEsc(hCapas)}</div></div>
    <div class="m-cell"><div class="m-lbl">${isEn ? "Nozzle / Bed" : "Boquilla / Cama"}</div><div class="m-val">${dockEsc(tempsTxt)}</div></div>
    <div class="m-cell"><div class="m-lbl">${dockEsc(cuartoLbl)}</div><div class="m-val">${dockEsc(cuartoVal)}</div></div>
  </div>`;
}

function renderDock() {
  const isEn = dockState.lang === "en";
  const d = DOCK_DATOS || {};
  const ctx = d.contexto || {};
  const geom = d.geometria_trayectorias || {};
  const tarj = d.resumen_tarjetita || { version: d.version || "0.4.1", estado: "LISTO", dibujo_tipo: "listo", hallazgos: [], metricas: {} };
  const est = tarj.estado || "LISTO";
  const met = tarj.metricas || {};

  let pillCls = "ok", pillTxt = isEn ? "Ready" : "Listo";
  if (DOCK_LAMINANDO) { pillCls = "info"; pillTxt = isEn ? "Slicing..." : "Laminando..."; }
  else if (est === "REVISAR") { pillCls = "danger"; pillTxt = isEn ? "Review" : "Revisar"; }
  else if (est === "AVISO") { pillCls = "warn"; pillTxt = isEn ? "Check" : "Aviso"; }
  else if (est === "PERFIL") { pillCls = "info"; pillTxt = isEn ? "Profile" : "Perfil"; }

  const diff = tarj.diff_anterior;
  const diffHtml = (diff && diff.disponible)
    ? `<div class="dock-diff">${dockEsc(isEn ? (diff.texto_en || diff.texto_es) : diff.texto_es)}</div>`
    : "";

  const colores = (met.colores_filamento && met.colores_filamento.length ? met.colores_filamento : (ctx.colores_filamento || [])).slice(0, 8);
  const swHtml = colores.length
    ? `<div class="swatches">${colores.map(c => `<span class="swatch" style="background:${dockEsc(c)}"></span>`).join("")}</div>`
    : "";

  const hallazgos = tarj.hallazgos || [];
  let listHtml = "";
  if (hallazgos.length) {
    listHtml = hallazgos.map(h => {
      const sevCls = h.severidad === "ROJO" ? "danger" : "warn";
      const icoSvg = DOCK_IC[h.icono] || DOCK_IC.warn;
      const tit = isEn ? (h.titulo_en || h.titulo_es) : h.titulo_es;
      const acc = isEn ? (h.accion_en || h.accion_es) : h.accion_es;
      return `<div class="dock-item ${sevCls}">
        <div class="dock-ico ${sevCls}">${icoSvg}</div>
        <div class="dock-txt">
          <div class="dock-t1">${dockEsc(tit)}</div>
          <div class="dock-t2">${dockEsc(acc)}</div>
        </div>
      </div>`;
    }).join("");
  } else if (est === "PERFIL") {
    listHtml = `<div class="dock-item info">
      <div class="dock-ico accent">${DOCK_IC.layers}</div>
      <div class="dock-txt">
        <div class="dock-t1">${dockEsc(ctx.impresora || "OrcaSlicer")}</div>
        <div class="dock-t2">${dockEsc(ctx.material || (isEn ? "Active profile" : "Perfil activo"))}</div>
        ${swHtml}
      </div>
    </div>`;
  } else {
    const revPartsEs = [];
    const revPartsEn = [];
    if (met.pico_mm3s != null && met.limite_comparable !== false && met.limite_mm3s != null) {
      revPartsEs.push("flujo"); revPartsEn.push("flow");
    }
    if (met.boquilla_temp_c != null || met.cama_temp_c != null) {
      revPartsEs.push("temperaturas"); revPartsEn.push("temps");
    }
    if (met.evaluado_traslados) {
      revPartsEs.push("traslados por objeto"); revPartsEn.push("by-object travels");
    }
    const subOkEs = revPartsEs.length ? `Revisado: ${revPartsEs.join(", ")}` : "Sin hallazgos en los parámetros leídos";
    const subOkEn = revPartsEn.length ? `Checked: ${revPartsEn.join(", ")}` : "No findings in parsed settings";
    listHtml = `<div class="dock-item ok">
      <div class="dock-ico ok">${DOCK_IC.ok}</div>
      <div class="dock-txt">
        <div class="dock-t1">${isEn ? "No conflicts in checked items" : "Sin conflictos en lo revisado"}</div>
        <div class="dock-t2">${dockEsc(isEn ? subOkEn : subOkEs)}</div>
      </div>
    </div>`;
  }

  const gridHtml = renderDockMetricsGrid(tarj, ctx, isEn);

  let middleHtml = "";
  if (est === "PERFIL") {
    middleHtml = `<div class="dock-caps">
      <div class="caps-hd">${isEn ? "Inside full diagnostics" : "Qué revisa antes de imprimir"}</div>
      <div class="cap-row"><span class="cap-dot"></span><span><strong>${isEn ? "By-object collisions" : "Choques y trayectorias"}</strong> · ${isEn ? "X-Z & Layer 1 map" : "Alzado X-Z y Capa 1"}</span></div>
      <div class="cap-row"><span class="cap-dot"></span><span><strong>${isEn ? "Real flow curve" : "Curva de flujo real"}</strong> · ${isEn ? "Peak vs. profile cap" : "Pico vs. techo por capa"}</span></div>
      <div class="cap-row"><span class="cap-dot"></span><span><strong>${isEn ? "Z-height & CSV audit" : "Altura Z, PDF y CSV"}</strong> · ${isEn ? "Exact Orca setting path" : "Ruta exacta en OrcaSlicer"}</span></div>
    </div>`;
  } else {
    const teaserTxt = est === "LISTO"
      ? (isEn
          ? "<strong>Inside details:</strong> layer-by-layer flow & time chart, Z-height inspector, 1-page PDF sheet & CSV audit."
          : "<strong>Dentro de detalles:</strong> gráfica de flujo y tiempo por capa, inspector Altura Z, hoja PDF y auditoría CSV.")
      : (isEn
          ? "<strong>Inside details:</strong> exact OrcaSlicer setting path, X-Z / X-Y geometry map & layer-by-layer flow chart."
          : "<strong>Dentro de detalles:</strong> ruta exacta en OrcaSlicer, mapa X-Z / X-Y y curva de flujo capa por capa.");
    middleHtml = `<div class="dock-teaser">${teaserTxt}</div>`;
  }

  const extraParts = [];
  if (tarj.hallazgos_extra_count > 0) {
    extraParts.push(`+${tarj.hallazgos_extra_count} ${isEn ? "more" : "adicionales"}`);
  }
  if (tarj.datos_pendientes_count > 0) {
    extraParts.push(`${tarj.datos_pendientes_count} ${isEn ? "not set" : "sin declarar"}`);
  }
  const origRaw = String(met.origen || "G-CODE").toUpperCase();
  const origTxt = isEn ? (origRaw === "DECLARADO" ? "DECLARED" : (origRaw === "MEDIDO" ? "MEASURED" : origRaw)) : origRaw;
  const extraHtml = extraParts.length
    ? `<div class="dock-extra"><span>${dockEsc(extraParts.join(" · "))}</span><span>${dockEsc(origTxt)}</span></div>`
    : "";

  const btnMainTxt = est === "PERFIL"
    ? (isEn ? "Open full diagnostics →" : "Ver detalles completos →")
    : (isEn ? "View chart & details →" : "Ver gráfica y detalles →");
  const btnCls = est === "LISTO" ? "btn-main subtle" : "btn-main";
  const capasTxt = met.capas ? `${met.capas} ${isEn ? "layers" : "capas"} · ${origTxt}` : "3DREPLIX®";

  const btnsHtml = est === "PERFIL"
    ? `<button type="button" class="btn-main" onclick="dockAbrirDetalles()">${dockEsc(btnMainTxt)}</button>
       <div class="dock-btns-3">
         <button type="button" class="btn-z" onclick="dockAbrirGcode()">${isEn ? "Open G-code" : "Abrir G-code"}</button>
         <button type="button" class="btn-z" onclick="dockAbrirDetalles('altura')">
           <svg viewBox="0 0 24 24" fill="none" stroke-width="2"><line x1="12" y1="3" x2="12" y2="21"/><polyline points="8 7 12 3 16 7"/><polyline points="8 17 12 21 16 17"/></svg>
           ${isEn ? "Z height" : "Altura Z"}
         </button>
       </div>`
    : `<div class="dock-btns">
         <button type="button" class="btn-z" onclick="dockAbrirDetalles('altura')">
           <svg viewBox="0 0 24 24" fill="none" stroke-width="2"><line x1="12" y1="3" x2="12" y2="21"/><polyline points="8 7 12 3 16 7"/><polyline points="8 17 12 21 16 17"/></svg>
           ${isEn ? "Z height" : "Altura Z"}
         </button>
         <button type="button" class="${btnCls}" onclick="dockAbrirDetalles()">${dockEsc(btnMainTxt)}</button>
       </div>`;

  const noticeHtml = DOCK_AVISO ? `<div class="dock-notice">${dockEsc(DOCK_AVISO)}</div>` : "";

  document.getElementById("dock-root").innerHTML = `
    <div class="dock-head">
      <div class="dock-brand">
        ${DOCK_LOGO_SVG}
        <span class="dock-name">Replix <span>Check</span></span>
        <span class="dock-ver">v${dockEsc(tarj.version || "0.4.1")}</span>
      </div>
      <div class="head-right">
        <span class="pill ${pillCls}">${dockEsc(pillTxt)}</span>
        <button type="button" class="mini-btn" onclick="dockToggleLang()" title="ES / EN">${isEn ? "ES" : "EN"}</button>
        <button type="button" class="mini-btn" onclick="dockToggleTema()" title="${isEn ? "Theme" : "Tema"}">${dockState.modo === "dark" ? "☀" : "☾"}</button>
      </div>
    </div>
    ${noticeHtml}
    ${diffHtml}
    ${renderDockViz(tarj, geom, ctx)}
    <div class="dock-list">${listHtml}</div>
    ${gridHtml}
    ${middleHtml}
    ${extraHtml}
    <div class="dock-foot">
      ${btnsHtml}
      <div class="dock-subfoot">
        <span>${isEn ? "Local · Read-only" : "Local · Solo lectura"}</span>
        <span>${dockEsc(capasTxt)}</span>
      </div>
    </div>
  `;
}

if (window.orca && typeof window.orca.onMessage === "function") {
  window.orca.onMessage(msg => {
    if (!msg || typeof msg !== "object") return;
    if (msg.type === "datos" && msg.datos) {
      DOCK_DATOS = msg.datos;
      if (msg.version != null) DOCK_VERSION = Number(msg.version) || DOCK_VERSION;
      DOCK_LAMINANDO = Boolean(msg.laminando);
      DOCK_AVISO = "";
      renderDock();
    } else if (msg.type === "laminando") {
      DOCK_LAMINANDO = Boolean(msg.laminando);
      renderDock();
    } else if (msg.type === "estado" && msg.texto) {
      DOCK_AVISO = String(msg.texto);
      renderDock();
    }
  });
}
renderDock();
dockPost({ cmd: "dock_ready" });
setInterval(() => {
  dockPost({ cmd: "dock_sync", version: DOCK_VERSION, laminando: DOCK_LAMINANDO });
}, 1500);
</script>
</body>
</html>
"""
