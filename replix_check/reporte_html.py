"""Generador HTML 100 % offline de Replix Check v0.3.0 — Interfaz minimalista con ADN del logo 3DREPLIX®.

Características clave v0.3.0:
- Todo el diseño minimalista v0.2 (Oscuro/Claro, estilos Replix/Win 11/Orca, ES/EN, PDF 1 hoja, Comunidad).
- Barra «¿Falló a una altura? / Inspect height (mm)» para CUALQUIER G-code con marca coral en gráfica y
  diagnóstico asimétrico en vivo (capas C-5..C+2 vs. línea base C-11..C-6) sin depender de Python.
- Tira compacta «Triángulo de margen» (Perfil DECLARADO · G-CODE · Tu prueba MEDIDO) con input opcional.
- Demos reales del taller anonimizadas en 1 clic desde la pantalla inicial y Opciones.
- Cero popups (`Low risk`), cero emojis en el esqueleto HTML, cero URLs externas (`http://`/`https://`).
"""

from __future__ import annotations

import json
import re
from typing import Any

from replix_check.casos_taller import obtener_casos_demo

TEMAS_VALIDOS = (
    "macos27-dark",
    "macos27-light",
    "win11-dark",
    "win11-light",
    "orca-dark",
    "orca-light",
)


def _json_seguro_en_script(datos: dict[str, Any]) -> str:
    """Serializa JSON escapando `</`, `<!--` y separadores de línea para incrustar seguro en <script>."""
    crudo = json.dumps(datos, ensure_ascii=False)
    return (
        crudo.replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _ajustar_ritmo_heredado(datos: dict[str, Any]) -> dict[str, Any]:
    """Corrige el tope visual de v0.1 en pantalla y PDF sin modificar el JSON de origen."""
    componentes = datos.get("componentes") or {}
    ritmo = componentes.get("ritmo") or {}
    patron = r"120(?:[.,]0+)?\s*%"
    if not re.fullmatch(patron, str(ritmo.get("valor")).strip()):
        return datos
    tiempos = re.search(
        r"(\d+)\s*s reales (?:contra|vs\.?) (\d+)\s*s planeados", ritmo.get("detalle") or ""
    )
    if not tiempos:
        return datos
    real, plan = map(int, tiempos.groups())
    if not real or plan <= 1.2 * real:
        return datos
    valor = f"{real} s vs {plan} s est."
    actualizado = dict(
        ritmo,
        estado="INFO",
        etiqueta="Estimación alta",
        valor=valor,
        detalle=f"Terminó en {real} s frente a {plan} s estimados por el laminador; revisa aceleración/jerk declarados.",
    )
    salida = dict(datos, componentes=dict(componentes, ritmo=actualizado))
    cuello = datos.get("cuello_botella") or {}
    if cuello.get("tipo") == "ZONA_FUSION_BOQUILLA":
        resumen = re.sub(patron, valor, cuello.get("resumen") or "").replace("y ritmo cumplido", "sin caída térmica")
        resumen = resumen.replace("); la falla en ", "). La falla en ")
        salida["cuello_botella"] = dict(cuello, resumen=resumen)
    return salida


def generar_reporte_html(resultado: dict[str, Any], tema_inicial: str = "macos27-dark") -> str:
    """Genera un archivo HTML autocontenido (cero CDN) minimalista v0.3.0 con temas Oscuro/Claro."""
    if tema_inicial not in TEMAS_VALIDOS:
        tema_inicial = "macos27-dark"
    estilo_ini, modo_ini = tema_inicial.split("-", 1)
    datos_json = _json_seguro_en_script(_ajustar_ritmo_heredado(resultado))
    demos_json = _json_seguro_en_script(obtener_casos_demo())
    titulo_archivo = str((resultado.get("contexto") or {}).get("archivo_gcode") or "Replix Check")
    titulo_safe = titulo_archivo.replace("<", "").replace(">", "")

    mapa_sub = {
        "__TITULO__": titulo_safe,
        "__DATOS_JSON__": datos_json,
        "__DEMOS_JSON__": demos_json,
        "__ESTILO_INI__": estilo_ini,
        "__MODO_INI__": modo_ini,
    }
    return re.sub(
        r"__TITULO__|__DATOS_JSON__|__DEMOS_JSON__|__ESTILO_INI__|__MODO_INI__",
        lambda m: mapa_sub[m.group(0)],
        _PLANTILLA_HTML,
    )


_PLANTILLA_HTML = r"""<!DOCTYPE html>
<html lang="es-MX">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Replix Check | __TITULO__</title>
<style>
:root {
  --brand-green: #10B981;
  --spacer: clamp(14px, 2.3vh, 22px);
  --edge: clamp(20px, calc(7vw - 40px), 72px);
  --gutter: clamp(24px, calc(4.6vw - 20px), 54px);
  --text: clamp(14px, 1.1vw, 15.5px);
  --small: clamp(12.5px, 0.98vw, 14px);
  --axis: clamp(11.5px, 0.88vw, 13px);
  --row: clamp(19px, 2.6vh, 24px);
}
*, *::before, *::after { box-sizing: border-box; }
html, body { width: 100%; height: 100%; margin: 0; padding: 0; -webkit-font-smoothing: antialiased; }
body, h1, h2, p, figure, ul, dl, dd { margin: 0; }
.hidden { display: none !important; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-variant-numeric: tabular-nums; }
.visually-hidden {
  position: absolute; width: 1px; height: 1px; padding: 0;
  clip-path: inset(50%); white-space: nowrap; overflow: hidden;
}

/* ================= PALETA DEL LOGO 3DREPLIX® (CLARO Y OSCURO) ================= */
.app-shell {
  width: 100%;
  min-height: 100vh;
  background: var(--page);
  color: var(--ink);
  font: 400 var(--text)/1.4 var(--font);
  font-variant-numeric: tabular-nums;
  transition: background 0.18s ease, color 0.15s ease;
  overflow-x: hidden;
}
.app-shell.light {
  color-scheme: light;
  --page: #FCFDFE;
  --ink: #14171C;
  --body: #263344;
  --muted: #43546A;
  --quiet: #4D6076;
  --rule: #DCE3EB;
  --outline: #CAD4DF;
  --soft: #ECF1F6;
  --panel: #FFFFFF;
  --brand-blue: #1E5BC6;
  --flow: #0284C7;
  --action: #1E5BC6;
  --on-action: #FFFFFF;
  --safe: #116E36;
  --limit: #15803D;
  --safe-tint: #ECFDF5;
  --hot: #BC3B12;
  --excess: #E85222;
  --hot-tint: #FFEDE5;
  --amber: #914C06;
  --amber-tint: #FEF3C7;
  --ring: #FFFFFF;
  --fill-opacity: .13;
  --band-opacity: .075;
  --peak-opacity: .24;
  --shadow: 0 12px 36px rgba(15, 23, 42, 0.12);
}
.app-shell:not(.light) {
  color-scheme: dark;
  --page: #101317;
  --ink: #F3F6FA;
  --body: #D9E1E9;
  --muted: #BFCCDA;
  --quiet: #ACBCCD;
  --rule: #2B333D;
  --outline: #3D4956;
  --soft: #202731;
  --panel: #181E25;
  --brand-blue: #7DD3FC;
  --flow: #38BDF8;
  --action: #7DD3FC;
  --on-action: #09202F;
  --safe: #22C55E;
  --limit: #10B981;
  --safe-tint: rgba(34, 197, 94, 0.14);
  --hot: #FF825E;
  --excess: #FF7956;
  --hot-tint: #36221E;
  --amber: #F7B955;
  --amber-tint: rgba(247, 185, 85, 0.14);
  --ring: #647283;
  --fill-opacity: .16;
  --band-opacity: .09;
  --peak-opacity: .31;
  --shadow: 0 14px 40px rgba(0, 0, 0, 0.48);
}

/* Sutiles variaciones de estilo (conservando siempre la limpieza minimalista) */
.app-shell.skin-macos27 {
  --font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
  --rad: 8px;
}
.app-shell.skin-win11 {
  --font: "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
  --rad: 6px;
}
.app-shell.skin-orca {
  --font: "Inter", "Segoe UI", Roboto, system-ui, sans-serif;
  --rad: 5px;
}
.app-shell.skin-orca:not(.light) {
  --page: #191B1F;
  --panel: #22252A;
  --soft: #282C33;
  --rule: #32363E;
  --outline: #424751;
}
.app-shell.skin-orca.light { --page: #F6F8FA; }

/* ================= ESTRUCTURA PRINCIPAL 100vh SIN RECORTE ================= */
.app-frame {
  width: min(calc(100% - 2 * var(--edge)), 1500px);
  min-height: 100vh;
  min-height: 100dvh;
  margin-inline: auto;
  display: grid;
  grid-template-rows: clamp(48px, 6.8vh, 66px) clamp(40px, 5.6vh, 54px) minmax(0, 1fr) clamp(34px, 4.8vh, 46px);
  position: relative;
}
.flex { display: flex; align-items: center; }
.spread { justify-content: space-between; }
.icon { flex: none; width: 18px; height: 18px; }

/* ================= 1. HEADER LIMPIO DE 1 SOLA FILA ================= */
.top-header { gap: 12px; min-width: 0; }
.header-left { min-width: 0; gap: 0; overflow: hidden; }
.identity {
  gap: 10px; font-size: clamp(18px, 1.48vw, 22px); font-weight: 700;
  letter-spacing: -0.04em; white-space: nowrap; flex-shrink: 0;
}
.brand-mark { display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.brand-mark svg { width: clamp(30px, 4.4vh, 38px); height: auto; }
.identity .brand-accent { color: var(--brand-blue); }
.sep { width: 1px; height: 1.2em; background: var(--rule); margin-inline: clamp(12px, 1.45vw, 24px); flex-shrink: 0; }
.top-header .sep { height: 20px; background: var(--outline); }
.file-chip {
  gap: 8px; font-size: var(--small); color: var(--body);
  min-width: 0; overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
}
.file-chip .icon { color: var(--muted); }
.file-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tools { gap: 8px; flex-shrink: 0; }

.ui-btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  font: inherit; font-size: var(--small); font-weight: 600; letter-spacing: -0.012em;
  height: clamp(32px, 4.5vh, 38px); padding-inline: clamp(11px, 0.95vw, 16px);
  border-radius: var(--rad); border: 1px solid var(--outline);
  color: var(--ink); background: transparent; cursor: pointer; white-space: nowrap;
  transition: background 0.14s ease, border-color 0.14s ease;
}
.ui-btn:hover { background: var(--soft); }
.ui-btn.active { border-color: var(--brand-blue); color: var(--brand-blue); background: var(--soft); }
.ui-btn .icon { width: 16px; height: 16px; color: var(--body); }
.ui-btn.active .icon { color: var(--brand-blue); }
button:focus-visible, .vernier-sl:focus-visible { outline: 2px solid var(--brand-blue); outline-offset: 3px; }

/* ================= 2. FRANJA DE CONTEXTO DE HARDWARE ================= */
.summary-bar {
  border-block: 1px solid var(--rule);
  gap: 12px; min-width: 0; font-size: var(--small); color: var(--body);
}
.machine-cluster { gap: 0; min-width: 0; overflow: hidden; }
.summary-item { gap: 8px; white-space: nowrap; min-width: 0; }
#hw-nozzle { flex-shrink: 0; }
.summary-item .icon { width: 18px; height: 18px; color: var(--muted); }
.model-item { color: var(--ink); font-weight: 650; }
.model-item .icon { color: var(--brand-blue); }
.model-txt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 24vw; }
.mat-txt { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 20vw; }
.duration-cluster { gap: clamp(16px, 2vw, 32px); flex-shrink: 0; }
.swatches { display: inline-flex; align-items: center; margin-right: 2px; flex-shrink: 0; }
.swatches i {
  width: 15px; height: 15px; border: 1px solid var(--ring); border-radius: 50%;
  box-shadow: 0 0 0 1px var(--page); display: inline-block;
}
.swatches i + i { margin-left: -3px; }
.swatches i:first-child { border-color: #596477; }

/* ================= TIP SUTIL DE PIPELINE Y PANELES FLOTANTES ================= */
.pipe-tip {
  position: fixed; top: clamp(58px, 9vh, 84px); left: 50%; transform: translateX(-50%);
  z-index: 45; max-width: min(760px, calc(100vw - 32px));
  display: flex; align-items: center; justify-content: space-between; gap: 14px;
  padding: 10px 14px; border-radius: 10px;
  background: var(--panel); border: 1px solid var(--limit); box-shadow: var(--shadow);
  font-size: 13px; color: var(--body); line-height: 1.45;
}
.pipe-tip code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12.5px; font-weight: 700; padding: 2px 6px; border-radius: 5px;
  background: var(--soft); color: var(--ink);
}

.options-menu {
  position: fixed; top: clamp(54px, 8.2vh, 78px); right: max(var(--edge), calc(50vw - 750px));
  z-index: 50; width: 288px; padding: 14px 16px;
  background: var(--panel); color: var(--body);
  border: 1px solid var(--outline); border-radius: 12px; box-shadow: var(--shadow);
  font-size: 13.5px;
}
.opt-list { list-style: none; padding: 0; display: flex; flex-direction: column; gap: 2px; }
.opt-item {
  width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 8px 10px; border-radius: 7px; border: none; background: transparent;
  color: var(--ink); font: inherit; font-weight: 500; cursor: pointer; text-align: left;
}
.opt-item:hover { background: var(--soft); }
.opt-item .opt-sub { font-size: 12px; color: var(--muted); font-weight: 600; }
.opt-row {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 7px 4px; font-size: 13px; color: var(--muted);
}
.opt-seg { display: inline-flex; gap: 3px; background: var(--soft); padding: 3px; border-radius: 7px; }
.opt-pill {
  padding: 4px 9px; border-radius: 5px; border: none; background: transparent;
  color: var(--muted); font: inherit; font-size: 12px; font-weight: 600; cursor: pointer;
}
.opt-pill:hover { color: var(--ink); }
.opt-pill.active { background: var(--panel); color: var(--brand-blue); box-shadow: 0 1px 3px rgba(0,0,0,0.16); }

/* Drawer modal limpio para Guía y Comunidad */
.drawer-backdrop {
  position: fixed; inset: 0; z-index: 55; background: rgba(0, 0, 0, 0.45);
  display: flex; align-items: center; justify-content: center; padding: 18px;
}
.drawer-panel {
  width: min(860px, 100%); max-height: 88vh; overflow-y: auto;
  background: var(--panel); color: var(--ink);
  border: 1px solid var(--outline); border-radius: 14px; box-shadow: var(--shadow);
  padding: 20px 22px;
}
.guide-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-top: 14px; }
@media (max-width: 780px) { .guide-grid { grid-template-columns: 1fr; } }
.guide-step {
  padding: 13px 14px; border-radius: 10px; background: var(--soft); border: 1px solid var(--rule);
  display: flex; flex-direction: column; gap: 7px;
}
.guide-num {
  display: inline-flex; align-items: center; justify-content: center;
  width: 24px; height: 24px; border-radius: 50%;
  background: var(--action); color: var(--on-action); font-size: 12.5px; font-weight: 800; flex-shrink: 0;
}
.guide-tag {
  font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
  padding: 2px 8px; border-radius: 999px; background: var(--safe-tint); color: var(--safe);
}
.comm-grid { display: grid; grid-template-columns: 1.4fr 1fr; gap: 14px; margin-top: 14px; }
@media (max-width: 780px) { .comm-grid { grid-template-columns: 1fr; } }
.comm-box {
  padding: 14px 16px; border-radius: 10px; background: var(--soft); border: 1px solid var(--rule);
  display: flex; flex-direction: column; gap: 10px;
}
.comm-input {
  width: 100%; padding: 8px 11px; border-radius: 7px; border: 1px solid var(--outline);
  background: var(--page); color: var(--ink); font: inherit; font-size: 13px; outline: none;
}
.comm-input:focus { border-color: var(--brand-blue); }
.comm-json {
  max-height: 130px; overflow: auto; padding: 9px 11px; border-radius: 7px;
  border: 1px solid var(--rule); background: var(--page); font-size: 12px; line-height: 1.42;
  color: var(--body); white-space: pre-wrap; word-break: break-word;
}
.contact-row {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 9px 12px; border-radius: 8px; background: var(--panel); border: 1px solid var(--rule);
}

/* ================= 3. CUERPO PRINCIPAL (DIAGNÓSTICO + GRÁFICA | ASIDE) ================= */
.main-split {
  display: grid;
  grid-template-columns: minmax(0, 1fr) max(34%, 342px);
  padding-block: clamp(10px, 1.8vh, 24px);
  min-height: 0;
}
.diagnosis {
  padding-right: var(--gutter);
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  grid-template-rows: auto minmax(150px, 1fr) auto;
  min-width: 0;
  min-height: 0;
}
.diag-head { min-width: 0; }
.status-row {
  display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
}
.status {
  color: var(--hot); text-transform: uppercase;
  font-size: clamp(12px, 0.88vw, 12.5px); line-height: 1.35; font-weight: 700;
  letter-spacing: 0.09em; gap: 8px;
}
.status.ok { color: var(--safe); }
.status.warn { color: var(--amber); }
.status.info { color: var(--brand-blue); }
.status .icon { width: 18px; height: 18px; stroke-width: 1.9; }

.mode-switch {
  display: inline-flex; gap: 3px; padding: 3px; border-radius: 7px;
  background: var(--soft); border: 1px solid var(--rule);
}
.mode-pill {
  padding: 3px 10px; border-radius: 5px; border: none; background: transparent;
  color: var(--muted); font: inherit; font-size: 12px; font-weight: 600; cursor: pointer;
}
.mode-pill.active { background: var(--panel); color: var(--brand-blue); box-shadow: 0 1px 2px rgba(0,0,0,0.16); }
#goal-pills .active { background: var(--action); color: var(--on-action); text-decoration: underline; text-underline-offset: 3px; }
#btn-nozzle:not(.hidden) ~ #goal-pills .active { background: var(--panel); color: var(--ink); }

h1.hero-title {
  margin: clamp(4px, 0.7vh, 8px) 0 clamp(3px, 0.5vh, 6px);
  font-size: clamp(22px, min(2.35vw, 4.0vh), 36px);
  line-height: 1.14; letter-spacing: -0.04em; font-weight: 680;
  display: flex; align-items: center; flex-wrap: wrap; gap: 0.34em; overflow-wrap: anywhere;
}
.hero-badge {
  color: var(--hot); background: var(--hot-tint);
  font-size: 0.5em; line-height: 1.1; font-weight: 700; letter-spacing: -0.02em;
  padding: 0.28em 0.52em 0.32em; border-radius: 7px; white-space: nowrap;
}
.hero-badge.ok { color: var(--safe); background: var(--safe-tint); }
.hero-badge.warn { color: var(--amber); background: var(--amber-tint); }
.hero-badge.info { color: var(--brand-blue); background: var(--soft); }

.finding { color: var(--body); font-size: clamp(13.5px, 1.06vw, 15.5px); line-height: 1.38; overflow-wrap: anywhere; }
.finding strong { color: var(--ink); font-weight: 650; }
.advice {
  margin-top: clamp(3px, 0.5vh, 6px); gap: 8px;
  color: var(--body); font-size: clamp(13px, 1vw, 14.5px);
}
.advice .icon { color: var(--brand-blue); stroke-width: 2; width: 17px; height: 17px; }
.advice b { color: var(--brand-blue); font-weight: 650; }

/* ================= ÁREA DE GRÁFICA SVG NÍTIDA ================= */
.plot-figure {
  display: grid;
  padding: clamp(28px, 4.2vh, 42px) 12px clamp(28px, 4.2vh, 42px) 44px;
  font-size: var(--axis); color: var(--muted); line-height: 1.15; font-weight: 500;
  min-height: 155px; position: relative;
}
.plot-figure.is-empty { padding: clamp(14px, 2.6vh, 26px) 0; }
.plot-box { position: relative; width: 100%; height: 100%; min-height: 0; }
.chart-svg { position: absolute; inset: 0; width: 100%; height: 100%; overflow: visible; }
.chart-svg path, .chart-svg line { vector-effect: non-scaling-stroke; }
.plot-box .pl-lbl, .plot-box .pl-dot { position: absolute; white-space: nowrap; }
.pl-y { right: calc(100% + 12px); transform: translateY(-50%); }
.pl-unit, .pl-layer { left: -44px; }
.pl-unit { bottom: calc(100% + 11px); }
.pl-layer, .pl-x { top: calc(100% + 13px); }
.pl-x { transform: translateX(-50%); }
.pl-bound, .pl-peak { color: var(--hot); font-weight: 700; }
.pl-bound::before {
  content: ""; position: absolute; bottom: calc(100% + 9px); left: 50%;
  transform: translateX(-50%); height: 6px; width: 1.5px; background: var(--excess);
}
.pl-safe { color: var(--safe); font-weight: 650; }
.margin-wrap {
  display: inline-flex; align-items: center; gap: 5px; padding: 2px 8px; border-radius: 7px;
  background: var(--soft); border: 1px solid var(--rule); font-size: 12px; color: var(--muted);
}
.margin-in {
  width: 44px; padding: 2px 4px; border: 1px solid var(--outline); border-radius: 5px;
  background: var(--panel); color: var(--ink); font: inherit; font-weight: 700; text-align: center;
}
.height-in { width: 58px; }
.height-unit { font-size: 12px; color: var(--muted); }
.origin-tag {
  display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 4px;
  background: var(--panel); border: 1px solid var(--rule); color: var(--muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12px; font-weight: 700; letter-spacing: 0.02em; white-space: nowrap;
}
.origin-tag.is-measured { color: var(--brand-blue); border-color: var(--brand-blue); }
.origin-tag.is-derived { color: var(--safe); }
.origin-tag.is-na { color: var(--quiet); border-style: dashed; }
.conv-note { font-size: 12px; color: var(--muted); white-space: nowrap; }
.clear-btn {
  display: inline-flex; align-items: center; justify-content: center;
  width: 24px; height: 24px; padding: 0; border-radius: 5px;
  border: 1px solid var(--outline); background: var(--panel); color: var(--ink);
  font: inherit; font-size: 14px; font-weight: 700; line-height: 1; cursor: pointer;
}
.clear-btn:hover { background: var(--soft); }
.demo-bar {
  display: flex; align-items: center; flex-wrap: wrap; gap: 5px 8px;
  margin-bottom: 6px; padding: 4px 9px; border-radius: var(--rad);
  background: var(--soft); border: 1px solid var(--outline); font-size: 12px; color: var(--body);
}
.demo-bar-lbl { font-weight: 700; color: var(--ink); white-space: nowrap; }
.demo-pill {
  height: 23px; padding-inline: 8px; border-radius: 5px; border: 1px solid var(--outline);
  background: var(--panel); color: var(--ink); font: inherit; font-size: 12px; font-weight: 600;
  cursor: pointer; white-space: nowrap;
}
.demo-pill:hover { background: var(--soft); }
.demo-pill.active { background: var(--action); color: var(--on-action); border-color: var(--action); }
.demo-pill.exit { margin-left: auto; }
.margin-triangle {
  display: flex; align-items: center; flex-wrap: wrap; gap: 5px 14px;
  padding: 5px 10px; border-radius: var(--rad);
  background: var(--panel); border: 1px solid var(--rule); font-size: 12px; color: var(--body);
}
.mt-item { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
.mt-item strong { color: var(--ink); font-weight: 700; }
.mt-sep { width: 1px; height: 14px; background: var(--rule); flex-shrink: 0; }
.mt-input {
  width: 58px; padding: 1px 4px; border: 1px solid var(--outline); border-radius: 4px;
  background: var(--page); color: var(--ink); font: inherit; font-size: 12px; font-weight: 700; text-align: center;
}
.mt-delta { font-weight: 700; color: var(--safe); }
.mt-delta.is-hot { color: var(--hot); }
.mt-delta.is-warn { color: var(--amber); }
.pl-height-lbl {
  background: var(--hot-tint); border: 1px solid var(--excess); color: var(--hot);
  padding: 2px 7px; border-radius: 5px; font-size: 12px; font-weight: 700;
  transform: translateX(-50%); bottom: calc(100% + 5px); pointer-events: none;
}
.height-report-summary {
  margin-top: 6px; font-size: 12.5px; line-height: 1.4; color: var(--body);
}
.height-report-list {
  list-style: none; padding: 0; margin-top: 8px; display: grid; gap: 8px;
  max-height: clamp(135px, 28vh, 235px); overflow-y: auto; padding-right: 4px;
}
.obj-picker {
  display: inline-flex; flex-wrap: wrap; align-items: center; gap: 4px;
  margin-top: 6px;
}
.more-findings-btn {
  margin-top: 6px; height: 26px; padding-inline: 10px; font-size: 12px;
}
.mt-item.is-hot strong { color: var(--hot); }
.mt-item.is-warn strong { color: var(--amber); }
.height-report-list li {
  display: grid; grid-template-columns: minmax(0, 1fr) auto; column-gap: 8px; row-gap: 2px;
  align-items: start; font-size: 12.5px; line-height: 1.35;
  padding-left: 8px; border-left: 2px solid var(--excess);
}
.height-report-list li.is-measured { border-left-color: var(--brand-blue); }
.height-report-list li.is-empty {
  grid-template-columns: minmax(0, 1fr); border-left-color: var(--outline); color: var(--muted);
}
.height-report-list .hr-title { font-weight: 650; color: var(--ink); overflow-wrap: anywhere; }
.height-report-list .hr-detail { grid-column: 1 / -1; color: var(--muted); font-size: 12px; overflow-wrap: anywhere; }
.pl-limit, .pl-fail {
  background: var(--page); border: 1px solid var(--outline); padding: 3px 7px;
  border-radius: 6px; font-size: max(12px, 1em); font-weight: 700; pointer-events: none;
}
.pl-limit { right: 0; }
.pl-fail { bottom: calc(100% + 5px); color: var(--hot); transform: translateX(-50%); }
.pl-peak { font-size: 1.24em; letter-spacing: -0.02em; transform: translateX(-50%); }
.pl-dot {
  transform: translate(-50%, -50%); width: 11px; height: 11px;
  background: var(--excess); border: 2px solid var(--page); border-radius: 50%;
}

/* Estado inicial honesto (Sólo perfil · Sin G-code) */
.empty-stage {
  width: 100%; height: 100%; min-height: 160px;
  display: flex; align-items: center; justify-content: center; gap: 22px;
  padding: 20px 24px; border-radius: 12px;
  background: var(--soft); border: 1px dashed var(--outline);
}
.empty-printer {
  width: 96px; height: 96px; border-radius: 12px; background: var(--panel);
  border: 1px solid var(--rule); display: flex; align-items: center; justify-content: center;
  flex-shrink: 0; overflow: hidden; padding: 6px;
}
.empty-printer img { width: 100%; height: 100%; object-fit: contain; }
.empty-copy { display: flex; flex-direction: column; gap: 8px; min-width: 0; max-width: 480px; }
.empty-copy h3 { margin: 0; font-size: 16.5px; font-weight: 700; color: var(--ink); letter-spacing: -0.02em; }
.empty-copy p { font-size: 13.5px; color: var(--muted); line-height: 1.45; }
.empty-btns { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 4px; }

/* ================= ZONA DE ACCIÓN (VERNIER + BOTÓN COPIAR) ================= */
.bottom-actions { display: flex; flex-direction: column; gap: 6px; }
.vernier-strip {
  display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
  padding: 6px 11px; border-radius: var(--rad);
  background: var(--soft); border: 1px solid var(--rule);
  font-size: var(--small);
}
.vernier-lbl { color: var(--body); font-weight: 600; white-space: nowrap; }
.vernier-sl {
  -webkit-appearance: none; appearance: none; flex: 1; min-width: 120px;
  height: 5px; border-radius: 999px; background: var(--outline); outline: none;
}
.vernier-sl::-webkit-slider-thumb {
  -webkit-appearance: none; appearance: none; width: 20px; height: 14px; border-radius: 999px;
  background: var(--action); border: 2px solid var(--page); cursor: pointer;
}
.vernier-val { font-weight: 700; color: var(--ink); min-width: 56px; text-align: right; }
.vernier-caps { display: inline-flex; align-items: center; gap: 10px; font-size: 12.5px; color: var(--muted); }
.actions-row { position: relative; gap: 12px; flex-wrap: wrap; }
.actions-row .hint { flex: 1 1 150px; }
#btn-nozzle { background: var(--hot); }
.nozzle-tip {
  position: absolute; bottom: calc(100% + 10px); left: 0; z-index: 2; max-width: 100%;
  padding: 12px 16px; border-radius: var(--rad); background: var(--panel);
  border: 1px solid var(--hot); box-shadow: var(--shadow); color: var(--body);
}
.nozzle-tip strong { display: block; color: var(--ink); margin-top: 4px; }
.copy-btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  border: none; border-radius: var(--rad);
  height: clamp(34px, 4.6vh, 42px); padding: 0 clamp(13px, 1.2vw, 18px);
  font: inherit; font-size: clamp(13px, 1.02vw, 14.5px); font-weight: 650;
  color: var(--on-action); background: var(--action); cursor: pointer; white-space: nowrap;
  transition: filter 0.14s ease, transform 0.1s ease;
}
.copy-btn:hover { filter: brightness(1.07); }
.copy-btn:active { transform: scale(0.99); }
.copy-btn .icon { width: 18px; height: 18px; stroke-width: 1.85; }
.hint { color: var(--muted); font-size: var(--small); }

/* ================= COLUMNA DERECHA (ASIDE SIN CAJAS PESADAS) ================= */
.side-col {
  padding-left: var(--gutter);
  border-left: 1px solid var(--rule);
  display: flex; flex-direction: column; justify-content: flex-start;
  gap: 12px; min-width: 0; min-height: 0; overflow-y: auto;
}
#quick-chips { margin-top: auto; }
.side-col:has(#sec-telemetry:not(.hidden)) {
  gap: 7px;
}
.side-col:has(#sec-telemetry:not(.hidden)) .clean-list {
  gap: 6px; margin-top: 6px;
}
.side-col:has(#sec-telemetry:not(.hidden)) .height-report-list {
  max-height: 176px;
}
.side-section { min-width: 0; }
.side-h2 {
  font-size: clamp(16.5px, 1.32vw, 20px); line-height: 1.3; font-weight: 650;
  letter-spacing: -0.03em; gap: 9px;
}
.count-pill {
  border-radius: 5px; font-size: 12.5px; font-weight: 650; letter-spacing: 0;
  background: var(--soft); color: var(--muted); min-width: 22px; text-align: center;
  line-height: 21px; padding-inline: 5px;
}
.clean-list {
  list-style: none; padding: 0; margin-top: var(--spacer);
  display: grid; gap: calc(0.88 * var(--spacer));
}
.clean-list li {
  display: grid; grid-template-columns: 20px minmax(0, 1fr) auto;
  column-gap: clamp(9px, 0.8vw, 13px); align-items: center;
  line-height: var(--row); letter-spacing: -0.012em; font-weight: 500;
}
.clean-list .icon { width: 19px; height: 19px; color: var(--amber); stroke-width: 1.75; }
.clean-list li.is-hot .icon { color: var(--hot); }
.clean-list li.is-ok .icon { color: var(--safe); }
.clean-list li.is-info .icon { color: var(--brand-blue); }
.clean-list strong { letter-spacing: -0.015em; white-space: nowrap; color: var(--ink); font-weight: 650; }
.clean-list .item-title, .clean-list .detail { overflow-wrap: anywhere; }
.clean-list .detail {
  grid-column: 2 / -1; font-weight: 400; line-height: 1.38; margin-top: 2px;
  letter-spacing: 0; color: var(--muted); font-size: var(--small);
}
.clean-list.unknown .icon { color: var(--quiet); }
.clean-list.unknown .item-name { grid-column: 2 / -1; color: var(--body); }
.side-col:has(#list-findings li:nth-child(4)) .clean-list { gap: 8px; margin-top: 10px; }
.side-col:has(#list-findings li:nth-child(5)) { gap: 8px; --row: 18px; font-size: 14px; }
.side-col:has(#list-findings li:nth-child(5)) .detail { font-size: 12px; }
.side-hr { border: 0; margin: 0; height: 1px; background: var(--rule); flex-shrink: 0; }

.phys-dl {
  display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px;
}
.phys-dl dt { color: var(--muted); font-size: clamp(12px, 0.94vw, 13.5px); white-space: nowrap; }
.phys-dl dd { margin-top: 4px; font-weight: 650; font-size: clamp(14px, 1.12vw, 16.5px); font-variant-numeric: tabular-nums; letter-spacing: -0.015em; color: var(--ink); white-space: nowrap; }
.phys-dl .is-warn dd { color: var(--amber); }
.phys-dl .is-hot dd { color: var(--hot); }

/* ================= 4. FOOTER DISCRETO Y DESPLEGABLE DE LÍMITES ================= */
.app-footer {
  border-top: 1px solid var(--rule);
  font-size: clamp(12px, 0.92vw, 13.5px); color: var(--quiet);
  gap: 10px; position: relative;
}
.app-footer .icon { width: 15px; height: 15px; margin-right: 7px; }
.foot-dot { width: 3px; height: 3px; border-radius: 50%; background: currentColor; opacity: 0.65; margin-inline: 10px; display: inline-block; }
.foot-brand {
  border: 0; background: transparent; font: inherit; color: inherit; cursor: pointer;
  padding: 5px 0; border-radius: 5px; transition: color .15s ease;
}
.foot-brand b { letter-spacing: 0.03em; font-weight: 700; }
.foot-brand svg { width: 14px; height: 14px; margin-left: 6px; }
.foot-brand:hover, .foot-brand:focus-visible { color: var(--brand-blue); }
.limits-trigger {
  border: none; background: transparent; color: inherit; font: inherit;
  cursor: pointer; padding: 4px 0; display: inline-flex; align-items: center;
}
.limits-trigger:hover { color: var(--ink); }
.limits-popover {
  position: fixed; bottom: clamp(46px, 7vh, 62px); left: max(var(--edge), calc(50vw - 750px));
  z-index: 48; width: min(640px, calc(100vw - 32px)); padding: 14px 16px;
  background: var(--panel); color: var(--body); border: 1px solid var(--outline);
  border-radius: 10px; box-shadow: var(--shadow); font-size: 12.5px; line-height: 1.5;
}

/* ================= RESPONSIVIDAD REAL (1100×660, <1010px, <580px) ================= */
@media screen and (max-width: 1150px) {
  .foot-location { display: none; }
  .sep { margin-inline: 10px; }
  .swatches i + i { margin-left: -6px; }
  .duration-cluster { gap: 12px; }
  .model-txt, .mat-txt { white-space: normal; line-height: 1.3; max-height: 2.6em; }
  .vernier-strip { gap: 8px; padding-inline: 9px; }
  .empty-stage { padding: 12px; gap: 12px; }
  .empty-btns button { padding-inline: 8px; }
}
@media (max-height: 820px) {
  .height-report-list { max-height: 175px; }
}
@media (max-height: 700px) {
  .main-split { padding-block: 8px; }
  .clean-list { gap: 8px; margin-top: 8px; }
  .height-report-list { max-height: 112px; }
  .plot-figure { padding-block: 24px 24px; min-height: 130px; }
  .plot-figure.is-traj { padding: 4px 4px 4px 0; min-height: 0; }
  .plot-figure.is-staged { padding: 4px 12px 22px 44px; min-height: 0; }
  .plot-figure.is-staged .stage-bar { margin-bottom: 20px; }
  .traj-svg { max-height: 145px; }
  .orca-action-card { padding: 7px 9px; gap: 4px; }
  .pl-layer, .pl-x { top: calc(100% + 9px); }
  .pl-bound::before { bottom: calc(100% + 6px); }
  .side-col { gap: 7px; }
  .bottom-actions { gap: 5px; }
}
@media screen and (max-width: 1010px) {
  .app-frame { width: calc(100% - 36px); height: auto; grid-template-rows: auto; }
  .summary-bar, .top-header, .app-footer { padding: 12px 0; flex-wrap: wrap; }
  .main-split { grid-template-columns: 1fr; gap: 26px; }
  .diagnosis { padding: 0; grid-template-rows: auto minmax(240px, 36vh) auto; }
  .side-col { overflow-y: visible; border-left: none; border-top: 1px solid var(--rule); padding: 20px 0 0; gap: 20px; }
}
@media screen and (max-width: 580px) {
  .app-frame { width: calc(100% - 24px); }
  .identity { font-size: 16.5px; gap: 6px; }
  .brand-mark svg { width: 26px; }
  .machine-cluster { flex-wrap: wrap; gap: 8px; }
  .machine-cluster .sep { display: none; }
  h1.hero-title { font-size: 26px; }
  .empty-stage { flex-direction: column; text-align: center; }
}

/* ================= V0.4.0 (CALIDAD 1.0: VERSION, 2 PESTANAS, TRAYECTORIAS, RUTA ORCA) ================= */
.ver-badge {
  font-size: var(--axis);
  font-weight: 600;
  color: var(--muted);
  background: var(--soft);
  border: 1px solid var(--rule);
  border-radius: 5px;
  padding: 2px 7px;
  margin-left: 4px;
}
.diff-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 9px;
  border-radius: 6px;
  background: var(--safe-tint);
  border: 1px solid var(--safe);
  color: var(--safe);
  font-size: var(--axis);
  font-weight: 700;
  white-space: nowrap;
}
.plot-figure.is-traj {
  grid-template-rows: auto minmax(0, 1fr);
  padding: 6px 4px 4px 0;
  min-height: 0;
  overflow: hidden;
}
.plot-figure.is-staged {
  grid-template-rows: auto minmax(0, 1fr);
  padding: 6px 12px 26px 44px;
  min-height: 0;
}
.plot-figure.is-staged .stage-bar {
  margin-left: -44px;
  margin-right: -12px;
  margin-bottom: 24px;
}
.stage-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 5px;
  margin-bottom: 4px;
  border-bottom: 1px solid var(--rule);
  flex-wrap: wrap;
}
.stage-tabs {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.stage-tab {
  position: relative;
  border: 1px solid transparent;
  background: transparent;
  color: var(--muted);
  font: 600 var(--small)/1.2 var(--font);
  padding: 5px 10px;
  border-radius: 6px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.stage-tab:hover { color: var(--ink); background: var(--soft); }
.stage-tab.active {
  color: var(--ink);
  background: var(--soft);
  border-color: var(--outline);
}
.stage-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--hot);
  display: inline-block;
}
.stage-dot.ok { background: var(--safe); }
.stage-right {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.scale-note-lbl {
  font-size: var(--axis);
  color: var(--quiet);
  white-space: nowrap;
}
.traj-wrap {
  width: 100%;
  height: 100%;
  min-height: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.traj-svg {
  width: 100%;
  flex: 1 1 auto;
  min-height: 0;
  max-height: 205px;
  display: block;
}
.traj-meta-bar {
  margin-top: 4px;
  padding: 4px 8px;
  border-radius: 6px;
  background: var(--soft);
  border: 1px solid var(--rule);
  font-size: var(--axis);
  color: var(--muted);
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  justify-content: space-between;
  flex-shrink: 0;
}
.orca-action-card {
  border: 1px solid var(--outline);
  border-left: 3px solid var(--hot);
  background: var(--soft);
  border-radius: 7px;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.orca-action-card.is-warn { border-left-color: var(--amber); }
.orca-action-lead {
  font-size: var(--small);
  font-weight: 600;
  color: var(--ink);
  line-height: 1.35;
}
.orca-path-box {
  font-size: var(--axis);
  color: var(--brand-blue);
  background: var(--panel);
  border: 1px solid var(--rule);
  border-radius: 5px;
  padding: 5px 8px;
}
.orca-setting-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  background: var(--panel);
  border: 1px solid var(--rule);
  border-radius: 5px;
  padding: 5px 9px;
  font-size: var(--axis);
}
.orca-setting-name { font-weight: 600; color: var(--ink); }
.orca-setting-val { display: inline-flex; align-items: center; gap: 5px; font-weight: 700; }
.orca-val-old { color: var(--quiet); text-decoration: line-through; font-weight: 400; }
.orca-val-new { color: var(--safe); }
.orca-action-note {
  font-size: var(--axis);
  color: var(--muted);
  line-height: 1.35;
}
.formula-details {
  margin-top: 2px;
  font-size: var(--axis);
  color: var(--muted);
}
.formula-details summary {
  cursor: pointer;
  font-weight: 600;
  color: var(--brand-blue);
}
.formula-eq {
  margin-top: 4px;
  padding: 5px 8px;
  border-radius: 5px;
  background: var(--panel);
  border: 1px solid var(--rule);
  font-size: var(--axis);
  color: var(--body);
}

/* ================= MINI FICHA PDF (1 HOJA CARTA · ESTILO pdf_estilo.py) ================= */
#print-sheet { display: none; }
@media print {
  @page { size: letter portrait; margin: 11mm 12mm; }
  html, body { background: #ffffff !important; color: #14171C !important; height: auto !important; min-height: 0 !important; }
  #app-shell { display: none !important; }
  #print-sheet {
    display: block !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    color: #14171C; background: #ffffff; font-size: 9.5pt; line-height: 1.35;
  }
  .ps-header {
    display: flex; justify-content: space-between; align-items: center;
    padding-bottom: 8px; border-bottom: 2.5px solid #1E5BC6; margin-bottom: 10px;
  }
  .ps-brand { display: flex; align-items: center; gap: 10px; }
  .ps-title { font-size: 13.5pt; font-weight: 800; color: #14171C; letter-spacing: -0.02em; }
  .ps-sub { font-size: 8.2pt; color: #526071; }
  .ps-meta { text-align: right; font-size: 8pt; color: #526071; font-family: ui-monospace, Consolas, monospace; }
  .ps-banner { padding: 8px 11px; border-radius: 6px; margin-bottom: 10px; border-left: 4px solid #1E5BC6; background: #F4F6F9; }
  .ps-banner.ok { border-left-color: #15803D; background: #ECFDF5; }
  .ps-banner.warn { border-left-color: #E8710A; background: #FFF7ED; }
  .ps-banner.err { border-left-color: #DC2626; background: #FEF2F2; }
  .ps-kpis { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 10px; }
  .ps-kpi { background: #F4F6F9; border: 1px solid #DCE2EA; border-radius: 6px; padding: 7px 9px; }
  .ps-kpi-k { font-size: 7.4pt; font-weight: 700; text-transform: uppercase; color: #526071; letter-spacing: 0.04em; }
  .ps-kpi-v { font-size: 12.5pt; font-weight: 800; color: #14171C; margin-top: 2px; font-family: ui-monospace, Consolas, monospace; }
  .ps-kpi-s { font-size: 7.4pt; color: #526071; margin-top: 1px; }
  .ps-sec-title { font-size: 8.5pt; font-weight: 800; text-transform: uppercase; letter-spacing: 0.05em; color: #1E5BC6; margin: 10px 0 5px; }
  .ps-chart-box { border: 1px solid #DCE2EA; border-radius: 6px; padding: 6px 8px; background: #ffffff; }
  .ps-table { width: 100%; border-collapse: collapse; font-size: 8.4pt; margin-top: 3px; }
  .ps-table th { text-align: left; padding: 5px 7px; background: #14171C; color: #ffffff; font-weight: 700; font-size: 7.6pt; text-transform: uppercase; letter-spacing: 0.03em; }
  .ps-table td { padding: 5px 7px; border-bottom: 1px solid #E2E8F0; vertical-align: top; }
  .ps-table tr:nth-child(even) td { background: #F8FAFC; }
  .ps-tag { display: inline-block; padding: 1px 5px; border-radius: 3px; font-size: 7.2pt; font-weight: 700; font-family: ui-monospace, Consolas, monospace; background: #E2E8F0; color: #14171C; }
  .ps-tag.ok { background: #DCFCE7; color: #166534; }
  .ps-tag.warn { background: #FFEDD5; color: #C2410C; }
  .ps-tag.err { background: #FEE2E2; color: #991B1B; }
  .ps-footer { margin-top: 10px; padding-top: 8px; border-top: 1.5px solid #DCE2EA; display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 7.6pt; color: #526071; }
  .ps-foot-box { background: #F4F6F9; border-radius: 5px; padding: 6px 8px; border: 1px solid #E2E8F0; }
}
</style>
</head>
<body>
<div id="app-shell" class="app-shell skin-macos27">
  <div class="app-frame">

    <!-- 1. BARRA SUPERIOR MINIMALISTA (1 SOLA FILA) -->
    <header class="flex spread top-header">
      <div class="flex header-left">
        <div class="flex identity">
          <span class="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 100 100" width="34" height="34" fill="none">
              <path d="M4,12 Q4,4 12,4 H42 V16 H17 V27 H4 Z" fill="currentColor"/>
              <rect x="19" y="18" width="10" height="9" fill="var(--brand-blue)"/>
              <rect x="31" y="18" width="11" height="9" fill="var(--brand-blue)"/>
              <path d="M45,4 H68 Q75,4 75,11 V17 H60 V27 H45 Z" fill="currentColor"/>
              <path d="M4,30 H32 V55 H17 V67 H4 Z" fill="currentColor"/>
              <path d="M35,45 H60 V57 H75 V62 Q75,67 70,67 H60 L67,79 H53 L45,67 H19 V57 H45 V55 H35 Z" fill="currentColor"/>
              <rect x="63" y="20" width="12" height="16" fill="var(--brand-blue)"/>
              <rect x="63" y="38" width="12" height="16" fill="var(--brand-blue)"/>
              <path d="M77,20 H84 Q90,20 90,26 V48 Q90,54 84,54 H77 Z" fill="var(--brand-blue)"/>
              <rect x="4" y="70" width="13" height="26" fill="currentColor"/>
              <path d="M19,70 H32 V90 Q32,96 26,96 H19 Z" fill="currentColor"/>
              <circle cx="79" cy="79" r="18" fill="var(--brand-green)"/>
              <path d="M71.5,79.5 L76.8,84.8 L87.2,73.5" stroke="#ffffff" stroke-width="5.2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </span>
          <span>Replix <span class="brand-accent">Check</span></span>
          <span id="brand-version" class="ver-badge mono">v0.4.1</span>
        </div>
        <i class="sep"></i>
        <span class="flex file-chip" id="file-chip">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2.5H6a2 2 0 0 0-2 2v15a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8.5zM14 2.5v6h6M8 13h8m-8 4h5"/></svg>
          <span id="live-status" class="file-name"></span>
        </span>
      </div>

      <div class="flex tools">
        <span id="orca-actions" class="flex hidden">
          <button id="btn-gcode-orca" type="button" class="ui-btn" onclick="abrirSelectorGcode()">
            <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 18V6a2 2 0 0 1 2-2h5l2.5 3h6a2 2 0 0 1 2 2v1M2.5 18l2.6-7a1.5 1.5 0 0 1 1.4-1h14.2a1.2 1.2 0 0 1 1.1 1.6l-2.5 6.9a2 2 0 0 1-1.9 1.3H4.2A1.7 1.7 0 0 1 2.5 18Z"/></svg>
            <span id="lbl-open-gcode"></span>
          </button>
        </span>
        <input id="in-orca-gcode" type="file" accept=".gcode,.gco,.gz" class="hidden" onchange="orcaSubirArchivo(this, 'cargar_gcode')" />
        <input id="in-orca-csv" type="file" accept=".csv,.gz" class="hidden" onchange="orcaSubirArchivo(this, 'cargar_csv')" />

        <button id="b-pdf" type="button" class="ui-btn" onclick="exportarPdf()">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 2.8v12.4m-5-5 5 5 5-5M4 15v3.4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V15"/></svg>
          <span>PDF</span>
        </button>

        <button id="b-options" type="button" class="ui-btn" onclick="toggleOptions(event)">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9.6 3 .4-1h4l.8 2.8 2 .9 2.6-1.3 2 3.5-2.2 2.1v4l2.2 2.1-2 3.5-2.6-1.3-2 .9L14 22h-4l-.8-2.8-2-.9-2.6 1.3-2-3.5L4.8 14v-4L2.6 7.9l2-3.5 2.6 1.3 2-.9Z"/><circle cx="12" cy="12" r="3.4"/></svg>
          <span id="lbl-options"></span>
        </button>
      </div>
    </header>

    <!-- 2. BARRA DE HARDWARE Y CONTEXTO -->
    <section class="flex spread summary-bar" aria-label="Datos de impresión">
      <div class="flex machine-cluster">
        <span class="flex summary-item model-item">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="2.5" width="18" height="19" rx="2"/><path d="M3 7h18M9 7v3l3 3 3-3V7M6.5 17.5h11M9 17.5v-2.4h6v2.4"/></svg>
          <span id="hw-printer" class="model-txt"></span>
        </span>
        <i class="sep"></i>
        <span id="hw-nozzle" class="summary-item"></span>
        <i class="sep"></i>
        <span class="flex summary-item">
          <span id="hw-swatches" class="swatches"></span>
          <span id="hw-material" class="mat-txt"></span>
        </span>
      </div>
      <div class="flex duration-cluster">
        <span id="hw-diff-chip" class="diff-chip hidden"></span>
        <span id="hw-layers-wrap" class="flex summary-item">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m12 2 10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5"/></svg>
          <span id="hw-layers"></span>
        </span>
        <span id="hw-time-wrap" class="flex summary-item">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.4"/><path d="M12 6.3V12l3.9 2.5"/></svg>
          <span id="hw-time"></span>
        </span>
      </div>
    </section>

    <!-- 3. CUERPO PRINCIPAL: DIAGNÓSTICO + GRÁFICA | REVISIÓN FÍSICA -->
    <main class="main-split">
      <section class="diagnosis" aria-labelledby="hero-h1">
        <div class="diag-head">
          <div id="demo-bar" class="demo-bar hidden" role="region" aria-label="Modo demostración">
            <span id="demo-bar-lbl" class="demo-bar-lbl"></span>
            <button id="demo-btn-1" type="button" class="demo-pill" onclick="abrirDemo('by_object_14_4')"></button>
            <button id="demo-btn-2" type="button" class="demo-pill" onclick="abrirDemo('asa_max_flow_csv')"></button>
            <button id="demo-btn-exit" type="button" class="demo-pill exit" onclick="salirDemo()"></button>
          </div>
          <div class="status-row">
            <p id="diag-status" class="flex status"></p>
            <div id="chart-mode-pills" class="mode-switch hidden">
              <button id="cm-thermal" type="button" class="mode-pill" onclick="setChartMode('thermal')"></button>
              <button id="cm-flow" type="button" class="mode-pill" onclick="setChartMode('flow')"></button>
            </div>
          </div>
          <h1 id="hero-h1" class="hero-title"></h1>
          <p id="hero-finding" class="finding"></p>
          <p id="hero-advice" class="flex advice"></p>
        </div>

        <figure id="plot-figure" class="plot-figure" aria-label="Curva de flujo o proceso">
          <div id="stage-bar" class="stage-bar hidden">
            <div class="stage-tabs" role="tablist">
              <button id="st-traj" type="button" class="stage-tab" role="tab" onclick="setStageTab('traj')"></button>
              <button id="st-flow" type="button" class="stage-tab" role="tab" onclick="setStageTab('flow')"></button>
            </div>
            <div class="stage-right">
              <span id="scale-note" class="scale-note-lbl hidden"></span>
              <div id="stage-sub-pills" class="mode-switch hidden">
                <button id="sub-a" type="button" class="mode-pill" onclick="setStageSub('a')"></button>
                <button id="sub-b" type="button" class="mode-pill" onclick="setStageSub('b')"></button>
              </div>
            </div>
          </div>
          <div id="plot-box" class="plot-box"></div>
        </figure>

        <div class="bottom-actions">
          <div id="margin-triangle" class="margin-triangle hidden" aria-label="Triángulo de margen operativo"></div>
          <div id="vernier-strip" class="vernier-strip hidden">
            <label for="vernier-sl" id="lbl-vernier" class="vernier-lbl"></label>
            <input id="vernier-sl" type="range" class="vernier-sl" min="0" max="16.5" step="0.1" oninput="onHeightInput(this.value)" />
            <input id="height-num" type="number" class="margin-in height-in mono" min="0" max="16.5" step="0.1" placeholder="0.0" aria-label="Z mm" oninput="onHeightInput(this.value)" />
            <span class="height-unit mono">mm</span>
            <span id="height-origin" class="origin-tag is-measured"></span>
            <button id="height-clear" type="button" class="clear-btn hidden" onclick="clearHeight()" aria-label="Limpiar altura">×</button>
            <span id="vernier-val" class="vernier-val mono hidden">—</span>
            <span id="vernier-caps" class="vernier-caps mono"></span>
          </div>
          <div id="actions-row" class="flex actions-row">
            <button id="btn-nozzle" type="button" class="copy-btn hidden" aria-expanded="false" aria-controls="nozzle-tip" onclick="toggleNozzle()"></button>
            <div id="nozzle-tip" class="nozzle-tip hidden" role="status"></div>
            <div id="goal-pills" class="mode-switch hidden" role="group">
              <button id="btn-gq" type="button" class="mode-pill" onclick="setGoal('quality')"></button>
              <button id="btn-gs" type="button" class="mode-pill" onclick="setGoal('speed')"></button>
            </div>
            <label id="margin-wrap" class="margin-wrap hidden" for="pct-margin">
              <span id="lbl-margin"></span>
              <input id="pct-margin" class="margin-in mono" type="number" min="50" max="95" step="1" value="86" oninput="onMarginInput(this.value)" />%
            </label>
            <span id="margin-conv-note" class="conv-note hidden"></span>
            <button id="btn-copy" type="button" class="copy-btn" onclick="copyOrca()">
              <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="8.3" y="8.3" width="13" height="13" rx="2.3"/><path d="M15.7 5V4.9a2.2 2.2 0 0 0-2.2-2.2H4.9a2.2 2.2 0 0 0-2.2 2.2v8.6a2.2 2.2 0 0 0 2.2 2.2H5"/></svg>
              <span id="copy-label" aria-live="polite"></span>
            </button>
            <p id="action-hint" class="hint"></p>
          </div>
        </div>
      </section>

      <aside class="side-col" aria-label="Revisión física">
        <section id="sec-orca-action" class="side-section hidden">
          <h2 class="flex side-h2"><span id="lbl-orca-action"></span> <span id="orig-orca-action" class="origin-tag">G-CODE</span></h2>
          <div id="box-orca-action"></div>
        </section>

        <hr id="hr-orca-action" class="side-hr hidden" />

        <section id="sec-height-report" class="side-section hidden">
          <h2 class="flex side-h2"><span id="lbl-height-report"></span> <span id="badge-height-report" class="count-pill"></span></h2>
          <div id="height-obj-picker" class="obj-picker hidden"></div>
          <p id="height-report-summary" class="height-report-summary"></p>
          <ul id="list-height-changes" class="height-report-list"></ul>
        </section>

        <hr id="hr-height-report" class="side-hr hidden" />

        <section id="sec-telemetry" class="side-section hidden">
          <h2 class="flex side-h2"><span id="lbl-telemetry"></span></h2>
          <ul id="list-telemetry" class="clean-list"></ul>
        </section>

        <hr id="hr-telemetry" class="side-hr hidden" />

        <section id="sec-findings" class="side-section">
          <h2 class="flex side-h2"><span id="lbl-findings"></span> <span id="cnt-findings" class="count-pill">0</span></h2>
          <ul id="list-findings" class="clean-list"></ul>
          <button id="btn-more-findings" type="button" class="ui-btn more-findings-btn hidden" onclick="toggleMoreFindings()"></button>
        </section>

        <hr id="hr-findings" class="side-hr" />

        <section id="sec-missing" class="side-section">
          <h2 class="flex side-h2"><span id="lbl-missing"></span> <span id="cnt-missing" class="count-pill">0</span></h2>
          <ul id="list-missing" class="clean-list unknown"></ul>
        </section>

        <hr id="hr-chips" class="side-hr" />

        <dl id="quick-chips" class="phys-dl" aria-label="Parámetros físicos"></dl>
      </aside>
    </main>

    <!-- 4. PIE DISCRETO -->
    <footer class="flex spread app-footer">
      <button type="button" class="limits-trigger" onclick="toggleLimits(event)">
        <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4.5" y="10.2" width="15" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3M12 15v2"/></svg>
        <span id="foot-left"></span>
      </button>
      <button id="foot-comm" type="button" class="flex foot-brand" onclick="toggleComm()" aria-haspopup="dialog" aria-controls="community-panel">
        <span>Replix Core</span><i class="foot-dot"></i><b>3DREPLIX®</b>
        <span class="foot-location"><i class="foot-dot"></i><span id="foot-loc"></span></span>
        <i class="foot-dot"></i><span id="foot-comm-label"></span>
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round" aria-hidden="true"><path d="M3 4h18v13H10l-6 4v-4H3zM7 9h10M7 13h6"/></svg>
      </button>
    </footer>
  </div>

  <!-- MENÚ FLOTANTE DE OPCIONES (PERFIL, CSV, COMUNIDAD, GUÍA, TEMA, ESTILO, IDIOMA) -->
  <div id="options-menu" class="options-menu hidden" onclick="event.stopPropagation()">
    <ul class="opt-list">
      <li id="opt-li-prof" class="hidden">
        <button id="btn-prof-orca" type="button" class="opt-item" onclick="orcaLeerPerfil(); cerrarMenus();">
          <span id="lbl-opt-prof"></span>
          <span class="opt-sub">OrcaSlicer</span>
        </button>
      </li>
      <li id="opt-li-csv" class="hidden">
        <button id="btn-csv-orca" type="button" class="opt-item" onclick="abrirSelectorCsv(); cerrarMenus();">
          <span id="lbl-opt-csv"></span>
          <span id="lbl-opt-csv-sub" class="opt-sub"></span>
        </button>
      </li>
      <li id="opt-li-dock" class="hidden">
        <button id="btn-dock-orca" type="button" class="opt-item" onclick="orcaAbrirDock(); cerrarMenus();">
          <span id="lbl-opt-dock"></span>
          <span class="opt-sub">296 px</span>
        </button>
      </li>
      <li>
        <button id="b-demo" type="button" class="opt-item" onclick="abrirDemo('by_object_14_4'); cerrarMenus();">
          <span id="lbl-opt-demo"></span>
          <span id="lbl-opt-demo-sub" class="opt-sub"></span>
        </button>
      </li>
      <li>
        <button id="b-comm" type="button" class="opt-item" onclick="toggleComm()">
          <span id="lbl-opt-comm"></span>
          <span class="opt-sub">Offline</span>
        </button>
      </li>
      <li>
        <button id="b-guide" type="button" class="opt-item" onclick="toggleGuide()">
          <span id="lbl-opt-guide"></span>
          <span class="opt-sub">3 pasos</span>
        </button>
      </li>
    </ul>
    <hr class="side-hr" style="margin-block:8px;" />
    <div class="opt-row">
      <span id="lbl-opt-mode"></span>
      <div class="opt-seg">
        <button id="b-dark" type="button" class="opt-pill" onclick="setModo('dark')"></button>
        <button id="b-light" type="button" class="opt-pill" onclick="setModo('light')"></button>
      </div>
    </div>
    <div class="opt-row">
      <span id="lbl-opt-style"></span>
      <div class="opt-seg">
        <button id="b-macos27" type="button" class="opt-pill" onclick="setEstilo('macos27')">Replix</button>
        <button id="b-win11" type="button" class="opt-pill" onclick="setEstilo('win11')">Win 11</button>
        <button id="b-orca" type="button" class="opt-pill" onclick="setEstilo('orca')">Orca</button>
      </div>
    </div>
    <div class="opt-row">
      <span id="lbl-opt-lang"></span>
      <div class="opt-seg">
        <button id="b-lang-es" type="button" class="opt-pill" onclick="setLang('es')">ES</button>
        <button id="b-lang-en" type="button" class="opt-pill" onclick="setLang('en')">EN</button>
      </div>
    </div>
  </div>

  <!-- TIP SUTIL (ACTIVAR SLICING PIPELINE 1 VEZ SIN POPUPS) -->
  <div id="pipe-tip" class="pipe-tip hidden">
    <span id="pipe-tip-txt"></span>
    <button type="button" class="ui-btn" style="height:28px;padding-inline:10px;" onclick="cerrarPipeTip()">✕</button>
  </div>

  <!-- POPOVER DE EVIDENCIA Y LÍMITES -->
  <div id="limits-popover" class="limits-popover hidden" onclick="event.stopPropagation()">
    <div class="flex spread" style="margin-bottom:8px;">
      <strong id="lbl-limits-title" style="color:var(--ink);"></strong>
      <button type="button" class="ui-btn" style="height:26px;padding-inline:8px;" onclick="cerrarMenus()">✕</button>
    </div>
    <div id="limits-content"></div>
  </div>

  <!-- MODAL GUÍA -->
  <div id="guide-panel" class="drawer-backdrop hidden" onclick="toggleGuide()">
    <section class="drawer-panel" onclick="event.stopPropagation()">
      <div class="flex spread" style="gap:10px;">
        <div>
          <strong id="g-title" style="font-size:16.5px;"></strong>
          <div id="g-sub" style="font-size:13px;color:var(--muted);margin-top:2px;"></div>
        </div>
        <button type="button" class="ui-btn" onclick="toggleGuide()">✕</button>
      </div>
      <div id="g-steps" class="guide-grid"></div>
    </section>
  </div>

  <!-- MODAL COMUNIDAD (100 % OFFLINE · LOW RISK) -->
  <div id="community-panel" class="drawer-backdrop hidden" onclick="toggleComm()">
    <section class="drawer-panel" role="dialog" aria-modal="true" aria-labelledby="c-title" onclick="event.stopPropagation()">
      <div class="flex spread" style="gap:10px;">
        <div>
          <strong id="c-title" style="font-size:16.5px;"></strong>
          <div id="c-sub" style="font-size:13px;color:var(--muted);margin-top:2px;"></div>
        </div>
        <button id="close-comm" type="button" class="ui-btn" onclick="toggleComm()">✕</button>
      </div>
      <div class="comm-grid">
        <div class="comm-box">
          <div style="font-size:14px;font-weight:700;" id="c-left-h"></div>
          <div style="font-size:12.5px;color:var(--muted);line-height:1.45;" id="c-left-desc"></div>
          <div>
            <div style="font-size:12px;font-weight:700;color:var(--muted);margin-bottom:5px;" id="c-out-lbl"></div>
            <div id="c-outcomes" style="display:flex;flex-wrap:wrap;gap:5px;"></div>
          </div>
          <div>
            <label for="c-wish" style="display:block;font-size:12px;font-weight:700;color:var(--muted);margin-bottom:5px;" id="c-wish-lbl"></label>
            <input id="c-wish" class="comm-input" type="text" maxlength="200" oninput="onWishInput(this.value)" />
          </div>
          <pre id="c-json-preview" class="comm-json mono"></pre>
          <div style="display:flex;flex-wrap:wrap;align-items:center;gap:8px;">
            <button id="c-btn-copy" type="button" class="copy-btn" style="height:34px;font-size:13px;" onclick="copiarAporteJson()"></button>
            <button id="c-btn-dl" type="button" class="ui-btn" onclick="descargarAporteJson()"></button>
            <span id="c-feedback" class="mono" style="font-size:12px;color:var(--safe);"></span>
          </div>
        </div>

        <div class="comm-box" style="justify-content:space-between;">
          <div style="display:flex;flex-direction:column;gap:9px;">
            <div style="font-size:14px;font-weight:700;" id="c-right-h"></div>
            <div style="font-size:12.5px;color:var(--muted);line-height:1.45;" id="c-right-desc"></div>
            <div class="contact-row">
              <div>
                <div style="font-size:12px;color:var(--muted);font-weight:700;" id="c-ig-lbl"></div>
                <div class="mono" style="font-size:14px;font-weight:700;">@3dreplix</div>
              </div>
              <button class="ui-btn" style="height:30px;" onclick="copiarContacto('@3dreplix', this)" id="c-copy-ig"></button>
            </div>
            <div class="contact-row">
              <div>
                <div style="font-size:12px;color:var(--muted);font-weight:700;" id="c-mail-lbl"></div>
                <div class="mono" style="font-size:14px;font-weight:700;">benjamin@3dreplix.com</div>
              </div>
              <button class="ui-btn" style="height:30px;" onclick="copiarContacto('benjamin@3dreplix.com', this)" id="c-copy-mail"></button>
            </div>
            <div class="contact-row">
              <div>
                <div style="font-size:12px;color:var(--muted);font-weight:700;" id="c-web-lbl"></div>
                <div class="mono" style="font-size:14px;font-weight:700;">3dreplix.com</div>
              </div>
              <button class="ui-btn" style="height:30px;" onclick="copiarContacto('3dreplix.com', this)" id="c-copy-web"></button>
            </div>
          </div>
          <div style="font-size:12px;color:var(--muted);padding-top:8px;border-top:1px solid var(--rule);line-height:1.45;" id="c-privacy"></div>
        </div>
      </div>
    </section>
  </div>
</div>

<!-- HOJA DE IMPRESIÓN / MINI FICHA PDF (1 HOJA CARTA · ESTILO pdf_estilo.py) -->
<section id="print-sheet" aria-hidden="true"></section>

<script>
let DATOS = __DATOS_JSON__;
const DEMOS_TALLER = __DEMOS_JSON__;

const SVG_IC = {
  warn: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.3 4.2a1.95 1.95 0 0 1 3.4 0l8.2 14.1a1.95 1.95 0 0 1-1.7 2.9H3.8a1.95 1.95 0 0 1-1.7-2.9zM12 9v4.8M12 17h.01"/></svg>',
  ok: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.2"/><path d="M8.5 12.2 11 14.7 15.8 9.6"/></svg>',
  info: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.2"/><path d="M12 16v-4.5M12 8h.01"/></svg>',
  advice: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 4v8a2 2 0 0 0 2 2h14m-5-5 5 5-5 5"/></svg>',
  thermo: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 13.2V5a3 3 0 0 1 6 0v8.2a5 5 0 1 1-6 0Z"/><path d="M12 10v7"/><circle cx="12" cy="17" r="1" fill="currentColor"/></svg>',
  fan: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="2.25"/><path transform="rotate(0 12 12)" d="M10.1 10.7C6.8 6.1 9 2.3 13.4 2.3c3.1 0 4 1.7 2.4 3.6-1.5 1.8-2.2 2.6-2.1 4.6"/><path transform="rotate(120 12 12)" d="M10.1 10.7C6.8 6.1 9 2.3 13.4 2.3c3.1 0 4 1.7 2.4 3.6-1.5 1.8-2.2 2.6-2.1 4.6"/><path transform="rotate(240 12 12)" d="M10.1 10.7C6.8 6.1 9 2.3 13.4 2.3c3.1 0 4 1.7 2.4 3.6-1.5 1.8-2.2 2.6-2.1 4.6"/></svg>',
  gauge: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 19a9.5 9.5 0 1 1 16 0ZM12 14l5-6M5.5 11l1.3.5M9 6.8l.6 1.2"/><circle cx="12" cy="14" r="1" fill="currentColor"/></svg>',
  nozzle: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v5l-4 7v4l-2 2-2-2v-4L6 8V3z"/><line x1="6" y1="8" x2="18" y2="8"/></svg>',
  flow: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="22 12 18 12 15 20 9 4 6 12 2 12"/></svg>',
  clock: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.2"/><path d="M12 6.5V12l3.8 2.4"/></svg>',
  missing: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9.35" stroke-dasharray="2.8 3.075"/><path d="M9.5 12h5"/></svg>',
  folder: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 18V6a2 2 0 0 1 2-2h5l2.5 3h6a2 2 0 0 1 2 2v1M2.5 18l2.6-7a1.5 1.5 0 0 1 1.4-1h14.2a1.2 1.2 0 0 1 1.1 1.6l-2.5 6.9a2 2 0 0 1-1.9 1.3H4.2A1.7 1.7 0 0 1 2.5 18Z"/></svg>',
  zap: '<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>'
};

const SVG_IMPRESORA_RESPALDO = `<svg viewBox="0 0 120 120" width="76%" height="76%" fill="none" style="color:var(--muted);">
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

const NOMBRES_BOQUILLA_ES = {
  "acero_endurecido": "Acero endurecido", "hardened_steel": "Acero endurecido",
  "laton": "Latón", "brass": "Latón",
  "acero_inoxidable": "Acero inoxidable", "stainless_steel": "Acero inoxidable",
  "carburo_tungsteno": "Carburo de tungsteno", "alto_flujo": "Alto flujo",
  "no declarada": "Sin material", "sin material": "Sin material", "declarada": "Sin material"
};
const NOMBRES_BOQUILLA_EN = {
  "acero_endurecido": "Hardened steel", "hardened_steel": "Hardened steel",
  "laton": "Brass", "brass": "Brass",
  "acero_inoxidable": "Stainless steel", "stainless_steel": "Stainless steel",
  "carburo_tungsteno": "Tungsten carbide", "alto_flujo": "High flow",
  "no declarada": "Material unset", "sin material": "Material unset", "declarada": "Material unset"
};

const I18N = {
  es: {
    openGcode: "Abrir G-code",
    optionsBtn: "Opciones",
    optProf: "Leer perfil vivo",
    optCsv: "Adjuntar CSV real",
    optCsvSub: "Opcional",
    optComm: "Comunidad 3DREPLIX®",
    optGuide: "Guía rápida",
    optMode: "Tema",
    optStyle: "Estilo",
    optLang: "Idioma",
    darkLbl: "Oscuro",
    lightLbl: "Claro",
    nozzleLbl: "Boquilla",
    layersWord: "capas",
    withExtrusion: "con extrusión",
    noLayersYet: "Sin G-code aún",
    statusFix: "Corrige antes de imprimir",
    statusCheck: "Revisar antes de imprimir",
    statusOk: "Pre-vuelo correcto",
    statusProfile: "Perfil activo · Aún sin G-code",
    statusProfileRisk: "Perfil activo · Corrige antes de laminar",
    statusMaxFlow: "Calibración · Flujo máximo",
    statusLayer2: "G-code vs. Telemetría CSV",
    heroFlowHigh: "Flujo por encima del límite declarado",
    heroFlowNear: "Flujo en el techo del perfil",
    heroOkTitle: "Sin conflictos en lo revisado",
    heroProfileOk: "Listo para revisar tu laminado",
    stageTraj: "Trayectorias",
    stageFlow: "Flujo y tiempo",
    projXZ: "Alzado X-Z",
    projXY: "Capa 1 X-Y",
    scaleMag: "Escala vertical ampliada",
    subFlow: "Flujo (mm³/s)",
    subDt: "Tiempo extrusión (s)",
    orcaActionH: "Qué revisar en OrcaSlicer",
    optDock: "Abrir panel rápido",
    originSelected: "SELECCIONADA",
    slotNoLimTitle: "Límite de flujo del filamento",
    slotNoLimSub: "Sin declarar",
    formulaBtn: "Ver fórmula",
    findingFlowTpl: "Pico de <strong>{pico} mm³/s</strong> en {capas}, dentro de tu límite de <strong>{lim} mm³/s</strong>.",
    findingFlowOverTpl: "Pico de <strong>{pico} mm³/s</strong> en {capas}, por encima del límite declarado de <strong>{lim} mm³/s</strong>.",
    findingFlowCappedTpl: "Pico de <strong>{pico} mm³/s</strong> (Orca topa velocidad cerca del límite de <strong>{lim} mm³/s</strong> en {n} capas).",
    findingLayerSingle: "la <strong>capa {a}</strong>",
    findingLayerRange: "las <strong>capas {a}–{b}</strong>",
    adviceFlow: "<b>Revisa el límite por slot</b> o scripts de posprocesado que puedan alterar velocidades.",
    adviceFlowOk: "<b>Dentro del perfil:</b> el flujo del G-code corre debajo del techo configurado.",
    adviceFlowCapped: "<b>Techo activo:</b> si quieres imprimir más rápido, valida tu boquilla con Calibration → Max Flowrate.",
    adviceProfileOk: "<b>Siguiente paso:</b> lamina una pieza en OrcaSlicer o abre un .gcode para revisar traslados y flujo.",
    limitLabel: "Límite perfil",
    cleanCeiling: "Tope sano",
    goalBase: "del tope sano",
    marginLbl: "Objetivo",
    convEditable: "Convención editable",
    inspectHeightLbl: "¿Falló a una altura?",
    originMeasured: "MEDIDO",
    originDeclared: "DECLARADO",
    originGcode: "G-CODE",
    originDerived: "DERIVADO",
    originNA: "Sin medir",
    notMeasurable: "Sin medir",
    clearHeightAria: "Limpiar altura",
    mtProfile: "Perfil",
    mtGcode: "G-code",
    mtYours: "Tu prueba",
    mtNearCap: "del tiempo ≥ 85 %",
    mtMargin: "Margen",
    mtCalibSummary: "Calibración",
    mtCalibRec: "Inicial rec.",
    mtMeasuredPh: "—",
    hrTitle: "Qué cambió cerca de {z}\u00a0mm",
    hrLayers: "capas {a}–{b}",
    hrEmpty: "El G-code no cambió de forma relevante en estas capas; revisa causa mecánica o de filamento (agarre del extrusor, atasco parcial o humedad).",
    hrOneChange: "1 cambio observable cerca de Z = {z} mm (capas {a}–{b}).",
    hrManyChanges: "{n} cambios observables cerca de Z = {z} mm (capas {a}–{b}).",
    hrOutOfRange: "Altura fuera de rango (máx. {z} mm).",
    hrObjLbl: "Pieza",
    optDemo: "Ver recreación del taller",
    optDemoSub: "2 demos",
    demoBarLbl: "Recreación anonimizada basada en un caso del taller",
    demoCase1: "Caso 1: Falla Z / by object",
    demoCase2: "Caso 2: ASA Max Flow + CSV",
    demoExit: "Volver a mis datos",
    demoTryBtn: "Ver recreación del taller",
    moreFindingsTpl: "Ver {n} adicionales",
    lessFindings: "Mostrar menos",
    telemetryH: "Telemetría CSV",
    measureFirst: "Marca la altura de la primera falla para calcular el tope sano.",
    noCleanStep: "Falló el primer escalón. Repite la prueba con un flujo inicial menor.",
    nozzleHelp: "Ver cómo cambiar boquilla",
    nozzleInstall: "Instala físicamente una boquilla de acero endurecido antes de imprimir. Después, en OrcaSlicer selecciona",
    nozzlePath: "Impresora → Extrusor → Tipo de boquilla → Acero endurecido",
    nozzleAdvice: "Cambia la boquilla y actualiza el perfil de OrcaSlicer antes de imprimir.",
    footCommunity: "Comunidad",
    layerAxis: "Capa",
    targetLbl: "Objetivo",
    quality: "Calidad",
    speed: "Velocidad",
    fail: "Falla",
    vernier: "Altura de falla (Vernier)",
    copyLimitPre: "Copiar límite de",
    copyCapPre: "Copiar",
    copyUnit: "mm³/s",
    copyNone: "Copiar ajustes a OrcaSlicer",
    copied: "¡Copiado al portapapeles!",
    copyErr: "Copia bloqueada por navegador",
    hintPaste: "Pégalo en OrcaSlicer y vuelve a laminar.",
    hintVernier: "Desliza hasta la altura donde empezó el defecto en la pieza.",
    emptyTitle: "Perfil detectado · Aún no hay G-code",
    emptyDesc: "Lamina tu pieza en OrcaSlicer para graficar el flujo volumétrico capa por capa y verificar si rebasa tu límite configurado.",
    emptyBtnAuto: "Activar automático al laminar (1 vez)",
    findingsH: "Otros hallazgos",
    findingsEmpty: "Sin otros hallazgos físicos",
    findingsAllOk: "Sin alertas en el perfil ni en el G-code.",
    missingH: "Sin declarar",
    missingEmpty: "Todos los datos clave están declarados.",
    missingNozzleTitle: "Material de boquilla",
    missingNozzleDet: "Necesario para validar desgaste con fibra CF/GF o Glow.",
    missingNozzleDetGen: "Decláralo en OrcaSlicer para validar compatibilidad de material.",
    missingChamberTitle: "Temperatura de cámara para",
    physRetract: "Retracción",
    physLayer: "Altura de capa",
    physBed: "Cama",
    physPa: "PA",
    physFan: "Ventilador",
    chipOff: "Apagado",
    chartTabThermal: "Térmica (CSV)",
    chartTabFlow: "Flujo / Escalones",
    footReadOnly: "Sólo lectura",
    footParams: "parámetros leídos",
    footZeroFake: "100 % offline · Apache-2.0",
    footLoc: "México",
    limitsTitle: "Evidencia, reglas aplicadas y límites (sólo lectura)",
    rulesLbl: "Reglas",
    sessionLbl: "Sesión",
    noCsv: "Sin CSV",
    readingProf: "Leyendo perfil vivo...",
    ready: "Listo",
    pipeTipHtml: "Automático sin popups (1 sola vez): activa <code>Process (Avanzado) → Others → Slicing pipeline → Replix Check</code>; se actualiza al <b>exportar o enviar</b> el G-code (o usa <b>Abrir G-code</b>).",
    guideTitle: "Cómo usar Replix Check (3 pasos)",
    guideSub: "Sólo lectura · 0 permisos extra · nunca modifica tu G-code ni tu impresora",
    guideSteps: [
      { n: "1", tag: "1 vez · 0 popups", title: "Pre-vuelo al exportar o enviar", you: "Activa Process (Avanzado) → Others → Slicing pipeline → Replix Check (al exportar/enviar) o usa Abrir G-code.", app: "Revisa traslados bajos por objeto, compatibilidad de boquilla, cama en multi-material, ventilador constante y PA." },
      { n: "2", tag: "Calibración", title: "Prueba de Flujo Máximo", you: "Lamina Calibration → Max Flowrate y desliza el Vernier a la altura donde inició el defecto.", app: "Calcula el último escalón sano y sugiere un margen editable (70 % o 86 %) listo para copiar a OrcaSlicer." },
      { n: "3", tag: "Opcional · CSV / PDF", title: "G-code vs. Telemetría CSV", you: "Desde Opciones adjunta un CSV de tu impresora (incluye script para Moonraker/Klipper) o imprime hoja PDF.", app: "Compara temperatura real y duración contra el plan para distinguir caídas de calentador vs. zona de fusión." }
    ],
    commTitle: "Comunidad 3DREPLIX® · Sugerencias",
    commSub: "100 % offline · sin internet · Cuautitlán Izcalli, México",
    commLeftH: "1. Resumen anónimo de esta lectura (opcional)",
    commLeftDesc: "Sin nombres de archivo, sin STL ni IPs. Los campos de texto libre pueden contener datos personales si los escribes manualmente.",
    commOutLbl: "¿Cómo salió esta impresión?",
    commOutcomes: [["ok","Salió bien ✓"],["underextrusion","Subextrusión"],["warping","Warping / despegue"],["thermal_drop","Caída térmica"],["other","Otro / sólo pre-vuelo"]],
    commWishLbl: "¿Qué parámetro o falla te gustaría que Replix Check revise?",
    commWishPh: "Ej.: traslados por objeto, tiempo mínimo por capa, retracción en PETG...",
    commCopyBtn: "Copiar JSON anónimo",
    commDlBtn: "Descargar .json",
    commRightH: "2. Contacto directo",
    commRightDesc: "Nacido en el taller 3DREPLIX como la versión abierta y offline de las reglas de pre-vuelo de Replix Core.",
    commIgLbl: "Instagram",
    commMailLbl: "Correo (issues o feedback)",
    commWebLbl: "3DREPLIX / Replix Core",
    commCopyShort: "Copiar",
    commPrivacy: "Sin acceso a internet (Low risk en OrcaCloud). Nada sale de tu PC salvo que tú lo copies o envíes manualmente.",
    compHeater: "Calentador",
    compNozzle: "Boquilla",
    compRhythm: "Duración / Ritmo",
    compEnv: "Perfil / Entorno",
    chartObj: "Objetivo",
    chartLimit: "Límite perfil",
    chartPeak: "Pico",
    chartLayers: "capas",
    chartLayerPrefix: "Capa ",
    chartEmpty: "Abre un archivo G-code para ver la curva de flujo por capa.",
    pdfDocTitle: "REPLIX CHECK · FICHA DE PRE-VUELO",
    pdfDocSub: "Resumen local de G-code y calibración (sólo lectura · impresión vía navegador)",
    pdfKpiFlow: "FLUJO / TOPE",
    pdfKpiProfile: "LÍMITE PERFIL",
    pdfKpiTemp: "PLAN TÉRMICO",
    pdfKpiPhys: "AJUSTES FÍSICOS",
    pdfSecChart: "Curva de flujo / proceso",
    pdfSecTable: "Verificaciones y origen del dato",
    pdfColCheck: "Verificación",
    pdfColStatus: "Estado",
    pdfColVal: "Valor / Hallazgo",
    pdfColOrigin: "Origen",
    pdfFootCheckT: "Replix Check (este reporte)",
    pdfFootCheckB: "Diagnóstico local de pre-vuelo y calibración. Sin firma; no certifica ni garantiza resistencia mecánica.",
    pdfFootCoreT: "Replix Core · 3DREPLIX® (México)",
    pdfFootCoreB: "Versión abierta de las reglas de pre-vuelo de nuestro taller · Cuautitlán Izcalli, México · 3dreplix.com · @3dreplix"
  },
  en: {
    openGcode: "Open G-code",
    optionsBtn: "Options",
    optProf: "Read live profile",
    optCsv: "Attach print CSV",
    optCsvSub: "Optional",
    optComm: "3DREPLIX® Community",
    optGuide: "Quick guide",
    optMode: "Theme",
    optStyle: "Style",
    optLang: "Language",
    darkLbl: "Dark",
    lightLbl: "Light",
    nozzleLbl: "Nozzle",
    layersWord: "layers",
    withExtrusion: "with extrusion",
    noLayersYet: "No G-code yet",
    statusFix: "Fix before printing",
    statusCheck: "Review before printing",
    statusOk: "Pre-flight passed",
    statusProfile: "Active profile · No G-code yet",
    statusProfileRisk: "Active profile · Fix before slicing",
    statusMaxFlow: "Calibration · Max Flowrate",
    statusLayer2: "G-code vs. Printer CSV",
    heroFlowHigh: "Flow exceeds declared profile cap",
    heroFlowNear: "Flow riding profile cap",
    heroOkTitle: "No conflicts in checked items",
    heroProfileOk: "Ready to check your slice",
    stageTraj: "Toolpaths",
    stageFlow: "Flow & time",
    projXZ: "Elevation X-Z",
    projXY: "Layer 1 X-Y",
    scaleMag: "Vertical scale magnified",
    subFlow: "Flow (mm³/s)",
    subDt: "Extrusion time (s)",
    orcaActionH: "What to check in OrcaSlicer",
    optDock: "Open quick panel",
    originSelected: "SELECTED",
    slotNoLimTitle: "Filament flow limit",
    slotNoLimSub: "Not set",
    formulaBtn: "Show formula",
    findingFlowTpl: "Peak of <strong>{pico} mm³/s</strong> on {capas}, within your <strong>{lim} mm³/s</strong> profile cap.",
    findingFlowOverTpl: "Peak of <strong>{pico} mm³/s</strong> on {capas}, above the declared <strong>{lim} mm³/s</strong> cap.",
    findingFlowCappedTpl: "Peak of <strong>{pico} mm³/s</strong> (Orca caps speed near <strong>{lim} mm³/s</strong> on {n} layers).",
    findingLayerSingle: "<strong>layer {a}</strong>",
    findingLayerRange: "<strong>layers {a}–{b}</strong>",
    adviceFlow: "<b>Check per-slot limits</b> or post-processing scripts that may override volumetric speed.",
    adviceFlowOk: "<b>Within profile cap:</b> sliced volumetric flow stays below your configured limit.",
    adviceFlowCapped: "<b>Flow-capped slice:</b> if you want faster prints, check your real hotend limit with Max Flowrate.",
    adviceProfileOk: "<b>Next step:</b> slice a part in OrcaSlicer or open a .gcode to inspect travels and flow.",
    limitLabel: "Profile limit",
    cleanCeiling: "Clean ceiling",
    goalBase: "of clean ceiling",
    marginLbl: "Target",
    convEditable: "Editable convention",
    inspectHeightLbl: "Inspect height (mm)",
    originMeasured: "MEASURED",
    originDeclared: "DECLARED",
    originGcode: "G-CODE",
    originDerived: "DERIVED",
    originNA: "Not measured",
    notMeasurable: "Not measured",
    clearHeightAria: "Clear height",
    mtProfile: "Profile",
    mtGcode: "G-code",
    mtYours: "Your test",
    mtNearCap: "of time ≥ 85%",
    mtMargin: "Margin",
    mtCalibSummary: "Calibration",
    mtCalibRec: "Recommended",
    mtMeasuredPh: "—",
    hrTitle: "Changes near {z}\u00a0mm",
    hrLayers: "layers {a}–{b}",
    hrEmpty: "No relevant G-code changes in these layers; check mechanical or filament causes (extruder grip, partial clog, or moisture).",
    hrOneChange: "1 observable change near Z = {z} mm (layers {a}–{b}).",
    hrManyChanges: "{n} observable changes near Z = {z} mm (layers {a}–{b}).",
    hrOutOfRange: "Height out of range (max {z} mm).",
    hrObjLbl: "Object",
    optDemo: "Try workshop demo",
    optDemoSub: "2 demos",
    demoBarLbl: "Anonymized recreation based on a workshop case",
    demoCase1: "Case 1: Z fail / by object",
    demoCase2: "Case 2: ASA Max Flow + CSV",
    demoExit: "Back to my data",
    demoTryBtn: "Try workshop demo",
    moreFindingsTpl: "Show {n} more",
    lessFindings: "Show fewer",
    telemetryH: "Print telemetry (CSV)",
    measureFirst: "Set the first failure height to calculate the clean ceiling.",
    noCleanStep: "The first step failed. Repeat the test with a lower starting flow.",
    nozzleHelp: "How to fix nozzle",
    nozzleInstall: "Physically install a hardened steel nozzle before printing. Then in OrcaSlicer select",
    nozzlePath: "Printer → Extruder → Nozzle type → Hardened steel",
    nozzleAdvice: "Change the nozzle and update the OrcaSlicer profile before printing.",
    footCommunity: "Community",
    layerAxis: "Layer",
    targetLbl: "Target",
    quality: "Quality",
    speed: "Speed",
    fail: "Fail",
    vernier: "Failure height (Caliper)",
    copyLimitPre: "Copy",
    copyCapPre: "Copy",
    copyUnit: "mm³/s limit",
    copyNone: "Copy settings to OrcaSlicer",
    copied: "Copied to clipboard!",
    copyErr: "Copy blocked by browser",
    hintPaste: "Paste into OrcaSlicer and re-slice.",
    hintVernier: "Slide to the height where under-extrusion started on your test print.",
    emptyTitle: "Active profile detected · No G-code yet",
    emptyDesc: "Slice your part in OrcaSlicer to plot real volumetric flow per layer and catch spikes above your profile limit.",
    emptyBtnAuto: "Enable auto-run on Slice (one-time)",
    findingsH: "Other findings",
    findingsEmpty: "No other physical findings",
    findingsAllOk: "No profile or G-code warnings detected.",
    missingH: "Not set",
    missingEmpty: "All key profile inputs are declared.",
    missingNozzleTitle: "Nozzle material",
    missingNozzleDet: "Needed to validate abrasive wear with CF/GF or Glow.",
    missingNozzleDetGen: "Set it in OrcaSlicer to check polymer compatibility.",
    missingChamberTitle: "Chamber temperature for",
    physRetract: "Retraction",
    physLayer: "Layer height",
    physBed: "Bed",
    physPa: "PA",
    physFan: "Part fan",
    chipOff: "Off",
    chartTabThermal: "Thermal (CSV)",
    chartTabFlow: "Flow / Steps",
    footReadOnly: "Read-only",
    footParams: "parameters read",
    footZeroFake: "100% offline · Apache-2.0",
    footLoc: "Mexico",
    limitsTitle: "Evidence, applied checks & limits (read-only)",
    rulesLbl: "Checks",
    sessionLbl: "Session",
    noCsv: "No CSV",
    readingProf: "Reading live profile...",
    ready: "Ready",
    pipeTipHtml: "Auto-run with zero popups (one-time setup): enable <code>Process (Advanced) → Others → Slicing pipeline → Replix Check</code>; updates automatically on <b>G-code export/send</b> (or click <b>Open G-code</b>).",
    guideTitle: "How to use Replix Check (3 steps)",
    guideSub: "Read-only · 0 extra permissions · never modifies your G-code or printer",
    guideSteps: [
      { n: "1", tag: "One-time · 0 popups", title: "Pre-flight on export / print", you: "Enable Process (Advanced) → Others → Slicing pipeline → Replix Check (runs on export/send) or click Open G-code.", app: "Checks sequential by-object low-clearance travels, nozzle wear, multi-material bed conflicts, steady fan, and PA." },
      { n: "2", tag: "Calibration", title: "Max Flowrate Caliper", you: "Slice Calibration → Max Flowrate and drag the Caliper slider to the height where defects start.", app: "Finds the last clean step and lets you pick an adjustable margin (default 70% or 86%) to copy into OrcaSlicer." },
      { n: "3", tag: "Optional · CSV / PDF", title: "G-code vs. Printer CSV", you: "Open Options to attach a printer telemetry CSV (includes a Moonraker/Klipper logger script) or print a 1-page PDF.", app: "Compares actual nozzle temps and runtime against the G-code plan to spot heater sag or early stops." }
    ],
    commTitle: "3DREPLIX® Community · Feedback",
    commSub: "100% offline · zero network · Cuautitlán Izcalli, Mexico",
    commLeftH: "1. Anonymous print snapshot (opt-in)",
    commLeftDesc: "No filenames, STLs, or IPs. Avoid typing personal details into free-text fields before sharing.",
    commOutLbl: "How did this print turn out?",
    commOutcomes: [["ok","Printed well ✓"],["underextrusion","Under-extrusion"],["warping","Warping / lift"],["thermal_drop","Thermal drop"],["other","Other / pre-flight only"]],
    commWishLbl: "What G-code or telemetry check should Replix Check add next?",
    commWishPh: "e.g., by-object travels, min layer time, PETG retraction...",
    commCopyBtn: "Copy anonymous JSON",
    commDlBtn: "Download .json",
    commRightH: "2. Direct contact",
    commRightDesc: "Open-source offline preview of the pre-flight checks we built for our shop workflow (Replix Core at 3DREPLIX).",
    commIgLbl: "Instagram",
    commMailLbl: "Email (issues or feedback)",
    commWebLbl: "3DREPLIX / Replix Core",
    commCopyShort: "Copy",
    commPrivacy: "No internet access (Low risk on OrcaCloud). Nothing leaves your PC unless you manually copy or send it.",
    compHeater: "Heater",
    compNozzle: "Nozzle",
    compRhythm: "Runtime",
    compEnv: "Profile / Env",
    chartObj: "Target",
    chartLimit: "Profile limit",
    chartPeak: "Peak",
    chartLayers: "layers",
    chartLayerPrefix: "Layer ",
    chartEmpty: "Open a G-code file to inspect the layer-by-layer volumetric flow curve.",
    pdfDocTitle: "REPLIX CHECK · PRE-FLIGHT SHEET",
    pdfDocSub: "Local G-code & calibration summary (read-only · browser Print to PDF)",
    pdfKpiFlow: "FLOW / CEILING",
    pdfKpiProfile: "PROFILE LIMIT",
    pdfKpiTemp: "THERMAL PLAN",
    pdfKpiPhys: "PHYSICAL SETTINGS",
    pdfSecChart: "Flow / process curve",
    pdfSecTable: "Checks & data origin",
    pdfColCheck: "Check",
    pdfColStatus: "Status",
    pdfColVal: "Value / Finding",
    pdfColOrigin: "Origin",
    pdfFootCheckT: "Replix Check (this sheet)",
    pdfFootCheckB: "Local pre-flight & calibration summary. Unsigned; does not certify or guarantee mechanical strength.",
    pdfFootCoreT: "Replix Core · 3DREPLIX® (Mexico)",
    pdfFootCoreB: "Open-source preview of our shop pre-flight rules · Cuautitlán Izcalli, Mexico · 3dreplix.com · @3dreplix"
  }
};

const PORCENTAJE_TOPE = { quality: 70, speed: 86 };
const state = {
  estilo: "__ESTILO_INI__",
  modo: "__MODO_INI__",
  lang: "es",
  goal: "speed",
  marginPct: 86,
  chartMode: "auto",
  stageTab: "auto",
  trajProj: "xz",
  flowSub: "flow",
  optionsOpen: false,
  limitsOpen: false,
  guideOpen: false,
  commOpen: false,
  nozzleOpen: false,
  pipeTipOpen: false,
  commOutcome: "ok",
  commWish: "",
  copiedMsg: "",
  copiedTimer: null,
  orcaVersion: 0,
  fuenteTxt: "",
  demoId: DATOS.es_demo ? (DATOS.demo_id || "demo") : null,
  datosUsuario: null,
  alturaUsuario: null,
  medidoUsuario: null,
  fuenteUsuario: "",
  goalUsuario: "speed",
  marginPctUsuario: 86,
  chartModeUsuario: "auto",
  objIdxUsuario: null,
  objIdxSel: (DATOS.inspeccion_altura && DATOS.inspeccion_altura.disponible && DATOS.inspeccion_altura.obj_idx != null)
    ? Number(DATOS.inspeccion_altura.obj_idx)
    : (DATOS.obj_idx_sugerido != null ? Number(DATOS.obj_idx_sugerido) : null),
  mostrarTodosHallazgos: false,
  medidoOverride: null,
  alturaMm: (DATOS.flujo || {}).altura_vernier_mm ?? ((DATOS.inspeccion_altura || {}).disponible ? DATOS.inspeccion_altura.altura_mm : null)
};

const TIENE_PUENTE_ORCA = typeof window !== "undefined" && window.orca && typeof window.orca.postMessage === "function";

function escHtml(val) {
  return String(val == null ? "" : val)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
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

function fmtBoquilla(v) {
  if (!v) return state.lang === "en" ? "Material unset" : "Sin material";
  const k = String(v).trim().toLowerCase();
  const mapa = state.lang === "en" ? NOMBRES_BOQUILLA_EN : NOMBRES_BOQUILLA_ES;
  return mapa[k] || v;
}

function esBoquillaDeclarada(v) {
  if (!v) return false;
  const k = String(v).trim().toLowerCase();
  return k !== "" && k !== "no declarada" && k !== "sin material" && k !== "declarada" && k !== "not set";
}

function traducirTextoDinamico(txt) {
  if (!txt || state.lang !== "en") return txt || "";
  let out = String(txt);
  out = out.replace(/^Base (?=\d)/, "Layer 1 ");
  out = out.replace(/^Cám (?=\d)/, "Chmb ");
  out = out.replace(/^Plato (\d+)/g, "Plate $1");
  out = out.replace(/ · Plato (\d+)/g, " · Plate $1");
  const pares = [
    ["Perfil vivo · OrcaSlicer", "Live profile · OrcaSlicer"],
    ["Perfil vivo de OrcaSlicer", "Live OrcaSlicer profile"],
    ["Perfil activo de OrcaSlicer (aún sin G-code); lamina una pieza o abre un .gcode para analizar el flujo por capa.", "Active OrcaSlicer profile (no G-code yet); slice a part or open a .gcode to analyze layer flow."],
    ["Perfil activo revisado", "Active profile checked"],
    ["Perfil activo:", "Active profile:"],
    ["Slice Orca", "Orca slice"],
    ["Slice detectado", "Slice detected"],
    ["Exportado Orca", "Orca export"],
    ["Capa 2 · CSV:", "CSV:"],
    ["Sin telemetría", "No telemetry"],
    ["Sin material", "Material unset"],
    ["Sin dato", "No data"],
    ["No declarada", "Not set"],
    ["No declarado", "Not set"],
    ["Declarada", "Material unset"],
    ["Correcto", "OK"],
    ["Firme", "Steady"],
    ["Oscila", "Oscillating"],
    ["Lento vs. plan", "Slow vs. plan"],
    ["Detenida antes", "Stopped early"],
    ["Estimación alta", "Slicer est. high"],
    ["La sesión terminó antes de la última capa", "Session ended before the final layer"],
    ["; el tiempo total no se compara.", "; total runtime not compared."],
    [" Vernier precargado en ", " Caliper pre-filled at "],
    ["Completó", "Finished"],
    ["En transición", "In transition"],
    ["Todas las muestras ocurrieron durante un cambio de temperatura objetivo; faltan lecturas estables.", "All samples occurred during a target temperature transition; no steady-state readings available."],
    ["Última capa en Z ≈ ", "Last layer at Z ≈ "],
    ["; confirma la altura de falla con el vernier.", "; confirm defect height with the caliper."],
    ["La sesión se detuvo cerca de Z=", "Session stopped near Z="],
    ["; confirma con vernier dónde empezaron los defectos antes de fijar un tope.", "; confirm where defects began with a caliper before setting a cap."],
    ["Última capa en CSV: ", "Last layer in CSV: "],
    ["Tiempo activo ", "Active runtime "],
    [") en ", ") in "],
    ["Terminó en ", "Finished in "],
    ["Terminó", "Finished"],
    [" frente a ", " vs. "],
    [" estimados por el laminador; revisa aceleración/jerk declarados en el perfil.", " slicer estimate; check profile accel/jerk limits."],
    [" estimados por el laminador; revisa aceleración/jerk declarados.", " slicer estimate; check profile accel/jerk limits."],
    ["boquilla actual", "current nozzle"],
    ["Colisión en traslado por objeto", "By-object travel collision"],
    ["Traslado bajo por objeto", "Low-clearance by-object travel"],
    [" de holgura)", " clearance)"],
    ["1 traslado colisiona (", "1 travel move collides ("],
    [" traslados colisionan (hasta ", " travel moves collide (up to "],
    [") contra una pieza terminada", ") with a finished object"],
    ["1 traslado pasa a solo ", "1 travel move passes just "],
    [" traslados pasan a solo ", " travel moves pass just "],
    [" sobre una pieza terminada", " above a finished object"],
    ["1 traslado cruza a < 1.0 mm sobre una pieza terminada", "1 travel move crosses < 1.0 mm over a finished object"],
    [" traslados cruzan a < 1.0 mm sobre una pieza terminada", " travel moves cross < 1.0 mm over a finished object"],
    [" traslado(s) cruzan a < 1.0 mm sobre una pieza terminada", " travel move(s) cross < 1.0 mm over a finished object"],
    [" tras cambio de filamento", " after filament change"],
    [" (primera en línea ", " (first at line "],
    [" (línea ", " (line "],
    ["Sube Z-hop (> 1.0 mm) o revisa el orden de impresión por objeto antes de enviar a impresora.", "Raise Z-hop (> 1.0 mm) or inspect sequential object order before printing."],
    ["PLA en cama a ", "PLA on "],
    ["Cama ≥ 75 °C ablanda el PLA y eleva el riesgo de atasco o deformación (salvo uso exclusivo como interfaz de soporte).", "Bed ≥ 75 °C softens PLA and raises clog/warping risk (unless used strictly as support interface)."],
    ["Confirma si el PLA sólo se usa como interfaz de soporte o baja la cama para evitar atasco.", "Confirm PLA is only used as support interface or lower bed temp."],
    ["Flujo en G-code (", "G-code flow ("],
    [") supera el límite declarado (", ") exceeds declared cap ("],
    ["OrcaSlicer normalmente limita el flujo al perfil; revisa el límite por slot activo o scripts de posprocesado.", "OrcaSlicer normally clamps flow to your profile; check active slot limits or post-processing scripts."],
    ["Revisa el límite volumétrico de cada slot activo o scripts de posprocesado.", "Check per-slot volumetric speed limits or post-processing scripts."],
    ["Ventilador constante en ", "Steady part fan at "],
    ["Enfriamiento constante > 35 % en polímeros técnicos aumenta riesgo de warping y menor unión entre capas.", "Steady cooling > 35% on engineering polymers raises warping risk and weakens layer bonding."],
    ["Verifica que este enfriamiento sólo aplique a puentes/voladizos y no a capas normales.", "Verify this fan speed only applies to bridges/overhangs, not normal layers."],
    ["Baja el ventilador constante de capa a ≤ 35 % para reducir warping y mejorar unión.", "Lower steady part fan to ≤ 35% to reduce warping and improve bonding."],
    ["Diferencia ≥ 20 °C: las primeras capas del cuerpo se imprimen mientras la boquilla sigue ajustando.", "Delta ≥ 20 °C: early body layers print while the hotend is still settling."],
    ["Acerca la temperatura de capa 1 a la del cuerpo (diferencia < 20 °C).", "Bring Layer 1 temperature closer to body temp (delta < 20 °C)."],
    ["Posible límite de fusión / extrusor", "Likely melt-zone / extruder limit"],
    ["Sin caída térmica sostenida en calentador (", "No sustained heater temperature drop detected ("],
    ["Calentador estable (", "Steady heater ("],
    [") descarta caída térmica. ", ") rules out thermal sag. "],
    [" apunta a zona de fusión o patinamiento de extrusor en ", " points to melt-zone limit or extruder slip on "],
    ["Cámara bajo referencia: la adhesión entre capas puede quedar por debajo de la hoja técnica.", "Chamber below baseline: layer adhesion may fall below datasheet values."],
    ["Sin cámara calefactada: la adhesión entre capas puede quedar por debajo de la hoja técnica.", "Chamber below baseline: layer adhesion may fall below datasheet values."],
    ["Evaluado sólo con G-code (sin CSV de telemetría térmica ni de tiempos reales).", "Evaluated from G-code only (no printer CSV telemetry attached)."],
    ["Los porcentajes de Calidad (70 %) y Velocidad (86 %) son puntos de partida editables.", "Quality (70%) and Speed (86%) margins are adjustable starting points."],
    ["La altura inicial del vernier se precargó con la última capa vista en el CSV detenido.", "Initial caliper height was pre-filled from the final layer recorded in the stopped CSV."],
    ["Replix Check analiza el G-code y la telemetría adjunta; no certifica ni garantiza resistencia mecánica.", "Replix Check inspects G-code and attached telemetry; it does not certify or guarantee mechanical strength."],
    ["Más rápido que plan", "Slicer est. high"],
    ["% del plan", "% of plan"],
    ["plan/real", "planned/actual"],
    ["Terminó más rápido de lo estimado, sin cuello cinemático.", "Finished ahead of schedule with no motion bottleneck."],
    ["Sin cuello cinemático.", "No motion bottleneck."],
    ["Con pausa", "Paused"],
    ["Pausada", "Paused"],
    ["Tope físico", "Physical ceiling"],
    ["Transferencia", "Heat transfer"],
    ["Pre-vuelo G-code completado", "G-code pre-flight complete"],
    ["Pre-vuelo:", "Pre-flight:"],
    ["Sin cámara declarada para ", "No chamber temp set for "],
    ["Salto térmico Capa 1 → cuerpo", "Layer 1 → body thermal jump"],
    ["Diferencia ≥ 15 °C: las primeras capas del cuerpo se imprimen mientras la boquilla sigue ajustando.", "Delta ≥ 15 °C: early body layers print while the hotend is still settling."],
    ["Pressure Advance alto", "High Pressure Advance"],
    ["Valores > 0.12 en extrusor directo pueden abrir huecos en esquinas; confirma si es extrusor Bowden.", "Values > 0.12 on direct-drive extruders can open corner gaps; verify if Bowden."],
    ["Ventilador hasta ", "Part fan up to "],
    ["Enfriamiento alto en polímeros técnicos aumenta riesgo de warping y menor unión entre capas.", "High cooling on engineering polymers increases warping and weakens layer adhesion."],
    ["Ventilador de capa en 0 % para PLA", "Part fan at 0% for PLA"],
    ["Sin enfriamiento en PLA los voladizos y puentes suelen deformarse.", "Without cooling on PLA, overhangs and bridges tend to curl or sag."],
    ["Pico de flujo en capa ", "Flow peak at layer "],
    ["Esta pieza roza o supera el techo de flujo de tu perfil; reduce velocidad o verifica con Max Flowrate.", "This slice approaches or exceeds your profile flow ceiling; lower speed or verify with Max Flowrate."],
    ["Boquilla de latón con ", "Brass nozzle with "],
    ["Boquilla de latón incompatible con ", "Brass nozzle incompatible with "],
    ["La carga abrasiva de ", "Abrasive filler in "],
    [" desgasta el latón. Cambia a acero endurecido antes de imprimir.", " wears down brass. Switch to hardened steel before printing."],
    ["fibra (CF/GF)", "fiber (CF/GF)"],
    ["partículas Glow", "Glow particles"],
    ["El material es abrasivo; cambia a acero endurecido antes de imprimir.", "Abrasive filament; switch to a hardened steel nozzle before printing."],
    ["Rango declarado:", "Declared range:"],
    ["Las propiedades de hoja técnica suelen requerir cámara caliente.", "Datasheet mechanical properties usually require a heated chamber."],
    ["Cambia a boquilla de acero endurecido en tu impresora y perfil antes de imprimir.", "Switch to a hardened steel nozzle on your printer and profile before printing."],
    ["Reduce la velocidad en esas capas o verifica el límite con Max Flowrate.", "Lower speed on those layers or verify your ceiling with Max Flowrate."],
    ["Acerca la temperatura de capa 1 a la del cuerpo (diferencia < 20 °C).", "Bring Layer 1 temperature closer to body temp (delta < 20 °C)."],
    ["Baja el ventilador de capa a ≤ 35 % para reducir warping y mejorar unión.", "Lower steady part cooling fan to ≤ 35% to reduce warping and improve adhesion."],
    ["Confirma si usas extrusor directo; en directo el PA suele estar entre 0.02 y 0.08.", "Verify extruder type; direct-drive PA is typically 0.02–0.08."],
    ["Declara temperatura de cámara o precalienta el recinto para minimizar warping.", "Set chamber temperature or preheat enclosure to minimize warping."],
    ["Lamina una prueba Max Flowrate si quieres medir tu tope físico real.", "Run a Max Flowrate test to measure your real physical melt ceiling."],
    ["Límite de fusión en ", "Melt-zone limit on "],
    ["Cuello de botella térmico", "Thermal bottleneck"],
    ["Límite de ritmo/aceleración", "Motion/acceleration limit"],
    ["Tope medido por vernier:", "Caliper-measured ceiling:"],
    ["Tope medido con vernier.", "Caliper-measured ceiling."],
    ["Tope por vernier (sin telemetría térmica en vivo).", "Caliper ceiling (no live thermal telemetry)."],
    ["Sin prueba de flujo máximo en esta sesión.", "No Max Flow calibration test in this session."],
    ["Declara el material de boquilla en OrcaSlicer.", "Set nozzle material in OrcaSlicer."],
    ["Sin alertas de pre-vuelo.", "No pre-flight warnings."],
    ["Perfil y entorno dentro de rango.", "Profile & environment within range."],
    ["Impresión normal sin prueba de flujo asociada; se evaluó el G-code sin telemetría en vivo.", "Standard print (no Max Flow test); evaluated G-code without live telemetry."],
    ["Impresión normal sin prueba de flujo asociada; se evaluó el G-code y la telemetría real.", "Standard print (no Max Flow test); evaluated G-code and real telemetry."],
    ["Evaluado sólo con G-code y medida física; conecta CSV para separar calentador vs. zona de fusión.", "Evaluated with G-code + caliper only; attach CSV to separate heater vs. melt zone."],
    ["Replix Check mide y diagnostica el proceso; no certifica ni garantiza resistencia mecánica de piezas.", "Replix Check measures and diagnoses the process; it does not certify or guarantee mechanical strength."],
    ["Los techos de Calidad (70 %) y Velocidad (86 %) son reglas prácticas iniciales (origen: DERIVADO).", "Quality (70%) and Speed (86%) ceilings are practical starting rules (origin: DERIVED)."],
    ["Evaluado sólo con G-code: sin telemetría térmica ni de ritmo en vivo.", "Evaluated from G-code only: no live thermal or pace telemetry."],
    ["La altura de falla proviene de medición declarada por el operador (vernier/inspección visual).", "Failure height comes from operator-declared measurement (caliper/visual inspection)."],
    ["Calentador firme", "Steady heater"],
    ["y ritmo cumplido", "and rhythm on target"],
    ["y sin freno de ejes", "with no motion bottleneck"],
    ["La falla en ", "Failure at "],
    ["El tope medido", "The measured ceiling"],
    ["la falla en ", "failure at "],
    ["apunta a la zona de fusión.", "points to the melt zone."],
    ["Último escalón sano en ", "Last healthy step on "],
    ["Caída térmica sostenida ≥ 30 s", "Sustained thermal drop ≥ 30 s"],
    ["Oscilación térmica ≥ 3 °C fuera de rampa; revisar PID o corrientes de aire.", "Thermal oscillation ≥ 3 °C; check PID or drafts."],
    ["Desvío máximo ", "Max deviation "],
    [" contra objetivo.", " vs. target."],
    ["más rápido que estimado", "faster than planned"],
    [" s reales contra ", " s actual vs. "],
    [" s reales vs. ", " s actual vs. "],
    [" s planeados", " s planned"],
    ["Cámara medida ", "Measured chamber "],
    ["Capa 1 pide ", "Layer 1 asks "],
    ["Cuerpo pide ", "Body asks "],
    [" sobre rango)", " over range)"],
    [" fuera de rango", " out of range"],
    ["Cama a ", "Bed at "],
    ["Conecta un CSV real para medir estabilidad del calentador.", "Attach a real CSV to measure heater stability."],
    ["Sin CSV real para comparar tiempo ejecutado vs. G-code.", "No real CSV attached to compare actual vs. sliced runtime."],
    ["Falta medida física de flujo máximo.", "Missing caliper measurement of max flow."],
    ["No se observó caída térmica sostenida en las muestras disponibles", "No sustained thermal drop observed in available samples"],
    [" muestras en ", " samples over "],
    [" muestras / ", " samples / "],
    ["; mínimo ", "; minimum "],
    [" para descartar caída térmica.", " to rule out thermal sag."],
    ["Cobertura insuficiente en CSV (", "Insufficient CSV coverage ("],
    ["(cobertura CSV insuficiente)", "(insufficient CSV coverage)"],
    ["Evaluado sólo con G-code y medida física; conecta CSV para revisar estabilidad térmica.", "Evaluated from G-code + caliper only; attach CSV to check thermal stability."],
    ["Tope por vernier (sin cobertura térmica suficiente).", "Caliper ceiling (insufficient thermal coverage)."],
    ["Punto de partida sugerido: ", "Suggested starting point: "],
    [" (objetivo ajustable).", " (editable target)."],
    ["revisa capacidad de fusión o arrastre/patinamiento de extrusor", "check melt capacity or extruder grip/slip"],
    ["Posible interferencia entre objetos", "Possible by-object interference"],
    ["Holgura baja entre objetos", "Low by-object clearance"],
    ["Cobertura geométrica parcial por objeto (revisión inconclusa)", "Partial by-object geometry coverage (incomplete check)"],
    ["El archivo superó el límite de 250,000 segmentos del mapa 2D por objeto; los traslados posteriores no quedaron cubiertos. Revisa la vista previa en OrcaSlicer antes de imprimir.", "File exceeded the 250,000-segment 2D map limit; later travels were not covered. Inspect toolpaths in OrcaSlicer preview before printing."],
    ["Revisa manualmente los traslados entre objetos en la vista previa de OrcaSlicer antes de imprimir.", "Manually inspect by-object travels in OrcaSlicer preview before printing."],
    ["1 traslado presenta posible interferencia (", "1 travel move shows possible interference ("],
    [" traslados presentan posible interferencia (hasta ", " travel moves show possible interference (up to "],
    ["presenta posible interferencia", "shows possible interference"],
    ["presentan posible interferencia", "show possible interference"],
    ["Recomendación: eleva Z-hop adicional al menos ", "Recommendation: add extra Z-hop of at least "],
    ["Eleva Z-hop adicional al menos ", "Add extra Z-hop of at least "],
    ["Aumenta Z-hop, vuelve a laminar y verifica el orden de impresión por objeto.", "Increase Z-hop, re-slice, and verify sequential object order."],
    ["vuelve a laminar y verifica la trayectoria.", "re-slice and verify the toolpath."],
    ["Recomendación: aumenta Z-hop, vuelve a laminar y verifica la trayectoria.", "Recommendation: increase Z-hop, re-slice, and verify the toolpath."],
    ["Formato G-code no compatible (0 capas detectadas)", "Unsupported G-code format (0 layers detected)"],
    ["El archivo contiene extrusión pero ningún marcador de capa reconocible (;LAYER_CHANGE / ; CHANGE_LAYER). No se puede emitir un pre-vuelo verde.", "The file contains extrusion moves but no recognizable layer markers (;LAYER_CHANGE / ; CHANGE_LAYER). Cannot issue a green pre-flight."],
    ["Se encontraron movimientos de extrusión pero ningún marcador de capa reconocible (;LAYER_CHANGE / ; CHANGE_LAYER).", "Extrusion moves were found but no recognizable layer markers (;LAYER_CHANGE / ; CHANGE_LAYER)."],
    ["Verifica que el G-code provenga de OrcaSlicer, Bambu Studio o PrusaSlicer con comentarios de capa habilitados.", "Verify the G-code comes from OrcaSlicer, Bambu Studio, or PrusaSlicer with layer comments enabled."],
    ["Verifica que el G-code incluya marcadores de capa (;LAYER_CHANGE / ; CHANGE_LAYER).", "Verify the G-code includes layer markers (;LAYER_CHANGE / ; CHANGE_LAYER)."],
    ["Discrepancia entre boquilla del G-code y perfil activo", "Nozzle mismatch between G-code and active profile"],
    ["Se detectó ", "Detected "],
    ["diámetro G-code ", "G-code diameter "],
    ["material G-code ", "G-code material "],
    [" vs. perfil activo ", " vs. active profile "],
    [". Confirma la boquilla instalada y vuelve a laminar.", ". Confirm the installed nozzle and re-slice."],
    ["Confirma la boquilla instalada físicamente en la impresora y vuelve a laminar con el perfil correcto.", "Confirm the physically installed nozzle and re-slice with the matching profile."],
    [" desgasta el latón (G-code y perfil). Cambia a acero endurecido antes de imprimir.", " wears down brass (G-code & profile). Switch to hardened steel before printing."],
    [" desgasta el latón (G-code). Cambia a acero endurecido antes de imprimir.", " wears down brass (G-code). Switch to hardened steel before printing."],
    [" desgasta el latón (perfil activo). Cambia a acero endurecido antes de imprimir.", " wears down brass (active profile). Switch to hardened steel before printing."],
    ["Pico máximo (", "Max peak ("],
    [") rebasa tu techo medido (", ") exceeds your measured ceiling ("],
    [") rebasa tu techo operativo (", ") exceeds your target ceiling ("],
    ["Aunque el percentil P98 sea ", "Even though P98 is "],
    ["Hay tramos por encima del límite", "Some segments exceed the limit"],
    [", el máximo real de extrusión excede tu referencia medida.", ", actual max extrusion exceeds your measured reference."],
    ["El pico máximo supera tu techo operativo; baja velocidad o revisa las capas pico.", "Max peak exceeds your target ceiling; lower speed or inspect peak layers."],
    ["Exceso detectado por slot activo (tolerancia heurística +15 %): ", "Excess detected per active slot (heuristic +15% tolerance): "],
    [". Revisa el perfil o scripts de posprocesado.", ". Check your profile or post-processing scripts."],
    [" Nota: este límite es el mínimo entre los slots activos; valida cada herramienta por separado.", " Note: this limit is the lowest across active slots; verify each tool separately."],
    ["El perfil incluye ", "Profile includes "],
    [" y PLA con cama a ", " and PLA with bed at "],
    ["Confirma qué material imprime la primera capa y si el PLA sólo se utiliza como interfaz de soporte.", "Confirm which material prints Layer 1 and whether PLA is used strictly as support interface."],
    ["Confirma qué material imprime la primera capa y si el PLA sólo se usa como interfaz de soporte.", "Confirm which material prints Layer 1 and whether PLA is used strictly as support interface."],
    [" desde ~", " starting near "],
    [" desde capa ", " starting at layer "],
    [" (el acero endurecido transfiere menos calor que latón/alto flujo)", " (hardened steel conducts less heat than brass/high-flow)"],
    [" °C mín", " °C min"],
    ["Baja el flujo máximo debajo del punto de caída, revisa PID/calcetín o cambia a boquilla de alto flujo.", "Lower max volumetric speed below the drop point, check PID/silicone sock, or switch to a high-flow nozzle."],
    ["La transferencia térmica de la boquilla/hotend limita el flujo.", "Nozzle/hotend heat transfer limits volumetric flow."],
    ["Plan/real = ", "Planned/actual = "],
    [" s planeados; revisar aceleración).", " s planned; check acceleration)."],
    ["Subir el flujo máximo en Orca no acelerará esta pieza; revisa aceleración/límites del firmware.", "Raising max flow in Orca won't speed up this print; check firmware acceleration/limits."],
    ["Hubo pausa durante la sesión; el ritmo no se evalúa.", "Pause recorded during session; runtime pace not evaluated."],
    ["Incompleta", "Incomplete"],
    ["Supera el 90 % de la boquilla (", "Exceeds 90% of nozzle ("],
    ["): riesgo alto de mala unión.", "): high risk of poor layer bonding."],
    ["Supera el 75 % de la boquilla (", "Exceeds 75% of nozzle ("],
    ["); vigila unión entre capas.", "); watch layer bonding."],
    [" % de boquilla)", "% of nozzle)"],
    ["Baja la altura de capa a ≤ 75 % del diámetro de la boquilla.", "Lower layer height to ≤ 75% of nozzle diameter."],
    ["Temperatura muy baja para este polímero: alto riesgo de despegue.", "Too cold for this polymer: high risk of bed detachment."],
    ["Sube la temperatura de cama según la hoja técnica del polímero.", "Raise bed temperature to match the filament datasheet."],
    ["Activa el ventilador de capa en PLA para evitar voladizos deformados.", "Enable part cooling fan for PLA to prevent curling on overhangs."],
    [" bajo rango)", " below range)"],
    ["Posible conflicto de materiales", "Possible material conflict"],
    ["tolerancia heurística +15 %", "heuristic +15% tolerance"],
    ["AMARILLO", "AMBER"],
    ["ROJO", "RED"],
    ["VERDE", "GREEN"],
    ["MEDIDO", "MEASURED"],
    ["DECLARADO", "DECLARED"],
    ["DERIVADO", "DERIVED"],
    ["NO_EVALUABLE", "Not measured"],
    ["MIXTA", "MIXED"],
    ["RECREACION_DEMO", "DEMO_RECREATION"],
    ["CoreXY cerrada (demo)", "Enclosed CoreXY (demo)"],
    ["PLA multi-color (demo)", "Multi-color PLA (demo)"],
    ["Recreación anonimizada basada en un caso del taller", "Anonymized recreation based on a workshop case"],
    ["POSICION_GCODE", "G-CODE POSITION"],
    ["CAPA", "LAYER"],
    ["Convención editable", "Editable convention"],
    [" para ", " for "],
    [" en ", " on "],
    [" avisos", " warnings"],
    [" aviso", " warning"],
    ["capas", "layers"],
    ["acero_endurecido", "hardened steel"],
    ["acero_inoxidable", "stainless steel"],
    ["acero endurecido", "hardened steel"],
    ["laton", "brass"],
    ["latón", "brass"],
    ["hasta ", "up to "],
    ["traslados", "travel moves"],
    ["(sin telemetría)", "(no telemetry)"],
    ["Listo", "Ready"]
  ];
  for (const [es, en] of pares) {
    if (out.includes(es)) out = out.split(es).join(en);
  }
  out = out.replace(/^Capa (?=\d)/, "Layer ");
  return out;
}

function esPruebaFlujoMaximo() {
  const pr = DATOS.prueba || {};
  return !!(pr.reconocida && pr.tipo === "FLUJO_MAXIMO");
}

function resolverAlturaLocal(escalones, alt) {
  if (!escalones || !escalones.length || alt == null) return null;
  const zVals = escalones.map(e => e.z_hasta).filter(z => z != null && isFinite(Number(z))).map(Number);
  if (zVals.length && (alt <= 0 || alt > Math.max(...zVals) + 0.05)) return null;
  let falla = null, sano = null;
  for (let i = 0; i < escalones.length; i++) {
    const e = escalones[i];
    if (e.z_hasta != null && Number(e.z_hasta) >= alt) {
      falla = e; sano = i > 0 ? escalones[i - 1] : null; break;
    }
  }
  if (!falla) { const u = escalones[escalones.length - 1]; return { tope: u.valor, falla: null }; }
  return { tope: sano ? sano.valor : null, falla: falla.valor };
}

function techoEfectivo(m) {
  if (state.medidoOverride != null && isFinite(state.medidoOverride) && state.medidoOverride > 0) {
    return +Number(state.medidoOverride).toFixed(2);
  }
  if (esPruebaFlujoMaximo() && m && m.tope != null && isFinite(m.tope) && m.tope > 0) {
    return +Number(m.tope).toFixed(2);
  }
  if (!esPruebaFlujoMaximo() && DATOS.margen_operativo && DATOS.margen_operativo.medido_mm3s != null) {
    const v = Number(DATOS.margen_operativo.medido_mm3s);
    return isFinite(v) && v > 0 ? +v.toFixed(2) : null;
  }
  return null;
}

function metricasActuales() {
  const pr = DATOS.prueba || {};
  const esFlujo = esPruebaFlujoMaximo();
  const unidad = pr.reconocida ? (pr.unidad || (esFlujo ? "mm³/s" : null)) : null;
  const esc = esFlujo ? (pr.escalones_resumen || []) : [];
  let tope = null;
  let falla = null;
  if (esFlujo) {
    if (esc.length && state.alturaMm != null) {
      const r = resolverAlturaLocal(esc, state.alturaMm);
      if (r) { tope = r.tope; falla = r.falla; }
    } else if (state.alturaMm != null) {
      tope = (DATOS.flujo || {}).tope_sano_mm3s ?? null;
      falla = (DATOS.flujo || {}).falla_mm3s ?? null;
    }
  }
  const techo = techoEfectivo({ tope });
  const calcular = pct => techo != null ? +(techo * (pct / 100)).toFixed(1) : null;
  const q = calcular(PORCENTAJE_TOPE.quality);
  const s = calcular(PORCENTAJE_TOPE.speed);
  const activePct = Math.max(50, Math.min(95, Number(state.marginPct) || PORCENTAJE_TOPE[state.goal]));
  const active = calcular(activePct);
  const pref = (DATOS.flujo || {}).perfil_actual_mm3s;
  const sliceP98 = (DATOS.flujo || {}).flujo_pico_p98_gcode_mm3s;
  let estPref = "NO_EVALUABLE";
  if (techo != null && pref != null) {
    estPref = pref <= s ? "SOBRADO" : (pref <= techo ? "AL_LIMITE" : "EXCEDIDO");
  }
  return { tope, techo, falla, q, s, active, activePct, pref, sliceP98, estPref, esFlujo, unidad };
}

function valorFlujoCopiar(m) {
  return m.active != null ? m.active : null;
}

// Una lectura nueva del Vernier o del input manual sustituye las cifras originales también en la ficha PDF.
function cuelloActual(m) {
  const bn = DATOS.cuello_botella || {};
  if (!esPruebaFlujoMaximo()) return bn;
  const techoEff = m.techo != null ? m.techo : m.tope;
  const altOrig = DATOS.flujo?.altura_vernier_mm ?? null;
  if (state.medidoOverride == null && state.alturaMm === altOrig) return bn;
  if (techoEff == null) {
    const zMax = obtenerZMax();
    const fuera = state.alturaMm != null && zMax > 0 && state.alturaMm > zMax + 0.05;
    return {
      ...bn,
      titulo: "Max Flowrate",
      resumen: fuera
        ? t("hrOutOfRange").replace("{z}", zMax.toFixed(2))
        : t(state.alturaMm == null ? "measureFirst" : "noCleanStep")
    };
  }
  if (bn.tipo === "SOLO_PREVUELO") {
    const tieneTel = DATOS.capa_evaluacion === "CAPA_2_TELEMETRIA";
    const cal = (DATOS.componentes || {}).calentador || {};
    const fallaTxt = m.falla != null ? `${Number(m.falla).toFixed(1)} mm³/s` : `${Number(techoEff).toFixed(1)} mm³/s`;
    if (tieneTel && cal.estado === "OK") {
      return {
        ...bn,
        tipo: "ZONA_FUSION_BOQUILLA",
        regla: "R4",
        severidad: "AMARILLO",
        titulo: "Posible límite de zona de fusión / extrusor",
        resumen: `Sin caída térmica sostenida en telemetría; la falla en ${fallaTxt} apunta a capacidad de fusión o empuje del extrusor.`,
        accion: `Usa ${Number(m.s || techoEff).toFixed(1)} mm³/s (Velocidad) o ${Number(m.q || techoEff).toFixed(1)} mm³/s (Calidad) en OrcaSlicer.`
      };
    }
    return {
      ...bn,
      tipo: "TOPE_VERNIER_SIN_TELEMETRIA",
      regla: "R2",
      severidad: "INFO",
      titulo: `Tope físico medido: ${Number(techoEff).toFixed(1)} mm³/s`,
      resumen: `Falla en ${fallaTxt} (sin telemetría CSV para separar calentador vs. zona de fusión).`,
      accion: `Ajusta filament_max_volumetric_speed a ${Number(m.s || techoEff).toFixed(1)} mm³/s (Velocidad).`
    };
  }
  if (!["TOPE_VERNIER_SIN_TELEMETRIA", "ZONA_FUSION_BOQUILLA"].includes(bn.tipo)) return bn;
  const titulo = (bn.titulo || "").replace(/[\d.]+ mm³\/s/, `${Number(techoEff).toFixed(1)} mm³/s`);
  const resumen = (bn.resumen || "").replace(/la falla en [\d.]+ mm³\/s/i,
    m.falla == null ? "El tope medido" : `La falla en ${Number(m.falla).toFixed(1)} mm³/s`);
  return { ...bn, titulo, resumen };
}

// R04: fuente común de avisos dinámicos para UI, PDF y Comunidad (evita avisos vencidos al editar techo medido)
function avisosEfectivos(m, mg) {
  const base = ((DATOS.semaforo_prevuelo || {}).avisos || []).filter(a => a.codigo !== "FLUJO_MAX_EXCEDE_MEDIDO");
  if (!esPruebaFlujoMaximo() && (mg.maxExcedeMedido || mg.maxExcedeTechoOp) && mg.gcodeMax != null) {
    const esMed = !!mg.maxExcedeMedido;
    const refVal = esMed ? mg.medido : mg.techoOp;
    const refTxt = esMed
      ? `tu techo medido (${Number(refVal).toFixed(1)} mm³/s)`
      : `tu techo operativo (${Number(refVal).toFixed(1)} mm³/s)`;
    const p98Det = mg.gcodeP98 != null
      ? `Aunque el percentil P98 sea ${Number(mg.gcodeP98).toFixed(1)} mm³/s`
      : "Hay tramos por encima del límite";
    const detFin = esMed
      ? ", el máximo real de extrusión excede tu referencia medida."
      : `, el máximo real de extrusión rebasa tu techo operativo (${mg.objetivoPct} % de ${Number(mg.medido).toFixed(1)} mm³/s medido).`;
    base.push({
      codigo: "FLUJO_MAX_EXCEDE_MEDIDO",
      severidad: "AMARILLO",
      categoria: "HALLAZGO",
      titulo: `Pico máximo (${Number(mg.gcodeMax).toFixed(1)} mm³/s) rebasa ${refTxt}`,
      detalle: p98Det + detFin,
      origen: "DERIVADO",
      accion_orca: {
        lead_es: "Reduce la velocidad para respetar tu tope medido.",
        lead_en: "Lower speed to stay within your measured cap.",
        ruta_es: "Filamento › Velocidad volumétrica máxima",
        ruta_en: "Filament › Max volumetric speed",
        ajuste_es: "Velocidad volumétrica máx.",
        ajuste_en: "Max volumetric speed",
        de_es: "Sobre tu prueba",
        a_es: "≤ tu objetivo",
        de_en: "Above test",
        a_en: "≤ target cap",
        nota_es: "El pico del G-code supera tu techo medido con vernier.",
        nota_en: "G-code peak flow exceeds your measured caliper ceiling.",
        corto_es: "Reduce flujo a tu techo medido",
        corto_en: "Lower flow to measured cap",
        icono: "flow"
      }
    });
  }
  return base;
}

function cerrarMenus() {
  state.optionsOpen = false;
  state.limitsOpen = false;
  renderMenus();
}
function toggleOptions(ev) {
  if (ev) ev.stopPropagation();
  state.optionsOpen = !state.optionsOpen;
  if (state.optionsOpen) state.limitsOpen = false;
  renderMenus();
}
function toggleLimits(ev) {
  if (ev) ev.stopPropagation();
  state.limitsOpen = !state.limitsOpen;
  if (state.limitsOpen) state.optionsOpen = false;
  renderMenus();
}
function toggleGuide() {
  state.guideOpen = !state.guideOpen;
  if (state.guideOpen) { state.commOpen = false; state.optionsOpen = false; state.limitsOpen = false; }
  render();
}
let commReturnFocus;
function toggleComm() {
  state.commOpen = !state.commOpen;
  if (state.commOpen) commReturnFocus = document.getElementById(state.optionsOpen ? "b-options" : "foot-comm");
  if (state.commOpen) { state.guideOpen = false; state.optionsOpen = false; state.limitsOpen = false; }
  render();
  (state.commOpen ? document.getElementById("close-comm") : commReturnFocus).focus();
}
function toggleNozzle() { state.nozzleOpen = !state.nozzleOpen; render(); }
function abrirPipeTip() { state.pipeTipOpen = true; render(); }
function cerrarPipeTip() { state.pipeTipOpen = false; render(); }
function setEstilo(e) { state.estilo = e; render(); }
function setModo(m) { state.modo = m; render(); }
function setLang(l) { state.lang = l; render(); }
function setGoal(g) { state.goal = g; state.marginPct = PORCENTAJE_TOPE[g] || 86; state.copiedMsg = ""; render(); }
function onMarginInput(v) {
  const n = Math.round(Number(v));
  if (!isNaN(n) && n >= 50 && n <= 95) {
    state.marginPct = n;
    state.goal = Math.abs(n - PORCENTAJE_TOPE.quality) < Math.abs(n - PORCENTAJE_TOPE.speed) ? "quality" : "speed";
    state.copiedMsg = "";
    render();
  }
}
function setChartMode(cm) { state.chartMode = cm; render(); }
function selectInspectObj(oid) { state.objIdxSel = Number(oid); render(); }
function toggleMoreFindings() { state.mostrarTodosHallazgos = !state.mostrarTodosHallazgos; render(); }
function setCommOutcome(code) { state.commOutcome = code; renderComunidad(); }
function onWishInput(v) { state.commWish = String(v || "").slice(0, 200); renderComunidadJson(); }
function onSlider(v) { onHeightInput(v); }
function onHeightInput(v) {
  if (v === "" || v == null) { clearHeight(); return; }
  const n = parseFloat(v);
  if (!isFinite(n) || n < 0) return;
  state.alturaMm = +n.toFixed(2);
  state.objIdxSel = null;
  if (esPruebaFlujoMaximo()) state.medidoOverride = null;
  state.copiedMsg = "";
  render();
}
function clearHeight() {
  state.alturaMm = null;
  state.objIdxSel = null;
  if (esPruebaFlujoMaximo()) state.medidoOverride = null;
  state.copiedMsg = "";
  const inH = document.getElementById("height-num");
  if (inH) inH.value = "";
  render();
}
function onMeasuredFlowInput(v) {
  if (v === "" || v == null) {
    state.medidoOverride = null;
  } else {
    const n = parseFloat(v);
    if (!isFinite(n) || n <= 0) return;
    state.medidoOverride = +n.toFixed(2);
  }
  render();
}
function obtenerZMax() {
  const ctx = DATOS.contexto || {};
  const pr = DATOS.prueba || {};
  const esc = pr.escalones_resumen || [];
  const ci = DATOS.capas_inspeccion || [];
  const zEsc = esc.length ? Math.max(...esc.map(x => Number(x.z_hasta || 0))) : 0;
  const zCap = ci.length ? Math.max(...ci.map(x => Number(x.z || 0))) : 0;
  return Math.max(Number(ctx.z_max_mm || 0), zEsc, zCap, 0);
}
function abrirDemo(demoId) {
  const demo = (DEMOS_TALLER || {})[demoId];
  if (!demo) return;
  if (!state.demoId) {
    state.datosUsuario = DATOS;
    state.alturaUsuario = state.alturaMm;
    state.medidoUsuario = state.medidoOverride;
    state.fuenteUsuario = state.fuenteTxt;
    state.goalUsuario = state.goal;
    state.marginPctUsuario = state.marginPct;
    state.chartModeUsuario = state.chartMode;
    state.objIdxUsuario = state.objIdxSel;
  }
  DATOS = JSON.parse(JSON.stringify(demo));
  state.demoId = demoId;
  state.nozzleOpen = false;
  state.copiedMsg = "";
  state.chartMode = "auto";
  state.goal = "speed";
  state.marginPct = PORCENTAJE_TOPE.speed;
  state.medidoOverride = null;
  state.mostrarTodosHallazgos = false;
  state.objIdxSel = demo.obj_idx_sugerido != null ? Number(demo.obj_idx_sugerido) : null;
  state.alturaMm = demo.altura_sugerida_mm != null ? Number(demo.altura_sugerida_mm) : ((demo.flujo || {}).altura_vernier_mm ?? null);
  state.fuenteTxt = "";
  render();
}
function salirDemo() {
  if (!state.demoId) return;
  DATOS = state.datosUsuario || DATOS;
  state.alturaMm = state.alturaUsuario;
  state.medidoOverride = state.medidoUsuario;
  state.fuenteTxt = state.fuenteUsuario || "";
  state.goal = state.goalUsuario || "speed";
  state.marginPct = state.marginPctUsuario || PORCENTAJE_TOPE.speed;
  state.chartMode = state.chartModeUsuario || "auto";
  state.objIdxSel = state.objIdxUsuario ?? null;
  state.mostrarTodosHallazgos = false;
  state.demoId = null;
  state.nozzleOpen = false;
  state.copiedMsg = "";
  render();
}
function etiquetaOrigen(o) {
  const raw = String(o || "NO_EVALUABLE").toUpperCase();
  if (raw.includes("+")) {
    return raw.split("+").map(part => etiquetaOrigen(part.trim())).join("+");
  }
  if (raw === "MEDIDO") return t("originMeasured");
  if (raw === "DECLARADO") return t("originDeclared");
  if (raw === "DERIVADO") return t("originDerived");
  if (raw === "G-CODE") return t("originGcode");
  return t("originNA");
}
function claseOrigen(o) {
  const s = String(o || "NO_EVALUABLE").toUpperCase();
  if (s === "MEDIDO") return "is-measured";
  if (s === "DERIVADO") return "is-derived";
  if (s === "NO_EVALUABLE") return "is-na";
  return "";
}
function margenActual(m) {
  const mo = DATOS.margen_operativo || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const tarjM = (DATOS.resumen_tarjetita && DATOS.resumen_tarjetita.metricas) ? DATOS.resumen_tarjetita.metricas : {};
  const limNoComp = tarjM.limite_comparable === false || !!gFlow.flujo_perfil_es_minimo_multislot;
  const declarado = limNoComp ? null : (mo.declarado_mm3s != null ? Number(mo.declarado_mm3s) : (m.pref != null ? Number(m.pref) : null));
  const origenDeclarado = limNoComp ? "G-CODE" : (mo.origen_declarado || (declarado != null ? "G-CODE" : "NO_EVALUABLE"));
  const gcodeP98 = mo.gcode_p98_mm3s != null ? Number(mo.gcode_p98_mm3s) : (mo.gcode_pico_mm3s != null ? Number(mo.gcode_pico_mm3s) : (m.sliceP98 != null ? Number(m.sliceP98) : null));
  const gcodeMax = mo.gcode_max_mm3s != null ? Number(mo.gcode_max_mm3s) : (gFlow.pico_max_mm3s != null ? Number(gFlow.pico_max_mm3s) : gcodeP98);
  const gcodePico = gcodeP98 != null ? gcodeP98 : gcodeMax;
  const medido = techoEfectivo(m);
  const origenMedido = medido != null ? "MEDIDO" : "NO_EVALUABLE";
  const objetivoPct = m.activePct;
  const techoOp = (medido != null && medido > 0) ? +(medido * objetivoPct / 100).toFixed(2) : null;
  const margenPct = (techoOp != null && techoOp > 0 && gcodePico != null) ? +(((techoOp - gcodePico) / techoOp) * 100).toFixed(1) : null;
  const maxExcedeTechoOp = !!(techoOp != null && techoOp > 0 && gcodeMax != null && gcodeMax > techoOp);
  const maxExcedeMedido = !!(medido != null && medido > 0 && gcodeMax != null && gcodeMax > medido);

  // C03: calcular % tiempo >= 85 % desde el histograma de segmentos; fallback honesto por capa sólo si falta histograma
  let pctCerca = null;
  const refPct = declarado > 0 ? declarado : (medido > 0 ? medido : null);
  const hist = mo.flujo_histograma_s || [];
  let origenPct = mo.origen_pct_cerca_techo || "NO_EVALUABLE";
  if (hist.length && refPct && refPct > 0) {
    const umbral85 = 0.85 * refPct;
    let dtTot = 0, dtHigh = 0;
    hist.forEach(par => {
      if (!Array.isArray(par) || par.length < 2) return;
      const bVal = Number(par[0]);
      const bDt = Number(par[1]);
      if (isFinite(bVal) && isFinite(bDt) && bDt > 0) {
        dtTot += bDt;
        if (bVal >= umbral85) dtHigh += bDt;
      }
    });
    if (dtTot > 0) {
      const pctRaw = Math.min(100, (dtHigh / dtTot) * 100);
      pctCerca = +(pctRaw > 0 && pctRaw < 1 ? pctRaw.toFixed(2) : pctRaw.toFixed(1));
      origenPct = "SEGMENTOS_HISTOGRAMA";
    }
  } else if (!limNoComp && mo.gcode_pct_tiempo_cerca_techo != null) {
    pctCerca = Number(mo.gcode_pct_tiempo_cerca_techo);
  } else if (refPct && (DATOS.capas_inspeccion || []).length) {
    let dtTot = 0, dtHigh = 0;
    DATOS.capas_inspeccion.forEach(c => {
      const dt = Number(c.dt || 0);
      if (dt > 0) {
        dtTot += dt;
        if (c.fl != null && Number(c.fl) >= 0.85 * refPct) dtHigh += dt;
      }
    });
    if (dtTot > 0) {
      pctCerca = +Math.min(100, (dtHigh / dtTot) * 100).toFixed(1);
      origenPct = "APROXIMACION_CAPA";
    }
  }
  return {
    declarado, origenDeclarado, limNoComp, gcodePico, gcodeP98, gcodeMax, pctCerca, origenPct,
    medido, origenMedido, objetivoPct, techoOp, margenPct,
    maxExcedeTechoOp, maxExcedeMedido,
    origenMargen: medido != null ? "DERIVADO" : "NO_EVALUABLE"
  };
}
function inspeccionarAlturaLocal(alt, mg, objIdxOpt) {
  if (alt == null || !isFinite(alt) || alt < 0) return { disponible: false, cambios: [] };
  const capasRaw = DATOS.capas_inspeccion || [];
  if (!capasRaw.length) {
    const srv = DATOS.inspeccion_altura || {};
    if (srv.disponible && Math.abs(Number(srv.altura_mm) - alt) < 0.05) return srv;
    return { disponible: false, cambios: [] };
  }
  // M01: sin Z válidas o altura fuera de rango -> NO_EVALUABLE / FUERA_DE_RANGO
  const conZGlobal = capasRaw.filter(x => x.z != null && isFinite(Number(x.z)) && Number(x.z) > 0);
  if (!conZGlobal.length) {
    return { disponible: false, estado: "NO_EVALUABLE", cambios: [] };
  }
  const zMaxGlobal = Math.max(...conZGlobal.map(x => Number(x.z)));
  if (alt > zMaxGlobal + 0.5) {
    return {
      disponible: false, estado: "FUERA_DE_RANGO", z_max_mm: zMaxGlobal,
      resumen: t("hrOutOfRange").replace("{z}", zMaxGlobal.toFixed(2)), cambios: []
    };
  }

  // A01: agrupar por objeto anónimo (`oi`) para no mezclar piezas en `by object`
  const gruposObj = {};
  capasRaw.slice().sort((a, b) => Number(a.c) - Number(b.c)).forEach(x => {
    const oid = Number(x.oi || 1);
    if (!gruposObj[oid]) gruposObj[oid] = [];
    gruposObj[oid].push(x);
  });
  const oids = Object.keys(gruposObj).map(Number).sort((a, b) => a - b);
  const coincidencias = [];
  oids.forEach(oid => {
    const listZ = gruposObj[oid].filter(x => x.z != null && Number(x.z) > 0);
    if (!listZ.length) return;
    const zVals = listZ.map(x => Number(x.z));
    const zMinO = Math.min(...zVals), zMaxO = Math.max(...zVals);
    if (alt >= zMinO - 0.5 && alt <= zMaxO + 0.5) {
      let bestO = listZ[0], bd = Infinity;
      listZ.forEach(x => {
        const d = Math.abs(Number(x.z) - alt);
        if (d < bd || (d === bd && Number(x.c) < Number(bestO.c))) { bd = d; bestO = x; }
      });
      coincidencias.push({ obj_idx: oid, capa: Number(bestO.c), z_mm: Number(bestO.z), z_min_mm: zMinO, z_max_mm: zMaxO });
    }
  });
  const reqObj = objIdxOpt != null ? Number(objIdxOpt) : (state.objIdxSel != null ? Number(state.objIdxSel) : null);
  const mediana = arr => {
    if (!arr.length) return null;
    const s = arr.slice().sort((a, b) => a - b);
    const m = Math.floor(s.length / 2);
    return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
  };
  const en = state.lang === "en";
  const EPS = 1e-9;

  function evaluarObj(objSel) {
    const capas = gruposObj[objSel].slice().sort((a, b) => Number(a.c) - Number(b.c));
    const mapaZ = {};
    capas.forEach(x => { if (x.z != null) mapaZ[Number(x.c)] = Number(x.z); });
    const conZ = capas.filter(x => Number(x.z || 0) > 0);
    const cand = conZ.length ? conZ : capas;
    let obj = cand[0], bestD = Infinity;
    cand.forEach(x => {
      const d = Math.abs(Number(x.z || 0) - alt);
      if (d < bestD || (d === bestD && Number(x.c) < Number(obj.c))) { bestD = d; obj = x; }
    });
    const cObj = Number(obj.c);
    const zObj = Number(obj.z || 0);
    const cMinObj = Number(capas[0].c);
    const cMaxObj = Number(capas[capas.length - 1].c);
    const cIni = Math.max(cMinObj, cObj - 5);
    const cFin = Math.min(cMaxObj, cObj + 2);
    const bIni = Math.max(cMinObj, cIni - 6);
    const bFin = cIni - 1;
    const base = capas.filter(x => Number(x.c) >= bIni && Number(x.c) <= bFin);
    const win = capas.filter(x => Number(x.c) >= cIni && Number(x.c) <= cFin);
    const cambios = [];

    // 1. FLUJO_SALTO (M05: tolerancia numérica explícita)
    const baseFl = mediana(base.map(x => x.fl).filter(v => v != null && Number(v) > 0).map(Number));
    let picoV = null, picoC = null;
    win.forEach(x => {
      if (x.fl != null && (picoV == null || Number(x.fl) > picoV)) { picoV = Number(x.fl); picoC = Number(x.c); }
    });
    const techoMed = mg && mg.medido != null ? Number(mg.medido) : null;
    const limPerf = mg && mg.declarado != null ? Number(mg.declarado) : null;
    if (picoV != null && picoC != null) {
      const dFl = baseFl != null && baseFl > 0 ? picoV - baseFl : 0;
      const pFl = baseFl != null && baseFl > 0 ? (dFl / baseFl) * 100 : 0;
      const salto = baseFl != null && baseFl > 0 && (dFl + EPS) >= 2.0 && (pFl + EPS) >= 20.0;
      const rebasa = techoMed != null && techoMed > 0 && picoV > techoMed;
      if (salto || rebasa) {
        const det = [];
        if (salto) det.push(en
          ? `Rises from ${baseFl.toFixed(1)} to ${picoV.toFixed(1)} mm³/s (+${dFl.toFixed(1)} mm³/s, +${Math.round(pFl)}%) vs. layers ${bIni}–${bFin}.`
          : `Sube de ${baseFl.toFixed(1)} a ${picoV.toFixed(1)} mm³/s (+${dFl.toFixed(1)} mm³/s, +${Math.round(pFl)} %) respecto a capas ${bIni}–${bFin}.`);
        if (rebasa) det.push(en
          ? `Exceeds your measured ceiling (${techoMed.toFixed(1)} mm³/s).`
          : `Rebasa tu techo medido (${techoMed.toFixed(1)} mm³/s).`);
        if (limPerf != null && limPerf > 0 && picoV > limPerf * 1.15) det.push(en
          ? `Also above profile limit (${limPerf.toFixed(1)} mm³/s).`
          : `También supera el límite del perfil (${limPerf.toFixed(1)} mm³/s).`);
        cambios.push({
          tipo: "FLUJO_SALTO", capa: picoC, z_mm: mapaZ[picoC] ?? null,
          titulo: rebasa && !salto
            ? (en ? `Flow exceeds measured ceiling (${picoV.toFixed(1)} mm³/s)` : `Flujo rebasa techo medido (${picoV.toFixed(1)} mm³/s)`)
            : (en ? `Flow jump to ${picoV.toFixed(1)} mm³/s` : `Salto de flujo a ${picoV.toFixed(1)} mm³/s`),
          detalle: det.join(" "),
          origen: rebasa ? "DERIVADO" : "G-CODE"
        });
      }
    }

    // 2. TEMP_CAMBIO
    let prevTb = base.length && base[base.length - 1].tb != null ? Number(base[base.length - 1].tb) : null;
    let prevTc = base.length && base[base.length - 1].tc != null ? Number(base[base.length - 1].tc) : null;
    let tbHit = false, tcHit = false;
    win.forEach(x => {
      const num = Number(x.c);
      if (x.tb != null) {
        const tb = Number(x.tb);
        if (prevTb != null && !tbHit && Math.abs(tb - prevTb) >= 3.0) {
          const dtb = tb - prevTb;
          cambios.push({
            tipo: "TEMP_CAMBIO", capa: num, z_mm: mapaZ[num] ?? null,
            titulo: en ? `Nozzle target change (${Math.round(prevTb)} → ${Math.round(tb)} °C)` : `Cambio de temperatura de boquilla (${Math.round(prevTb)} → ${Math.round(tb)} °C)`,
            detalle: en ? `G-code commands Δ ${dtb > 0 ? "+" : ""}${Math.round(dtb)} °C on layer ${num}.` : `El G-code pide Δ ${dtb > 0 ? "+" : ""}${Math.round(dtb)} °C en capa ${num}.`,
            origen: "G-CODE"
          });
          tbHit = true;
        }
        prevTb = tb;
      }
      if (x.tc != null) {
        const tc = Number(x.tc);
        if (prevTc != null && !tcHit && Math.abs(tc - prevTc) >= 5.0) {
          const dtc = tc - prevTc;
          cambios.push({
            tipo: "TEMP_CAMBIO", capa: num, z_mm: mapaZ[num] ?? null,
            titulo: en ? `Bed target change (${Math.round(prevTc)} → ${Math.round(tc)} °C)` : `Cambio de temperatura de cama (${Math.round(prevTc)} → ${Math.round(tc)} °C)`,
            detalle: en ? `G-code commands Δ ${dtc > 0 ? "+" : ""}${Math.round(dtc)} °C on layer ${num}.` : `El G-code pide Δ ${dtc > 0 ? "+" : ""}${Math.round(dtc)} °C en capa ${num}.`,
            origen: "G-CODE"
          });
          tcHit = true;
        }
        prevTc = tc;
      }
    });

    // 3. VENTILADOR_CAMBIO
    let prevFn = base.length && base[base.length - 1].fn != null ? Number(base[base.length - 1].fn) : null;
    let fnHit = false;
    win.forEach(x => {
      const num = Number(x.c);
      const fn = x.fn != null ? Number(x.fn) : null;
      const fx = x.fx != null ? Number(x.fx) : fn;
      if (prevFn != null && !fnHit) {
        const candVal = (fx != null && Math.abs(fx - prevFn) >= 15.0) ? fx : ((fn != null && Math.abs(fn - prevFn) >= 15.0) ? fn : null);
        if (candVal != null) {
          const df = candVal - prevFn;
          cambios.push({
            tipo: "VENTILADOR_CAMBIO", capa: num, z_mm: mapaZ[num] ?? null,
            titulo: en ? `Part fan change (${Math.round(prevFn)} → ${Math.round(candVal)}%)` : `Cambio de ventilador de capa (${Math.round(prevFn)} → ${Math.round(candVal)} %)`,
            detalle: en ? `Delta of ${df > 0 ? "+" : ""}${Math.round(df)}% inside this G-code (M106/M107).` : `Delta de ${df > 0 ? "+" : ""}${Math.round(df)} % dentro del propio G-code (M106/M107).`,
            origen: "G-CODE"
          });
          fnHit = true;
        }
      } else if (!fnHit && fn != null && fx != null && Math.abs(fx - fn) >= 15.0) {
        cambios.push({
          tipo: "VENTILADOR_CAMBIO", capa: num, z_mm: mapaZ[num] ?? null,
          titulo: en ? `Part fan burst on layer ${num} (${Math.round(fn)}–${Math.round(fx)}%)` : `Ráfaga de ventilador en capa ${num} (${Math.round(fn)}–${Math.round(fx)} %)`,
          detalle: en ? "Intra-layer delta inside this G-code (M106/M107)." : "Delta dentro de la misma capa en el propio G-code (M106/M107).",
          origen: "G-CODE"
        });
        fnHit = true;
      }
      if (fn != null) prevFn = fn;
    });

    // 4. VELOCIDAD_O_TIPO
    const baseVel = mediana(base.map(x => x.vl).filter(v => v != null && Number(v) > 0).map(Number));
    let vPico = null, vCapa = null;
    win.forEach(x => {
      if (x.vl != null && (vPico == null || Number(x.vl) > vPico)) { vPico = Number(x.vl); vCapa = Number(x.c); }
    });
    const critMap = { "bridge": "Bridge", "overhang wall": "Overhang wall", "top surface": "Top surface", "solid infill": "Solid infill" };
    const baseTipos = new Set();
    base.forEach(x => (x.ty || []).forEach(tp => {
      const k = String(tp).trim().toLowerCase();
      if (critMap[k]) baseTipos.add(k);
    }));
    const nuevosTipos = [];
    let cTipo = null;
    const vistos = new Set();
    win.forEach(x => (x.ty || []).forEach(tp => {
      const k = String(tp).trim().toLowerCase();
      if (critMap[k] && !baseTipos.has(k) && !vistos.has(k)) {
        vistos.add(k);
        nuevosTipos.push(critMap[k]);
        if (cTipo == null) cTipo = Number(x.c);
      }
    }));
    const saltoVel = baseVel != null && baseVel > 0 && vPico != null && ((vPico - baseVel) / baseVel) * 100 >= 25.0;
    if (saltoVel || nuevosTipos.length) {
      const parts = [];
      if (saltoVel) parts.push(en
        ? `Max extrusion speed jumps from ${Math.round(baseVel)} to ${Math.round(vPico)} mm/s (+${Math.round(((vPico - baseVel) / baseVel) * 100)}%).`
        : `Velocidad máx. sube de ${Math.round(baseVel)} a ${Math.round(vPico)} mm/s (+${Math.round(((vPico - baseVel) / baseVel) * 100)} %).`);
      if (nuevosTipos.length) parts.push(en
        ? `New critical line types: ${nuevosTipos.join(", ")}.`
        : `Nuevos tramos críticos: ${nuevosTipos.join(", ")}.`);
      const cVt = saltoVel ? vCapa : (cTipo ?? cObj);
      cambios.push({
        tipo: "VELOCIDAD_O_TIPO", capa: cVt, z_mm: mapaZ[cVt] ?? null,
        titulo: (saltoVel && nuevosTipos.length)
          ? (en ? "Speed jump & critical features" : "Salto de velocidad y tramos críticos")
          : (saltoVel ? (en ? `Speed jump (${Math.round(vPico)} mm/s)` : `Salto de velocidad (${Math.round(vPico)} mm/s)`) : (en ? `New feature: ${nuevosTipos[0]}` : `Nuevo tramo: ${nuevosTipos[0]}`)),
        detalle: parts.join(" "),
        origen: "G-CODE"
      });
    }

    // 5. CAMBIO_FILAMENTO
    const cfCapas = win.filter(x => !!x.cf).map(x => Number(x.c));
    if (cfCapas.length) {
      cambios.push({
        tipo: "CAMBIO_FILAMENTO", capa: cfCapas[0], z_mm: mapaZ[cfCapas[0]] ?? null,
        titulo: en ? "Filament change in window" : "Cambio de filamento en la ventana",
        detalle: cfCapas.length === 1
          ? (en ? `Filament change occurs on layer ${cfCapas[0]}.` : `Ocurre un cambio de filamento en capa ${cfCapas[0]}.`)
          : (en ? `${cfCapas.length} filament changes on layers ${cfCapas.join(", ")}.` : `Ocurren ${cfCapas.length} cambios de filamento en capas ${cfCapas.join(", ")}.`),
        origen: "G-CODE"
      });
    }

    // 6. TRASLADO_BAJO (A09: lenguaje honesto)
    const trCapas = win.filter(x => x.tr != null);
    if (trCapas.length) {
      const peor = trCapas.reduce((a, b) => Number(b.tr) < Number(a.tr) ? b : a, trCapas[0]);
      const h = Number(peor.tr);
      cambios.push({
        tipo: "TRASLADO_BAJO", capa: Number(peor.c), z_mm: mapaZ[Number(peor.c)] ?? null,
        titulo: h < 0
          ? (en ? `Possible by-object interference (${h.toFixed(2)} mm)` : `Posible interferencia entre objetos (${h.toFixed(2)} mm)`)
          : (en ? `Low by-object clearance (${h.toFixed(2)} mm)` : `Holgura baja entre objetos (${h.toFixed(2)} mm)`),
        detalle: en ? `Possible interference detected on layer ${peor.c}.` : `Posible interferencia detectada en capa ${peor.c}.`,
        origen: "G-CODE"
      });
    }

    // 7. TELEMETRIA_VENTANA (C04: usa caida_max_c emparejada `dc`, `cn`/`cx` reales y capa exacta)
    const telWin = win.filter(x => x.to != null || x.tn != null || x.cam != null || x.cn != null || x.cx != null || x.dc != null || x.pa);
    if (telWin.length) {
      const mins = telWin.map(x => x.tn != null ? Number(x.tn) : (x.to != null ? Number(x.to) : null)).filter(v => v != null);
      const maxs = telWin.map(x => x.tx != null ? Number(x.tx) : (x.to != null ? Number(x.to) : null)).filter(v => v != null);
      const camsMin = telWin.map(x => x.cn != null ? Number(x.cn) : (x.cam != null ? Number(x.cam) : null)).filter(v => v != null);
      const camsMax = telWin.map(x => x.cx != null ? Number(x.cx) : (x.cam != null ? Number(x.cam) : null)).filter(v => v != null);
      const pausa = telWin.some(x => !!x.pa);
      let maxDrop = 0;
      let cTel = Number(telWin[0].c);
      telWin.forEach(x => {
        if (x.dc != null && isFinite(Number(x.dc))) {
          const d = Number(x.dc);
          if (d < maxDrop) { maxDrop = d; cTel = Number(x.c); }
        }
      });
      const parts = [];
      if (mins.length && maxs.length) parts.push(en
        ? `Nozzle ${Math.min(...mins).toFixed(1)}–${Math.max(...maxs).toFixed(1)} °C.`
        : `Boquilla real ${Math.min(...mins).toFixed(1)}–${Math.max(...maxs).toFixed(1)} °C.`);
      if (maxDrop < -0.5) parts.push(en
        ? `Max drop vs. target: ${maxDrop.toFixed(1)} °C.`
        : `Mayor caída vs. objetivo: ${maxDrop.toFixed(1)} °C.`);
      if (camsMin.length && camsMax.length) {
        const cMinV = Math.min(...camsMin);
        const cMaxV = Math.max(...camsMax);
        parts.push(en
          ? `Chamber ${cMinV.toFixed(1)}${Math.abs(cMaxV - cMinV) >= 0.5 ? "–" + cMaxV.toFixed(1) : ""} °C.`
          : `Cámara ${cMinV.toFixed(1)}${Math.abs(cMaxV - cMinV) >= 0.5 ? "–" + cMaxV.toFixed(1) : ""} °C.`);
      }
      if (pausa) parts.push(en ? "Pause recorded in window." : "Se registró pausa en esta ventana.");
      if (parts.length) {
        const alinMet = DATOS.alineacion_telemetria;
        const alinTxt = alinMet === "MIXTA"
          ? (en ? "(Aligned by G-code position & CSV layer.)" : "(Alineado por posición G-code y capa CSV.)")
          : (alinMet === "POSICION_GCODE"
              ? (en ? "(Aligned by G-code position.)" : "(Alineado por posición G-code.)")
              : (en ? "(Aligned by CSV layer.)" : "(Alineado por capa CSV.)"));
        parts.push(alinTxt);
        cambios.push({
          tipo: "TELEMETRIA_VENTANA", capa: cTel, z_mm: mapaZ[cTel] ?? null,
          titulo: en ? (`Measured telemetry in window${pausa ? " (paused)" : ""}`) : (`Telemetría real en la ventana${pausa ? " (con pausa)" : ""}`),
          detalle: parts.join(" "),
          origen: "MEDIDO"
        });
      }
    }

    const ordenCambios = { TRASLADO_BAJO: 0, FLUJO_SALTO: 1, TELEMETRIA_VENTANA: 2, CAMBIO_FILAMENTO: 3, TEMP_CAMBIO: 4, VENTILADOR_CAMBIO: 5, VELOCIDAD_O_TIPO: 6 };
    cambios.sort((a, b) => (ordenCambios[a.tipo] ?? 20) - (ordenCambios[b.tipo] ?? 20));

    const resumen = cambios.length === 0
      ? t("hrEmpty")
      : (cambios.length === 1 ? t("hrOneChange") : t("hrManyChanges"))
          .replace("{n}", String(cambios.length))
          .replace("{z}", alt.toFixed(1))
          .replace("{a}", String(cIni))
          .replace("{b}", String(cFin));

    return {
      disponible: true, altura_mm: +alt.toFixed(2), obj_idx: objSel, coincidencias_objetos: coincidencias,
      capa_objetivo: cObj, z_objetivo_mm: zObj,
      ventana: { capa_desde: cIni, capa_hasta: cFin },
      cambios, sin_cambios_gcode: cambios.length === 0, resumen
    };
  }

  if (reqObj != null && gruposObj[reqObj]) {
    return evaluarObj(reqObj);
  }
  if (coincidencias.length > 1) {
    // Paridad exacta con Python: si varias piezas comparten Z sin obj_idx explícito, priorizar la pieza con cambios observables
    const evals = coincidencias.map(o => evaluarObj(o.obj_idx));
    evals.sort((a, b) => {
      const trA = a.cambios.some(ch => ch.tipo === "TRASLADO_BAJO") ? 1 : 0;
      const trB = b.cambios.some(ch => ch.tipo === "TRASLADO_BAJO") ? 1 : 0;
      if (trB !== trA) return trB - trA;
      if (b.cambios.length !== a.cambios.length) return b.cambios.length - a.cambios.length;
      return a.obj_idx - b.obj_idx;
    });
    return evals[0];
  }
  const objSel = coincidencias.length ? coincidencias[0].obj_idx : oids[0];
  return evaluarObj(objSel);
}

function limpiarNombreArchivo(nom) {
  const s = String(nom || "");
  return s.replace(/^[0-9a-f]{16}_/i, "");
}

function abrirSelectorGcode() {
  const el = document.getElementById("in-orca-gcode");
  if (el) el.click();
}
function abrirSelectorCsv() {
  const el = document.getElementById("in-orca-csv");
  if (el) el.click();
}

function setStatusTxt(txt) {
  state.fuenteTxt = txt || "";
  const el = document.getElementById("live-status");
  const bruto = state.fuenteTxt || limpiarNombreArchivo((DATOS.contexto || {}).archivo_gcode || "") || t("ready");
  if (el) el.textContent = traducirTextoDinamico(limpiarNombreArchivo(bruto));
}

function aplicarNuevosDatos(nuevo, fuente, ver) {
  if (!nuevo || typeof nuevo !== "object") return;
  const shaPrev = (DATOS.contexto || {}).sha256_16;
  const shaNew = (nuevo.contexto || {}).sha256_16;
  const mismoGcode = !!(shaPrev && shaNew && shaPrev === shaNew);
  DATOS = nuevo;
  state.demoId = nuevo.es_demo ? (nuevo.demo_id || "demo") : null;
  state.datosUsuario = null;
  if (!mismoGcode) {
    state.medidoOverride = null;
    state.stageTab = "auto";
    state.trajProj = "xz";
    state.flowSub = "flow";
    state.alturaMm = (DATOS.flujo || {}).altura_vernier_mm ?? ((DATOS.inspeccion_altura || {}).disponible ? DATOS.inspeccion_altura.altura_mm : null);
    state.objIdxSel = (DATOS.inspeccion_altura && DATOS.inspeccion_altura.disponible && DATOS.inspeccion_altura.obj_idx != null)
      ? Number(DATOS.inspeccion_altura.obj_idx)
      : (DATOS.obj_idx_sugerido != null ? Number(DATOS.obj_idx_sugerido) : null);
  } else if (state.alturaMm == null) {
    state.alturaMm = (DATOS.flujo || {}).altura_vernier_mm ?? ((DATOS.inspeccion_altura || {}).disponible ? DATOS.inspeccion_altura.altura_mm : null);
  }
  state.nozzleOpen = false;
  state.copiedMsg = "";
  state.mostrarTodosHallazgos = false;
  if (ver != null) state.orcaVersion = ver;
  if (fuente) setStatusTxt(fuente);
  render();
}

function orcaLeerPerfil() {
  if (!TIENE_PUENTE_ORCA) return;
  setStatusTxt(t("readingProf"));
  window.orca.postMessage({ cmd: "leer_perfil" });
}

function orcaAbrirDock() {
  if (!TIENE_PUENTE_ORCA) return;
  window.orca.postMessage({ cmd: "abrir_dock" });
}

function setStageTab(tab) {
  state.stageTab = tab === "traj" ? "traj" : "flow";
  if (state.stageTab === "traj" && state.chartMode === "thermal") {
    state.chartMode = "flow";
  }
  render();
}

function setStageSub(which) {
  const geom = DATOS.geometria_trayectorias || {};
  const tabEff = resolverStageTab();
  if (tabEff === "traj") {
    state.trajProj = which === "b" ? "xy" : "xz";
  } else {
    state.flowSub = which === "b" ? "dt" : "flow";
  }
  render();
}

function resolverStageTab() {
  const geom = DATOS.geometria_trayectorias || {};
  const tieneGeom = !!(geom && geom.disponible && ((geom.objetos && geom.objetos.length) || (geom.perfil_xz && geom.perfil_xz.length)));
  if (!tieneGeom) return "flow";
  if (state.stageTab === "traj" || state.stageTab === "flow") return state.stageTab;
  const tarj = DATOS.resumen_tarjetita || {};
  if (tarj.vista_inicial_sugerida === "trayectorias" || (geom.cruces && geom.cruces.length > 0)) return "traj";
  return "flow";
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
  ["orca-actions", "opt-li-prof", "opt-li-csv", "opt-li-dock"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.classList.remove("hidden");
  });
  if (typeof window.orca.onMessage === "function") {
    window.orca.onMessage(msg => {
      if (!msg || typeof msg !== "object") return;
      if (msg.type === "datos" && msg.datos) {
        aplicarNuevosDatos(msg.datos, msg.fuente || t("ready"), msg.version);
        if (msg.foco === "altura") {
          const elH = document.getElementById("height-num");
          if (elH) try { elH.focus(); elH.select(); } catch (e) {}
        }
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
function mostrarFeedbackCopia(msg) {
  state.copiedMsg = msg;
  if (state.copiedTimer) clearTimeout(state.copiedTimer);
  render();
  state.copiedTimer = setTimeout(() => { state.copiedMsg = ""; state.copiedTimer = null; render(); }, 1400);
}
function copyOrca() {
  const m = metricasActuales();
  const valFlujo = valorFlujoCopiar(m);
  if (valFlujo == null) return;
  // A05: copiar únicamente el ajuste prometido por la etiqueta del botón
  const txt = `filament_max_volumetric_speed = ${valFlujo}`;
  copiarTextoConCallback(txt, () => mostrarFeedbackCopia(t("copied")), () => mostrarFeedbackCopia(t("copyErr")));
}

function sanitizarTextoComunidad(txt) {
  if (!txt) return null;
  const s = String(txt)
    .replace(/\b(?:\d{1,3}\.){3}\d{1,3}\b/g, "[ip-oculta]")
    .replace(/(?:^|[\s([{"'])(?:(?:[0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}|(?:[0-9a-f]{1,4}:){1,6}:[0-9a-f:]{0,20}|::[0-9a-f:]{1,39})(?=$|[\s)\]}"',;])/gi,
      m => m.replace(/[0-9a-f:]+$/i, "[ip-oculta]"))
    .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, "[correo-oculto]")
    .replace(/\\\\[^\s,;]+(?:\\[^\s,;]+)*/g, "[ruta-oculta]")
    .replace(/[A-Za-z]:\\(?:[^\r\n,;*?"<>|]*\\)+[^\s,;\\*?"<>|]+/g, "[ruta-oculta]")
    .replace(/[A-Za-z]:\\[^\s,;]+/g, "[ruta-oculta]")
    .replace(/\/(?:Users|home|root)(?:\/[^\s,;]+)+/g, "[ruta-oculta]")
    .replace(/\b(?:S\/N|SN|SERIAL(?:\s+NUMBER)?|N[UÚ]MERO\s+DE\s+SERIE)\b\s*[:#\-]?\s*[A-Z0-9][A-Z0-9\-]{3,}\b/gi, "[serie-oculta]")
    .replace(/\bSN\d{4,}\b/gi, "[serie-oculta]")
    .trim();
  return s || null;
}

/* ================= COMUNIDAD OFFLINE (LOW RISK) ================= */
function construirAporteAnonimo() {
  const ctx = DATOS.contexto || {};
  const fl = DATOS.flujo || {};
  const aj = DATOS.ajustes_orca || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const pr = DATOS.prueba || {};
  const m = metricasActuales();
  const mg = margenActual(m);
  const avisos = avisosEfectivos(m, mg).map(a => a.codigo);
  return {
    schema: "replix-check-community-v1",
    version: DATOS.version || "0.4.1",
    slicer: sanitizarTextoComunidad((ctx.laminador && ctx.laminador.nombre) ? `${ctx.laminador.nombre} ${ctx.laminador.version || ""}`.trim() : "OrcaSlicer") || "OrcaSlicer",
    calibration_type: pr.reconocida ? (pr.tipo || null) : null,
    calibration_unit: m.unidad || null,
    printer_model: sanitizarTextoComunidad(ctx.impresora),
    nozzle_mm: ctx.boquilla_diametro_mm ?? null,
    nozzle_material: sanitizarTextoComunidad(ctx.boquilla_material),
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
    measured_safe_ceiling_mm3s: m.techo ?? null,
    params_read_count: ctx.total_parametros_gcode ?? null,
    warnings: avisos,
    outcome: state.commOutcome,
    feature_request: sanitizarTextoComunidad(state.commWish)
  };
}
function renderComunidadJson() {
  const pre = document.getElementById("c-json-preview");
  if (pre) pre.textContent = JSON.stringify(construirAporteAnonimo(), null, 2);
}
function renderComunidad() {
  const panel = document.getElementById("community-panel");
  panel.classList.toggle("hidden", !state.commOpen);
  document.querySelector(".app-frame").inert = state.commOpen;
  if (!state.commOpen) return;
  document.getElementById("close-comm").setAttribute("aria-label", state.lang === "en" ? "Close" : "Cerrar");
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
    `<button type="button" class="ui-btn${state.commOutcome === code ? " active" : ""}" style="height:28px;font-size:12px;" onclick="setCommOutcome('${escHtml(code)}')">${escHtml(lbl)}</button>`
  ).join("");
  renderComunidadJson();
}
function copiarAporteJson() {
  const txt = JSON.stringify(construirAporteAnonimo(), null, 2);
  const fb = document.getElementById("c-feedback");
  copiarTextoConCallback(txt, () => { if (fb) { fb.textContent = t("copied"); setTimeout(() => { fb.textContent = ""; }, 1800); } }, () => { if (fb) fb.textContent = t("copyErr"); });
}
function descargarAporteJson() {
  const txt = JSON.stringify(construirAporteAnonimo(), null, 2);
  try {
    const blob = new Blob([txt], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = "replix_check_aporte_anonimo.json";
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(url), 500);
  } catch (e) { copiarAporteJson(); }
}
function copiarContacto(valor, btnEl) {
  copiarTextoConCallback(valor, () => {
    if (!btnEl) return;
    btnEl.dataset.tempLbl = "1"; btnEl.textContent = "✓";
    setTimeout(() => { delete btnEl.dataset.tempLbl; btnEl.textContent = t("commCopyShort"); }, 1200);
  });
}

function renderGuia() {
  const panel = document.getElementById("guide-panel");
  panel.classList.toggle("hidden", !state.guideOpen);
  if (!state.guideOpen) return;
  document.getElementById("g-title").textContent = t("guideTitle");
  document.getElementById("g-sub").textContent = t("guideSub");
  const pasos = I18N[state.lang].guideSteps;
  document.getElementById("g-steps").innerHTML = pasos.map(p => `
    <div class="guide-step">
      <div class="flex spread" style="gap:8px;">
        <div class="flex" style="gap:8px;">
          <span class="guide-num">${escHtml(p.n)}</span>
          <strong style="font-size:14px;">${escHtml(p.title)}</strong>
        </div>
        <span class="guide-tag">${escHtml(p.tag)}</span>
      </div>
      <div style="font-size:13px;line-height:1.45;">${escHtml(p.you)}</div>
      <div style="font-size:12.5px;color:var(--muted);line-height:1.45;">${escHtml(p.app)}</div>
    </div>
  `).join("");
}

function renderMenus() {
  document.getElementById("options-menu").classList.toggle("hidden", !state.optionsOpen);
  document.getElementById("b-options").classList.toggle("active", state.optionsOpen);
  document.getElementById("limits-popover").classList.toggle("hidden", !state.limitsOpen);
}

/* ================= GRÁFICAS SVG ULTRA-NÍTIDAS ================= */
function renderPlotFlow(gFlow, insp) {
  const pts = gFlow.puntos || [];
  if (!pts.length) return "";
  const lim = gFlow.flujo_perfil_es_minimo_multislot
    ? 0
    : (gFlow.limite_perfil_mm3s != null ? Number(gFlow.limite_perfil_mm3s) : 0);
  const vals = pts.map(p => Number(p.flujo_mm3s || 0));
  const rawMax = Math.max(...vals, lim > 0 ? lim * 1.15 : 0, 8);
  const stepY = rawMax <= 12 ? 2 : (rawMax <= 24 ? 4 : (rawMax <= 40 ? 5 : 10));
  const maxY = Math.ceil(rawMax / stepY) * stepY;

  const W = 780, H = 200;
  const cMin = Number(pts[0].capa);
  const cMax = Number(pts[pts.length - 1].capa);
  const spanC = Math.max(1, cMax - cMin);
  const xPx = c => ((c - cMin) / spanC) * W;
  const yPx = v => H - (Math.max(0, v) / maxY) * H;
  const xPct = c => ((c - cMin) / spanC) * 100;
  const yPct = v => (1 - Math.max(0, v) / maxY) * 100;

  let peakIdx = 0;
  for (let i = 1; i < pts.length; i++) {
    if (Number(pts[i].flujo_mm3s || 0) > Number(pts[peakIdx].flujo_mm3s || 0)) peakIdx = i;
  }
  const peakPt = pts[peakIdx];
  const peakVal = Number(peakPt.flujo_mm3s || 0);
  const peakC = Number(peakPt.capa);

  const traceD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${xPx(Number(p.capa)).toFixed(1)} ${yPx(Number(p.flujo_mm3s || 0)).toFixed(1)}`).join(" ");
  const areaD = `${traceD} V${H} H0 Z`;

  const yLimPx = lim > 0 ? yPx(lim) : -20;
  const yLimPct = lim > 0 ? yPct(lim) : -10;
  const tieneExceso = gFlow.flujo_exceso_perfil_detectado != null
    ? !!gFlow.flujo_exceso_perfil_detectado
    : (lim > 0 && peakVal > lim * 1.15);

  // Banda coral en rango de capas excedidas
  let bandSvg = "";
  let boundHtml = "";
  const exIni = gFlow.capas_exceso_inicio;
  const exFin = gFlow.capas_exceso_fin;
  if (tieneExceso && exIni != null && exFin != null) {
    const bx1 = xPx(exIni);
    const bx2 = Math.max(bx1 + 10, xPx(exFin));
    bandSvg = `<rect x="${bx1.toFixed(1)}" y="0" width="${(bx2 - bx1).toFixed(1)}" height="${H}" fill="url(#g-band)"/>`;
    boundHtml += `<span class="pl-lbl pl-x pl-bound" style="left:${xPct(exIni).toFixed(2)}%">${exIni}</span>`;
    if (exFin !== exIni && Math.abs(xPct(exFin) - xPct(exIni)) > 5) {
      boundHtml += `<span class="pl-lbl pl-x pl-bound" style="left:${xPct(exFin).toFixed(2)}%">${exFin}</span>`;
    }
  }

  // Ticks Y
  const yTicks = [];
  for (let v = 0; v <= maxY; v += stepY) {
    yTicks.push(v);
  }
  const gridD = yTicks.map(v => `M0 ${yPx(v).toFixed(1)}H${W}`).join(" ");
  const yHtml = yTicks.map(v => {
    const esLim = lim > 0 && Math.abs(v - lim) < 0.05;
    return `<span class="pl-lbl pl-y${esLim ? " pl-safe" : ""}" style="top:${yPct(v).toFixed(2)}%">${v}</span>`;
  }).join("");

  // Ticks X limpios sin colisionar con bounds
  const xHtmlArr = [];
  const xStep = spanC <= 20 ? 5 : (spanC <= 60 ? 5 : (spanC <= 150 ? 25 : Math.max(50, Math.round(spanC / 6 / 10) * 10)));
  const candidatos = new Set([cMin, cMax]);
  for (let c = xStep; c < cMax; c += xStep) {
    if (c > cMin) candidatos.add(c);
  }
  Array.from(candidatos).sort((a, b) => a - b).forEach(c => {
    const xp = xPct(c);
    if (tieneExceso && exIni != null && (Math.abs(xp - xPct(exIni)) < 5.5 || (exFin != null && Math.abs(xp - xPct(exFin)) < 5.5))) return;
    if (c !== cMax && Math.abs(xp - 100) < 5.5) return;
    if (c !== cMin && xp < 5.5) return;
    xHtmlArr.push(`<span class="pl-lbl pl-x" style="left:${xp.toFixed(2)}%">${c}</span>`);
  });

  const limSvg = lim > 0 ? `<line x1="0" x2="${W}" y1="${yLimPx.toFixed(1)}" y2="${yLimPx.toFixed(1)}" stroke="var(--limit)" stroke-width="1.6" stroke-dasharray="6 5"/>` : "";
  const dotCol = tieneExceso ? "var(--excess)" : "var(--flow)";
  const pkXNum = xPct(peakC);
  const pkX = pkXNum.toFixed(2);
  const pkYNum = yPct(peakVal);
  const pkTop = pkYNum.toFixed(2);
  const pkBot = (100 - pkYNum).toFixed(2);
  const limLeft = pkXNum > 62;
  const limCercaY = lim > 0 && Math.abs(pkYNum - yLimPct) < 14;
  const limPosStyle = lim > 0
    ? (limCercaY
        ? `top:calc(${yLimPct.toFixed(2)}% + 8px);${limLeft ? "left:0;right:auto;" : "right:0;left:auto;"}`
        : `bottom:calc(${(100 - yLimPct).toFixed(2)}% + 7px);${limLeft ? "left:0;right:auto;" : "right:0;left:auto;"}`)
    : "";
  const limLblHtml = lim > 0
    ? `<span class="pl-lbl pl-safe pl-limit" style="${limPosStyle}">${escHtml(t("limitLabel"))} · ${lim.toFixed(1)} mm³/s</span>`
    : "";
  const peakHtml = `
    <i class="pl-dot" style="left:${pkX}%;top:${pkTop}%;background:${dotCol};"></i>
    <span class="pl-lbl pl-peak" style="left:clamp(28px, ${pkX}%, calc(100% - 28px));bottom:calc(${pkBot}% + 10px);color:${tieneExceso ? "var(--hot)" : "var(--brand-blue)"};">${peakVal.toFixed(1)}</span>
  `;

  let inspSvg = "";
  let inspLblHtml = "";
  if (insp && insp.disponible && insp.capa_objetivo != null) {
    const cObj = Math.max(cMin, Math.min(cMax, Number(insp.capa_objetivo)));
    const ix1 = xPx(Math.max(cMin, Number(insp.ventana.capa_desde)));
    const ix2 = Math.max(ix1 + 4, xPx(Math.min(cMax, Number(insp.ventana.capa_hasta))));
    const cx = xPx(cObj);
    const cxPct = xPct(cObj);
    inspSvg = `<rect x="${ix1.toFixed(1)}" y="0" width="${(ix2 - ix1).toFixed(1)}" height="${H}" fill="var(--excess)" fill-opacity=".08"/>` +
      `<line x1="${cx.toFixed(1)}" x2="${cx.toFixed(1)}" y1="-4" y2="${H}" stroke="var(--excess)" stroke-width="2" stroke-dasharray="4 3"/>`;
    inspLblHtml = `<span class="pl-lbl pl-height-lbl mono" style="left:clamp(68px, ${cxPct.toFixed(2)}%, calc(100% - 68px));">Z = ${Number(insp.altura_mm).toFixed(1)} mm · C${insp.capa_objetivo}</span>`;
  }

  return `
    <svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Flujo volumétrico por capa">
      <defs>
        <linearGradient id="g-base" x1="0" y1="0" x2="0" y2="1">
          <stop stop-color="var(--flow)" stop-opacity="var(--fill-opacity)"/>
          <stop offset="1" stop-color="var(--flow)" stop-opacity=".012"/>
        </linearGradient>
        <linearGradient id="g-above" x1="0" y1="0" x2="0" y2="1">
          <stop stop-color="var(--excess)" stop-opacity="var(--peak-opacity)"/>
          <stop offset="1" stop-color="var(--excess)" stop-opacity=".10"/>
        </linearGradient>
        <linearGradient id="g-band" x1="0" y1="0" x2="0" y2="1">
          <stop stop-color="var(--excess)" stop-opacity="var(--band-opacity)"/>
          <stop offset="1" stop-color="var(--excess)" stop-opacity=".04"/>
        </linearGradient>
        <clipPath id="cp-norm"><rect x="-4" y="${Math.max(0, yLimPx).toFixed(1)}" width="${W + 8}" height="${(H - Math.max(0, yLimPx) + 4).toFixed(1)}"/></clipPath>
        <clipPath id="cp-high"><rect x="-4" y="-4" width="${W + 8}" height="${(Math.max(0, yLimPx) + 4).toFixed(1)}"/></clipPath>
        <path id="p-trace" vector-effect="non-scaling-stroke" d="${traceD}" fill="none" stroke-linejoin="round" stroke-linecap="round"/>
        <path id="p-area" d="${areaD}"/>
      </defs>
      <path d="${gridD}" fill="none" stroke="var(--rule)"/>
      ${bandSvg}
      ${lim > 0
        ? `<use href="#p-area" clip-path="url(#cp-norm)" fill="url(#g-base)"/>
           <use href="#p-area" clip-path="url(#cp-high)" fill="url(#g-above)"/>
           ${limSvg}
           <use href="#p-trace" clip-path="url(#cp-norm)" stroke="var(--flow)" stroke-width="2.6"/>
           <use href="#p-trace" clip-path="url(#cp-high)" stroke="var(--excess)" stroke-width="3.1"/>`
        : `<use href="#p-area" fill="url(#g-base)"/>
           <use href="#p-trace" stroke="var(--flow)" stroke-width="2.6"/>`
      }
      ${inspSvg}
    </svg>
    <span class="pl-lbl pl-unit">mm³/s</span>
    ${yHtml}
    ${limLblHtml}
    ${inspLblHtml}
    ${peakHtml}
    <span class="pl-lbl pl-layer">${escHtml(t("layerAxis"))}</span>
    ${xHtmlArr.join("")}
    ${boundHtml}
  `;
}

function renderPlotThermal(gTerm, insp) {
  const pts = gTerm.puntos || [];
  const temps = pts.map(p => Number(p.boq_real_c)).filter(v => isFinite(v));
  const tieneObj = gTerm.objetivo_c != null && isFinite(Number(gTerm.objetivo_c));
  const obj = tieneObj ? Number(gTerm.objetivo_c) : null;
  // M15: si falta objetivo térmico, no inventar 200 °C; escalar con lecturas reales
  const baseMin = obj != null ? Math.min(...temps, obj - 3.0) : Math.min(...temps);
  const baseMax = obj != null ? Math.max(...temps, obj + 3.0) : Math.max(...temps);
  const minT = Math.floor(baseMin - 1);
  const maxT = Math.ceil(baseMax + 1);
  const spanT = Math.max(6, maxT - minT);

  const W = 780, H = 200;
  const xPx = i => (i / Math.max(1, pts.length - 1)) * W;
  const yPx = v => H - ((v - minT) / spanT) * H;
  const yPct = v => (1 - (v - minT) / spanT) * 100;

  const traceD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${xPx(i).toFixed(1)} ${yPx(Number(p.boq_real_c)).toFixed(1)}`).join(" ");
  const isErr = ((DATOS.componentes || {}).calentador || {}).estado === "ERROR";
  const yObjPx = obj != null ? yPx(obj) : 0;
  const yObjPct = obj != null ? yPct(obj) : 0;

  const midT = Math.round((minT + maxT) / 2);
  const tickSet = obj != null ? [minT, midT, Math.round(obj), maxT] : [minT, midT, maxT];
  const yTicks = Array.from(new Set(tickSet)).sort((a, b) => a - b);
  const gridD = yTicks.map(v => `M0 ${yPx(v).toFixed(1)}H${W}`).join(" ");
  const yHtml = yTicks.map(v =>
    `<span class="pl-lbl pl-y${obj != null && v === Math.round(obj) ? " pl-safe" : ""}" style="top:${yPct(v).toFixed(2)}%">${v}°</span>`
  ).join("");
  const objLineSvg = obj != null
    ? `<line x1="0" x2="${W}" y1="${yObjPx.toFixed(1)}" y2="${yObjPx.toFixed(1)}" stroke="var(--limit)" stroke-width="1.5" stroke-dasharray="6 5"/>`
    : "";
  const objLblHtml = obj != null
    ? `<span class="pl-lbl pl-safe pl-limit" style="bottom:calc(${(100 - yObjPct).toFixed(2)}% + 7px)">${escHtml(t("targetLbl"))} · ${obj.toFixed(0)} °C</span>`
    : "";

  let inspSvg = "";
  let inspLblHtml = "";
  if (insp && insp.disponible && insp.capa_objetivo != null && pts.length >= 2) {
    const cMin = Number(pts[0].capa), cMax = Number(pts[pts.length - 1].capa);
    if (Number(insp.capa_objetivo) >= cMin && Number(insp.capa_objetivo) <= cMax) {
      let bestI = 0, bestD = Infinity;
      pts.forEach((p, i) => {
        const d = Math.abs(Number(p.capa) - Number(insp.capa_objetivo));
        if (d < bestD) { bestD = d; bestI = i; }
      });
      const cx = xPx(bestI);
      const cxPct = (bestI / Math.max(1, pts.length - 1)) * 100;
      inspSvg = `<line x1="${cx.toFixed(1)}" x2="${cx.toFixed(1)}" y1="-4" y2="${H}" stroke="var(--excess)" stroke-width="2" stroke-dasharray="4 3"/>`;
      inspLblHtml = `<span class="pl-lbl pl-height-lbl mono" style="left:clamp(68px, ${cxPct.toFixed(2)}%, calc(100% - 68px));">Z = ${Number(insp.altura_mm).toFixed(1)} mm · C${insp.capa_objetivo}</span>`;
    }
  }

  return `
    <svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Temperatura de boquilla por capa">
      <path d="${gridD}" fill="none" stroke="var(--rule)"/>
      ${objLineSvg}
      <path vector-effect="non-scaling-stroke" d="${traceD}" fill="none" stroke="${isErr ? "var(--excess)" : "var(--flow)"}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>
      ${inspSvg}
    </svg>
    <span class="pl-lbl pl-unit">°C</span>
    ${yHtml}
    ${inspLblHtml}
    ${objLblHtml}
    <span class="pl-lbl pl-layer">${escHtml(t("layerAxis"))}</span>
    <span class="pl-lbl pl-x" style="left:0%">${pts[0].capa}</span>
    <span class="pl-lbl pl-x" style="left:100%">${pts[pts.length - 1].capa}</span>
  `;
}

function renderPlotSteps(pr, m) {
  const esc = pr.escalones_resumen || [];
  const maxV = Math.max(...esc.map(e => Number(e.valor || 0)), m.pref || 0, 10);
  const W = 780, H = 200;
  const gap = Math.min(4, W / (esc.length * 3));
  const bw = (W + gap) / esc.length - gap;
  const corte = state.alturaMm != null
    ? esc.findIndex(e => e.z_hasta != null && e.z_hasta >= state.alturaMm)
    : esc.findIndex(e => m.falla != null && Number(e.valor) === Number(m.falla));
  const xCorte = Math.max(0, corte * (bw + gap) - gap / 2);
  const falla = corte < 0 ? "" : `${t("fail")} · ${Number(esc[corte].valor).toFixed(1)} mm³/s`;
  const linea = corte < 0 ? "" : `<line x1="${xCorte}" x2="${xCorte}" y1="-3" y2="${H}" stroke="var(--excess)" stroke-width="2.5" stroke-linecap="round" stroke-dasharray="1 5"/>`;
  const etiqueta = corte < 0 ? "" : `<span class="pl-lbl pl-fail" style="left:clamp(84px, ${xCorte / W * 100}%, calc(100% - 84px))">${falla}</span>`;

  const rects = esc.map((e, i) => {
    const val = Number(e.valor || 0);
    const x = i * (bw + gap);
    const bh = (val / maxV) * H;
    const y = H - bh;
    const fallado = corte >= 0 && i >= corte;
    const fill = fallado ? "url(#fail-stripes)" : "var(--flow)";
    return `<rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="3" fill="${fill}" fill-opacity=".86"/>`;
  }).join("");

  const lim = Number(m.pref || 0);
  const mostrarLim = lim > 0 && lim < maxV * 0.96;
  const yLimPx = mostrarLim ? H - (lim / maxV) * H : -10;
  const yLimPct = mostrarLim ? (1 - lim / maxV) * 100 : -10;
  const limSvg = mostrarLim ? `<line x1="0" x2="${W}" y1="${yLimPx.toFixed(1)}" y2="${yLimPx.toFixed(1)}" stroke="var(--limit)" stroke-width="1.6" stroke-dasharray="6 5"/>` : "";
  const limStepsLbl = state.lang === "en" ? "Normal profile" : "Perfil normal";
  const limLbl = mostrarLim
    ? `<span class="pl-lbl pl-safe pl-limit" style="top:-28px;right:0;">${escHtml(limStepsLbl)} · ${lim.toFixed(1)} mm³/s</span>`
    : "";

  return `
    <svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="${state.lang === 'en' ? 'Max flow steps' : 'Escalones de flujo máximo'} ${falla}">
      <defs>
        <pattern id="fail-stripes" width="9" height="9" patternUnits="userSpaceOnUse">
          <rect width="9" height="9" fill="var(--excess)" fill-opacity=".38"/>
          <path d="M-1 1L1 -1 M0 9L9 0 M8 10L10 8" stroke="var(--hot)" stroke-width="1.5"/>
        </pattern>
      </defs>
      <path d="M0 0H${W} M0 ${H/2}H${W} M0 ${H}H${W}" fill="none" stroke="var(--rule)"/>
      ${rects}
      ${limSvg}
      ${linea}
    </svg>
    ${etiqueta}
    <span class="pl-lbl pl-unit">mm³/s</span>
    <span class="pl-lbl pl-y" style="top:0%">${Math.round(maxV)}</span>
    <span class="pl-lbl pl-y" style="top:50%">${Math.round(maxV / 2)}</span>
    <span class="pl-lbl pl-y" style="top:100%">0</span>
    ${limLbl}
    <span class="pl-lbl pl-x" style="left:0;transform:none">${Number(esc[0].valor)} mm³/s</span>
    <span class="pl-lbl pl-x" style="right:0;transform:none">${Number(esc[esc.length - 1].valor)} mm³/s</span>
  `;
}

function renderPlotTrajectories(geom, insp) {
  if (!geom || !geom.disponible) return "";
  const objs = geom.objetos || [];
  const cruces = geom.cruces || [];
  const perfil = geom.perfil_xz || [];
  const h1 = geom.huella_capa1 || null;
  const W = 760, H = 225;
  const isXY = state.trajProj === "xy";

  let metaParts = [];
  if (geom.altura_max_mm != null) metaParts.push(`${state.lang === "en" ? "Max height" : "Altura máx."}: ${Number(geom.altura_max_mm).toFixed(1)} mm`);
  if (h1 && (Number(h1.ancho_x_mm || 0) >= 0.5 || Number(h1.ancho_y_mm || 0) >= 0.5)) {
    const ax = Number(h1.ancho_x_mm || 0), ay = Number(h1.ancho_y_mm || 0);
    const esPlacaMulti = objs.length > 1;
    const lblBase = esPlacaMulti
      ? (state.lang === "en" ? "Plate span" : "Área en placa")
      : (state.lang === "en" ? "Base footprint" : "Huella base");
    if (ax >= 0.5 && ay >= 0.5) {
      metaParts.push(`${lblBase}: ${ax.toFixed(1)}×${ay.toFixed(1)} mm`);
    } else {
      metaParts.push(`${state.lang === "en" ? "Base span" : "Ancho base"}: ${Math.max(ax, ay).toFixed(1)} mm`);
    }
  }
  if (geom.relacion_altura_base != null) {
    metaParts.push(`${state.lang === "en" ? "H/base ratio" : "Relación H/base"}: ${Number(geom.relacion_altura_base).toFixed(2)}×`);
  }
  metaParts.push(geom.tiene_brim
    ? `Brim: ${geom.brim_type || "ON"}`
    : (state.lang === "en" ? "No brim declared" : "Sin brim declarado"));
  if (geom.cobertura_parcial) {
    metaParts.push(state.lang === "en" ? "Partial coverage (250k cap)" : "Cobertura parcial (tope 250k)");
  }
  const metaHtml = `<div class="traj-meta-bar mono">${metaParts.map(p => `<span>${escHtml(p)}</span>`).join("")}</div>`;

  if (isXY) {
    const xs = [], ys = [];
    objs.forEach(o => { xs.push(Number(o.x_min), Number(o.x_max)); ys.push(Number(o.y_min), Number(o.y_max)); });
    cruces.forEach(c => {
      if (c.x0 != null) xs.push(Number(c.x0));
      if (c.x1 != null) xs.push(Number(c.x1));
      if (c.y0 != null) ys.push(Number(c.y0));
      if (c.y1 != null) ys.push(Number(c.y1));
    });
    if (h1) { xs.push(Number(h1.x_min), Number(h1.x_max)); ys.push(Number(h1.y_min), Number(h1.y_max)); }
    if (!xs.length) return "";
    const minX = Math.min(...xs) - 10, maxX = Math.max(...xs) + 10;
    const minY = Math.min(...ys) - 10, maxY = Math.max(...ys) + 10;
    const spanX = Math.max(20, maxX - minX);
    const spanY = Math.max(20, maxY - minY);
    const padL = 46, padR = 24, padT = 20, padB = 28;
    const pw = W - padL - padR, ph = H - padT - padB;
    const sx = x => padL + ((x - minX) / spanX) * pw;
    const sy = y => padT + ph - ((y - minY) / spanY) * ph;

    let body = `<rect x="${padL}" y="${padT}" width="${pw}" height="${ph}" rx="5" fill="var(--panel)" stroke="var(--rule)"/>`;
    objs.forEach((o, i) => {
      const x1 = sx(Number(o.x_min)), x2 = sx(Number(o.x_max));
      const y1 = sy(Number(o.y_max)), y2 = sy(Number(o.y_min));
      const rw = Math.max(12, x2 - x1), rh = Math.max(26, y2 - y1);
      const cy = (y1 + y2) / 2;
      const ry = rh > (y2 - y1) ? (cy - rh / 2) : y1;
      const stroke = i === 0 ? "var(--muted)" : "var(--flow)";
      const fill = i === 0 ? "var(--soft)" : "var(--flow)";
      body += `<rect x="${x1.toFixed(1)}" y="${ry.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" rx="3" fill="${fill}" fill-opacity="${i === 0 ? 0.85 : 0.16}" stroke="${stroke}" stroke-width="1.5"/>`;
      body += `<text x="${(x1 + rw / 2).toFixed(1)}" y="${(ry + rh / 2 + 4).toFixed(1)}" text-anchor="middle" fill="var(--ink)" font-size="11.5" font-weight="600">${escHtml(t("hrObjLbl"))} ${o.idx || (i + 1)}</text>`;
    });
    if (h1 && h1.tramos && h1.tramos.length) {
      const trD = h1.tramos.map(s => `M${sx(s[0]).toFixed(1)} ${sy(s[1]).toFixed(1)}L${sx(s[2]).toFixed(1)} ${sy(s[3]).toFixed(1)}`).join(" ");
      body += `<path d="${trD}" fill="none" stroke="var(--flow)" stroke-width="1.2" stroke-opacity="0.55"/>`;
    }
    cruces.slice(0, 4).forEach(c => {
      if (c.x0 == null || c.x1 == null || c.y0 == null || c.y1 == null) return;
      body += `<line x1="${sx(c.x0).toFixed(1)}" y1="${sy(c.y0).toFixed(1)}" x2="${sx(c.x1).toFixed(1)}" y2="${sy(c.y1).toFixed(1)}" stroke="var(--hot)" stroke-width="2.4" stroke-dasharray="5 3"/>`;
      body += `<circle cx="${sx(c.x1).toFixed(1)}" cy="${sy(c.y1).toFixed(1)}" r="4" fill="var(--hot)"/>`;
    });
    body += `<text x="${padL + 8}" y="${padT + 15}" fill="var(--quiet)" font-size="11">${escHtml(state.lang === "en" ? "Top view X-Y · Layer 1 & crossings (mm)" : "Planta X-Y · Capa 1 y cruces (mm)")}</text>`;
    return `<div class="traj-wrap"><svg class="traj-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${body}</svg>${metaHtml}</div>`;
  }

  // Alzado X-Z (proyección real de objetos / silueta + cruces verificados del detector 3D)
  const xs = [], zs = [0];
  objs.forEach(o => { xs.push(Number(o.x_min), Number(o.x_max)); zs.push(Number(o.z_max || 0)); });
  perfil.forEach(b => { xs.push(Number(b[1]), Number(b[2])); zs.push(Number(b[0])); });
  cruces.forEach(c => {
    if (c.x0 != null) xs.push(Number(c.x0));
    if (c.x1 != null) xs.push(Number(c.x1));
    if (c.z0 != null) zs.push(Number(c.z0));
    if (c.z1 != null) zs.push(Number(c.z1));
    if (c.z_pieza_sobre != null) zs.push(Number(c.z_pieza_sobre));
  });
  if (!xs.length) return "";
  const minX = Math.min(...xs) - 14, maxX = Math.max(...xs) + 14;
  const maxZ = Math.max(...zs, 2) * 1.18;
  const spanX = Math.max(20, maxX - minX);
  const padL = 50, padR = 22, padT = 24, padB = 30;
  const pw = W - padL - padR, ph = H - padT - padB;
  const sx = x => padL + ((x - minX) / spanX) * pw;
  const sz = z => padT + ph - (Math.max(0, z) / maxZ) * ph;

  let svg = `<defs><pattern id="traj-hatch" width="7" height="7" patternTransform="rotate(45)" patternUnits="userSpaceOnUse"><line x1="0" y1="0" x2="0" y2="7" stroke="var(--hot)" stroke-width="2" stroke-opacity="0.55"/></pattern></defs>`;
  const zStep = maxZ <= 12 ? 3 : (maxZ <= 25 ? 5 : Math.ceil(maxZ / 4 / 5) * 5);
  for (let zv = 0; zv <= maxZ; zv += zStep) {
    const yy = sz(zv);
    svg += `<line x1="${padL}" y1="${yy.toFixed(1)}" x2="${W - padR}" y2="${yy.toFixed(1)}" stroke="var(--rule)" stroke-width="1"/>`;
    svg += `<text x="${padL - 7}" y="${(yy + 4).toFixed(1)}" text-anchor="end" fill="var(--quiet)" font-size="11">${Math.round(zv)} mm</text>`;
  }
  svg += `<line x1="${padL}" y1="${sz(0).toFixed(1)}" x2="${W - padR}" y2="${sz(0).toFixed(1)}" stroke="var(--outline)" stroke-width="1.5"/>`;

  if (objs.length >= 2) {
    objs.forEach((o, i) => {
      const x1 = sx(Number(o.x_min)), x2 = sx(Number(o.x_max));
      const yTop = sz(Number(o.z_max || 0)), yBot = sz(0);
      const rw = Math.max(10, x2 - x1), rh = Math.max(4, yBot - yTop);
      const isFirst = i === 0;
      svg += `<rect x="${x1.toFixed(1)}" y="${yTop.toFixed(1)}" width="${rw.toFixed(1)}" height="${rh.toFixed(1)}" rx="2" fill="${isFirst ? "var(--soft)" : "var(--flow)"}" fill-opacity="${isFirst ? 0.9 : 0.16}" stroke="${isFirst ? "var(--muted)" : "var(--flow)"}" stroke-width="1.5"/>`;
      svg += `<text x="${(x1 + rw / 2).toFixed(1)}" y="${(yTop + rh / 2 + 2).toFixed(1)}" text-anchor="middle" fill="var(--ink)" font-size="12" font-weight="700">${escHtml(t("hrObjLbl"))} ${o.idx || (i + 1)}</text>`;
      svg += `<text x="${(x1 + rw / 2).toFixed(1)}" y="${(yTop + rh / 2 + 16).toFixed(1)}" text-anchor="middle" fill="var(--muted)" font-size="10.5">${Number(o.z_max || 0).toFixed(1)} mm</text>`;
    });
  } else if (perfil.length) {
    perfil.forEach(b => {
      const x1 = sx(Number(b[1])), x2 = sx(Number(b[2])), y = sz(Number(b[0]));
      svg += `<line x1="${x1.toFixed(1)}" y1="${y.toFixed(1)}" x2="${Math.max(x1 + 3, x2).toFixed(1)}" y2="${y.toFixed(1)}" stroke="var(--flow)" stroke-width="3" stroke-opacity="0.72"/>`;
    });
  } else if (objs.length === 1) {
    const o = objs[0];
    const x1 = sx(Number(o.x_min)), x2 = sx(Number(o.x_max)), yTop = sz(Number(o.z_max || 0)), yBot = sz(0);
    svg += `<rect x="${x1.toFixed(1)}" y="${yTop.toFixed(1)}" width="${Math.max(12, x2 - x1).toFixed(1)}" height="${Math.max(4, yBot - yTop).toFixed(1)}" rx="2" fill="var(--flow)" fill-opacity="0.16" stroke="var(--flow)" stroke-width="1.5"/>`;
  }

  // Cruces reales verificados por el detector 3D (respeta traslados inclinados y bajadas verticales)
  if (cruces.length) {
    const c0 = cruces[0];
    const z0Tr = c0.z0 != null ? Number(c0.z0) : Number(c0.z1 || 0);
    const z1Tr = c0.z1 != null ? Number(c0.z1) : z0Tr;
    const zMinTr = Math.min(z0Tr, z1Tr);
    const zTopObj = c0.z_pieza_sobre != null ? Number(c0.z_pieza_sobre) : (objs[0] ? Number(objs[0].z_max || 0) : zMinTr);
    const y0Tr = sz(z0Tr);
    const y1Tr = sz(z1Tr);
    const yMinTr = sz(zMinTr);
    if (objs.length && c0.x1 != null) {
      const hitObj = objs.find(o => o.id === c0.pieza_sobre) || objs[0];
      const xMinSeg = Math.min(Number(c0.x0 ?? c0.x1), Number(c0.x1));
      const xMaxSeg = Math.max(Number(c0.x0 ?? c0.x1), Number(c0.x1));
      const hx1 = sx(Math.max(Number(hitObj.x_min), xMinSeg));
      const hx2 = sx(Math.min(Number(hitObj.x_max), xMaxSeg));
      const hwHatch = Math.max(6, hx2 - hx1);
      if (zTopObj > zMinTr) {
        svg += `<rect x="${hx1.toFixed(1)}" y="${sz(zTopObj).toFixed(1)}" width="${hwHatch.toFixed(1)}" height="${Math.max(3, yMinTr - sz(zTopObj)).toFixed(1)}" fill="url(#traj-hatch)" stroke="var(--hot)" stroke-width="1.3"/>`;
      }
    }
    if (c0.x0 != null && c0.x1 != null) {
      svg += `<line x1="${sx(Number(c0.x0)).toFixed(1)}" y1="${y0Tr.toFixed(1)}" x2="${sx(Number(c0.x1)).toFixed(1)}" y2="${y1Tr.toFixed(1)}" stroke="var(--hot)" stroke-width="2.4" stroke-dasharray="6 4"/>`;
      svg += `<circle cx="${sx(Number(c0.x1)).toFixed(1)}" cy="${y1Tr.toFixed(1)}" r="4.5" fill="var(--hot)"/>`;
    }
    const lblX = Math.min(W - padR - 196, Math.max(padL + 6, c0.x1 != null ? sx(Number(c0.x1)) - 20 : padL + 40));
    const lblY = Math.max(4, sz(zTopObj) - 24);
    const hVal = c0.holgura_mm != null ? `${Number(c0.holgura_mm).toFixed(2)} mm` : "";
    const zEf = (c0.z_pieza_sobre != null && c0.holgura_mm != null) ? (Number(c0.z_pieza_sobre) + Number(c0.holgura_mm)) : zMinTr;
    const zLbl = Math.abs(z0Tr - z1Tr) >= 0.05 ? `Z ${zEf.toFixed(1)} mm (${z0Tr.toFixed(1)}→${z1Tr.toFixed(1)})` : `Z ${zEf.toFixed(1)} mm`;
    const badgeTxt = `${zLbl} · ${hVal} (L${c0.linea || ""})`;
    const badgeW = Math.max(176, Math.min(340, Math.round(badgeTxt.length * 6.9 + 20)));
    const lblXAdj = Math.min(W - padR - badgeW, Math.max(padL + 6, c0.x1 != null ? sx(Number(c0.x1)) - 20 : padL + 40));
    svg += `<g transform="translate(${lblXAdj.toFixed(1)}, ${lblY.toFixed(1)})"><rect x="0" y="0" width="${badgeW}" height="20" rx="4" fill="var(--hot-tint)" stroke="var(--hot)"/><text x="${(badgeW / 2).toFixed(1)}" y="13.5" text-anchor="middle" fill="var(--hot)" font-size="11" font-weight="700">${escHtml(badgeTxt)}</text></g>`;
  }

  // Línea láser horizontal sincronizada con Altura Z
  if (state.alturaMm != null && isFinite(state.alturaMm) && state.alturaMm >= 0) {
    const ySel = sz(Number(state.alturaMm));
    svg += `<line x1="${padL}" y1="${ySel.toFixed(1)}" x2="${W - padR}" y2="${ySel.toFixed(1)}" stroke="var(--brand-blue)" stroke-width="1.3" stroke-dasharray="4 4"/>`;
    const zTag = `Z = ${Number(state.alturaMm).toFixed(1)} mm${insp && insp.capa_objetivo ? ` · C${insp.capa_objetivo}` : ""}`;
    svg += `<g transform="translate(${W - padR - 144}, ${Math.max(4, ySel - 22).toFixed(1)})"><rect x="0" y="0" width="142" height="19" rx="4" fill="var(--panel)" stroke="var(--brand-blue)"/><text x="71" y="13" text-anchor="middle" fill="var(--brand-blue)" font-size="11" font-weight="600">${escHtml(zTag)}</text></g>`;
  }

  svg += `<text x="${padL}" y="14" fill="var(--quiet)" font-size="11">${escHtml(state.lang === "en" ? "Elevation X-Z (mm)" : "Alzado X-Z (mm)")}</text>`;
  return `<div class="traj-wrap"><svg class="traj-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">${svg}</svg>${metaHtml}</div>`;
}

function renderPlotExtrusionTime(capasInsp, insp) {
  const pts = (capasInsp || []).filter(r => r && r.c != null && r.dt != null && Number(r.dt) > 0);
  if (!pts.length) return "";
  const vals = pts.map(p => Number(p.dt));
  const rawMax = Math.max(...vals, 4);
  const stepY = rawMax <= 10 ? 2 : (rawMax <= 30 ? 5 : Math.ceil(rawMax / 4 / 5) * 5);
  const maxY = Math.ceil(rawMax / stepY) * stepY;
  const W = 780, H = 200;
  const cMin = Number(pts[0].c), cMax = Number(pts[pts.length - 1].c);
  const spanC = Math.max(1, cMax - cMin);
  const xPx = c => ((c - cMin) / spanC) * W;
  const yPx = v => H - (Math.max(0, v) / maxY) * H;
  const xPct = c => ((c - cMin) / spanC) * 100;
  const yPct = v => (1 - Math.max(0, v) / maxY) * 100;

  const traceD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${xPx(Number(p.c)).toFixed(1)} ${yPx(Number(p.dt)).toFixed(1)}`).join(" ");
  const areaD = `${traceD} V${H} H0 Z`;
  const yTicks = [];
  for (let v = 0; v <= maxY; v += stepY) yTicks.push(v);
  const gridD = yTicks.map(v => `M0 ${yPx(v).toFixed(1)}H${W}`).join(" ");
  const yHtml = yTicks.map(v => `<span class="pl-lbl pl-y" style="top:${yPct(v).toFixed(2)}%">${v}</span>`).join("");

  let inspSvg = "", inspLbl = "";
  if (insp && insp.disponible && insp.capa_objetivo != null) {
    const ic = Number(insp.capa_objetivo);
    const ix = xPx(ic), bx1 = xPx(insp.ventana.capa_desde), bx2 = Math.max(bx1 + 6, xPx(insp.ventana.capa_hasta));
    inspSvg = `<rect x="${bx1.toFixed(1)}" y="0" width="${(bx2 - bx1).toFixed(1)}" height="${H}" fill="var(--brand-blue)" fill-opacity=".11"/><line x1="${ix.toFixed(1)}" y1="0" x2="${ix.toFixed(1)}" y2="${H}" stroke="var(--brand-blue)" stroke-width="1.6" stroke-dasharray="4 3"/>`;
    const ixPct = Math.max(12, Math.min(88, xPct(ic)));
    inspLbl = `<span class="pl-lbl pl-height-lbl mono" style="left:${ixPct.toFixed(2)}%">Z = ${insp.altura_mm.toFixed(1)} mm · C${ic}</span>`;
  }
  const unitTxt = state.lang === "en" ? "s (extrusion dt)" : "s (dt extrusión)";
  return `
    <svg class="chart-svg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
      <path d="${gridD}" fill="none" stroke="var(--rule)"/>
      ${inspSvg}
      <path d="${areaD}" fill="var(--flow)" fill-opacity=".12"/>
      <path d="${traceD}" fill="none" stroke="var(--flow)" stroke-width="2.2" vector-effect="non-scaling-stroke"/>
    </svg>
    <span class="pl-lbl pl-unit">${escHtml(unitTxt)}</span>
    ${yHtml}
    ${inspLbl}
    <span class="pl-lbl pl-x" style="left:0;transform:none">C${cMin}</span>
    <span class="pl-lbl pl-x" style="right:0;transform:none">C${cMax}</span>
  `;
}

function renderEmptyStage(ctx, m, bloqueo) {
  const imgInfo = ctx.imagen_impresora || {};
  const media = (imgInfo.disponible && imgInfo.data_uri)
    ? `<img src="${escHtml(imgInfo.data_uri)}" alt="${escHtml(ctx.impresora || "3D Printer")}" />`
    : SVG_IMPRESORA_RESPALDO;
  const limNote = m.pref != null
    ? (state.lang === "en" ? ` (${Number(m.pref).toFixed(1)} mm³/s profile limit)` : ` (límite configurado: ${Number(m.pref).toFixed(1)} mm³/s)`)
    : "";
  const demoBtn = `<button type="button" class="ui-btn" style="height:36px;" onclick="abrirDemo('by_object_14_4')">${SVG_IC.flow}<span>${escHtml(t("demoTryBtn"))}</span></button>`;
  const btns = TIENE_PUENTE_ORCA
    ? `<div class="empty-btns">
         <button type="button" class="${bloqueo ? 'ui-btn' : 'copy-btn'}" style="height:36px;font-size:13px;" onclick="abrirSelectorGcode()">${SVG_IC.folder}<span>${escHtml(t("openGcode"))}</span></button>
         <button type="button" class="ui-btn" style="height:36px;" onclick="abrirPipeTip()">${SVG_IC.zap}<span>${escHtml(t("emptyBtnAuto"))}</span></button>
         ${demoBtn}
       </div>`
    : `<div class="empty-btns">${demoBtn}</div>`;
  return `
    <div class="empty-stage">
      <div class="empty-printer">${media}</div>
      <div class="empty-copy">
        <h3>${escHtml(t("emptyTitle"))}</h3>
        <p>${escHtml(t("emptyDesc"))}${escHtml(limNote)}</p>
        ${btns}
      </div>
    </div>
  `;
}

/* ================= MINI FICHA PDF (1 HOJA CARTA) ================= */
function construirSvgPrint(m) {
  const gTerm = DATOS.grafica_termica || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const pr = DATOS.prueba || {};
  const W = 680, H = 148, pL = 38, pR = 16, pT = 14, pB = 22;
  const pw = W - pL - pR, ph = H - pT - pB;

  if (gTerm.disponible && gTerm.puntos && gTerm.puntos.length >= 2) {
    const pts = gTerm.puntos;
    const temps = pts.map(p => Number(p.boq_real_c)).filter(v => isFinite(v));
    const tieneObj = gTerm.objetivo_c != null && isFinite(Number(gTerm.objetivo_c));
    const obj = tieneObj ? Number(gTerm.objetivo_c) : null;
    const minT = Math.floor((obj != null ? Math.min(...temps, obj - 3) : Math.min(...temps)) - 1);
    const maxT = Math.ceil((obj != null ? Math.max(...temps, obj + 3) : Math.max(...temps)) + 1);
    const xOf = i => (pL + (i / (pts.length - 1)) * pw).toFixed(1);
    const yOf = v => (pT + (1 - (v - minT) / Math.max(6, maxT - minT)) * ph).toFixed(1);
    const poly = pts.map((p, i) => `${xOf(i)},${yOf(Number(p.boq_real_c))}`).join(" ");
    const objSvg = obj != null
      ? `<line x1="${pL}" y1="${yOf(obj)}" x2="${W - pR}" y2="${yOf(obj)}" stroke="#15803D" stroke-width="1.2" stroke-dasharray="4 3"/>
         <text x="${W - pR}" y="${Math.max(11, Number(yOf(obj)) - 3)}" text-anchor="end" font-size="9" font-family="monospace" fill="#15803D">${escHtml(t("chartObj"))}: ${obj.toFixed(0)} °C</text>`
      : "";
    return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="145">
      ${objSvg}
      <polyline fill="none" stroke="#1E5BC6" stroke-width="2" points="${poly}"/>
      <text x="${pL}" y="${H - 5}" font-size="9" font-family="monospace" fill="#526071">${escHtml(t("chartLayerPrefix") + pts[0].capa)}</text>
      <text x="${W - pR}" y="${H - 5}" text-anchor="end" font-size="9" font-family="monospace" fill="#526071">${escHtml(t("chartLayerPrefix") + pts[pts.length - 1].capa)}</text>
    </svg>`;
  }
  if (gFlow.disponible && gFlow.puntos && gFlow.puntos.length >= 2) {
    const pts = gFlow.puntos;
    const lim = Number(gFlow.limite_perfil_mm3s || 0);
    const vals = pts.map(p => Number(p.flujo_mm3s || 0));
    const maxF = Math.max(...vals, lim * 1.15, 10);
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
  if (esPruebaFlujoMaximo() && pr.escalones_resumen && pr.escalones_resumen.length) {
    const esc = pr.escalones_resumen;
    const maxV = Math.max(...esc.map(e => Number(e.valor || 0)), 1);
    const bw = Math.max(2, pw / esc.length - 1.5);
    const rects = esc.map((e, i) => {
      const x = (pL + (i / esc.length) * pw).toFixed(1);
      const bh = ((Number(e.valor || 0) / maxV) * ph).toFixed(1);
      const y = (pT + ph - Number(bh)).toFixed(1);
      const fallado = state.alturaMm != null && e.z_hasta != null && e.z_hasta >= state.alturaMm;
      return `<rect x="${x}" y="${y}" width="${bw.toFixed(1)}" height="${bh}" fill="${fallado ? "#E85222" : "#1E5BC6"}" fill-opacity="${fallado ? "0.4" : "0.85"}"/>`;
    }).join("");
    return `<svg viewBox="0 0 ${W} ${H}" width="100%" height="145">
      ${rects}
      <text x="${pL}" y="${H - 5}" font-size="9" font-family="monospace" fill="#526071">${escHtml(String(esc[0].valor || "") + " mm³/s")}</text>
      <text x="${W - pR}" y="${H - 5}" text-anchor="end" font-size="9" font-family="monospace" fill="#526071">${escHtml(String(esc[esc.length - 1].valor || "") + " mm³/s")}</text>
    </svg>`;
  }
  return `<div style="padding:18px;text-align:center;font-size:8.5pt;color:#526071;">${escHtml(t("chartEmpty"))}</div>`;
}

function etiquetaSeveridad(sev) {
  const s = String(sev || "").toUpperCase();
  if (state.lang === "en") {
    if (s === "ROJO") return "RED";
    if (s === "AMARILLO") return "AMBER";
    if (s === "VERDE") return "GREEN";
  }
  return s || "OK";
}

function construirHojaPdf() {
  const sheet = document.getElementById("print-sheet");
  if (!sheet) return;
  const ctx = DATOS.contexto || {};
  const aj = DATOS.ajustes_orca || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const m = metricasActuales();
  const mg = margenActual(m);
  const insp = inspeccionarAlturaLocal(state.alturaMm, mg);
  const bn = cuelloActual(m);
  const fmt = v => v != null ? Number(v).toFixed(1) : "—";
  const avisos = avisosEfectivos(m, mg);
  const techoPdf = m.techo;

  const tieneRojoPdf = avisos.some(a => a.severidad === "ROJO");
  const tieneAmPdf = avisos.some(a => a.severidad === "AMARILLO");
  let bnTituloPdf = bn.titulo || "—";
  let bnSevPdf = bn.severidad;
  if (bn.tipo === "SOLO_PREVUELO") {
    bnSevPdf = tieneRojoPdf ? "ROJO" : (tieneAmPdf ? "AMARILLO" : "OK");
    const hPdf = avisos.filter(a => a.categoria !== "FALTANTE" && a.codigo !== "CAMARA_NO_DEFINIDA");
    if (hPdf.length) bnTituloPdf = (ctx.solo_perfil ? "Perfil activo: " : "Pre-vuelo: ") + hPdf[0].titulo;
    else bnTituloPdf = ctx.solo_perfil ? "Perfil activo revisado" : "Pre-vuelo G-code completado";
  }
  const sevCls = bnSevPdf === "ROJO" ? "err" : (bnSevPdf === "AMARILLO" ? "warn" : (bnSevPdf === "OK" ? "ok" : ""));
  const kpiFlowVal = techoPdf != null ? `${fmt(techoPdf)} mm³/s` : (m.sliceP98 != null ? `P98 ${fmt(m.sliceP98)}` : "—");
  const kpiFlowSub = techoPdf != null
    ? `${t("quality")} ${fmt(m.q)} · ${t("speed")} ${fmt(m.s)} [${etiquetaOrigen("DERIVADO")}]`
    : (gFlow.pico_max_mm3s != null ? `${t("chartPeak")} ${fmt(gFlow.pico_max_mm3s)} mm³/s (L${gFlow.capa_pico_max || "?"}) [G-CODE]` : `[${etiquetaOrigen("NO_EVALUABLE")}]`);
  const kpiProfVal = mg.limNoComp
    ? (state.lang === "en" ? "Not comparable" : "No comparable")
    : (m.pref != null ? `${fmt(m.pref)} mm³/s` : "—");
  const kpiProfSub = esPruebaFlujoMaximo()
    ? (techoPdf != null ? `${t("mtCalibRec")} ${fmt(m.active)} mm³/s (${mg.objetivoPct}%) [${etiquetaOrigen("DERIVADO")}]` : `[${etiquetaOrigen(mg.origenDeclarado)}]`)
    : ((mg.margenPct != null)
        ? `${t("mtMargin")} ${mg.margenPct > 0 ? "+" : ""}${mg.margenPct.toFixed(1)} % @ ${mg.objetivoPct}% [${etiquetaOrigen("DERIVADO")}]`
        : ((!mg.limNoComp && m.sliceP98 != null && m.pref) ? `${Math.round((m.sliceP98 / m.pref) * 100)} % P98 / ${state.lang === "en" ? "profile" : "perfil"} [${etiquetaOrigen(mg.origenDeclarado)}]` : `[${etiquetaOrigen(mg.origenDeclarado)}]`));
  const tC1 = aj.nozzle_temperature_initial_layer_actual;
  const tC = aj.nozzle_temperature;
  const kpiTempVal = tC != null ? `${Math.round(tC)} °C` : "—";
  const kpiTempSub = `C1 ${tC1 != null ? Math.round(tC1) + "°" : "—"} · ${t("physBed")} ${ctx.cama_temp_c != null ? Math.round(ctx.cama_temp_c) + "°" : "—"}`;
  const paTxt = ctx.pa_activo ? (ctx.pa_valor != null ? Number(ctx.pa_valor).toFixed(3) : "On") : t("chipOff");
  const fanTxt = (ctx.fan_min_pct != null || ctx.fan_max_pct != null)
    ? `${Math.round(ctx.fan_min_pct ?? 0)}–${Math.round(ctx.fan_max_pct ?? ctx.fan_min_pct ?? 0)}%` : "—";
  const retTxt = ctx.retraccion_mm != null ? `${Number(ctx.retraccion_mm).toFixed(1)} mm` : "—";
  const kpiPhysVal = `PA ${paTxt}`;
  const kpiPhysSub = `${t("physFan")} ${fanTxt} · ${t("physRetract")} ${retTxt}`;

  const filas = [];
  if (avisos.length) {
    avisos.forEach(a => {
      const cls = a.severidad === "ROJO" ? "err" : "warn";
      filas.push(`<tr>
        <td><b>${escHtml(traducirTextoDinamico(a.titulo))}</b></td>
        <td><span class="ps-tag ${cls}">${escHtml(etiquetaSeveridad(a.severidad))}</span></td>
        <td>${escHtml(traducirTextoDinamico(a.detalle))}</td>
        <td><span class="ps-tag">${escHtml(etiquetaOrigen(a.origen || "G-CODE"))}</span></td>
      </tr>`);
    });
  } else {
    filas.push(`<tr>
      <td><b>${escHtml(t("compEnv"))}</b></td>
      <td><span class="ps-tag ok">OK</span></td>
      <td>${escHtml(t("findingsAllOk"))}</td>
      <td><span class="ps-tag">G-CODE</span></td>
    </tr>`);
  }
  if (insp && insp.disponible) {
    filas.push(`<tr>
      <td><b>${escHtml(t("hrTitle").replace("{z}", insp.altura_mm.toFixed(1)))}</b></td>
      <td><span class="ps-tag">${escHtml(t("hrLayers").replace("{a}", insp.ventana.capa_desde).replace("{b}", insp.ventana.capa_hasta))}</span></td>
      <td>${escHtml(insp.resumen)}</td>
      <td><span class="ps-tag">${escHtml(t("originMeasured"))}</span></td>
    </tr>`);
  }
  const comps = { ...DATOS.componentes };
  if (String(comps.boquilla?.valor).endsWith("mm³/s")) {
    comps.boquilla = techoPdf == null
      ? { ...comps.boquilla, estado: "NO_EVALUABLE", etiqueta: "Sin dato", valor: "—", detalle: t("measureFirst"), origen: "NO_EVALUABLE" }
      : { ...comps.boquilla, valor: `${fmt(techoPdf)} mm³/s` };
  }
  [[t("compHeater"), comps.calentador], [t("compNozzle"), comps.boquilla], [t("compRhythm"), comps.ritmo]].forEach(([nom, c]) => {
    if (!c) return;
    const cls = c.estado === "OK" ? "ok" : (c.estado === "ERROR" ? "err" : (c.estado === "AVISO" ? "warn" : ""));
    const etq = nom === t("compNozzle") ? traducirTextoDinamico(fmtBoquilla(c.etiqueta)) : traducirTextoDinamico(c.etiqueta || "—");
    filas.push(`<tr>
      <td><b>${escHtml(nom)}</b></td>
      <td><span class="ps-tag ${cls}">${escHtml(etq)}</span></td>
      <td>${escHtml(traducirTextoDinamico((c.valor && c.valor !== "—" ? c.valor + " · " : "") + (c.detalle || "")))}</td>
      <td><span class="ps-tag">${escHtml(etiquetaOrigen(c.origen || "NO_EVALUABLE"))}</span></td>
    </tr>`);
  });

  const durTxt = fmtDurShort(ctx.duracion_planeada_s);
  const subMeta = [
    traducirTextoDinamico(ctx.impresora || "OrcaSlicer"),
    `${ctx.boquilla_diametro_mm ? ctx.boquilla_diametro_mm + " mm · " : ""}${fmtBoquilla(ctx.boquilla_material)}`,
    traducirTextoDinamico(ctx.material || "—"),
    ctx.total_capas ? `${ctx.total_capas} ${t("chartLayers")}` : "",
    durTxt,
    ctx.filamento_estimado_g ? `${Number(ctx.filamento_estimado_g).toFixed(1)} g` : ""
  ].filter(Boolean).join(" · ");

  const demoPdfNote = DATOS.es_demo
    ? `<div style="font-size:8pt;font-weight:700;color:#1E5BC6;margin-bottom:2px;">${escHtml(state.lang === "en" ? (DATOS.nota_demo_en || t("demoBarLbl")) : (DATOS.nota_demo || t("demoBarLbl")))}</div>`
    : "";

  sheet.innerHTML = `
    <div class="ps-header">
      <div class="ps-brand">${SVG_LOGO_R_PDF}<div><div class="ps-title">${escHtml(t("pdfDocTitle"))}</div><div class="ps-sub">${escHtml(t("pdfDocSub"))}</div></div></div>
      <div class="ps-meta"><div><b>${escHtml(ctx.archivo_gcode || "OrcaSlicer")}</b></div><div>SHA-256: ${escHtml(ctx.sha256_16 || "—")} · ${escHtml((DATOS.generado_utc || "").replace("T", " ").replace("Z", " UTC"))}</div></div>
    </div>
    <div class="ps-banner ${sevCls}">
      ${demoPdfNote}
      <div style="font-weight:800;font-size:10.5pt;">${escHtml(traducirTextoDinamico(bnTituloPdf))}</div>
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
      <thead><tr><th style="width:26%;">${escHtml(t("pdfColCheck"))}</th><th style="width:14%;">${escHtml(t("pdfColStatus"))}</th><th>${escHtml(t("pdfColVal"))}</th><th style="width:15%;">${escHtml(t("pdfColOrigin"))}</th></tr></thead>
      <tbody>${filas.join("")}</tbody>
    </table>
    <div class="ps-footer">
      <div class="ps-foot-box"><div style="font-weight:800;color:#14171C;margin-bottom:2px;">${escHtml(t("pdfFootCheckT"))}</div><div>${escHtml(t("pdfFootCheckB"))}</div></div>
      <div class="ps-foot-box"><div style="font-weight:800;color:#1E5BC6;margin-bottom:2px;">${escHtml(t("pdfFootCoreT"))}</div><div>${escHtml(t("pdfFootCoreB"))}</div></div>
    </div>
  `;
}

function exportarPdf() {
  cerrarMenus();
  construirHojaPdf();
  if (typeof window.print === "function") window.print();
}

/* ================= RENDER PRINCIPAL ================= */
function iconoHallazgo(cod) {
  if (cod === "SALTO_TERMICO_C1_C2" || cod === "BOQUILLA_CAPA1_FUERA_RANGO" || cod === "BOQUILLA_CUERPO_FUERA_RANGO" || cod === "CAMA_FRIA_MATERIAL_TECNICO" || cod === "CAMARA_BAJA_MEDIDA") return SVG_IC.thermo;
  if (cod === "VENTILADOR_ALTO_TECNICO" || cod === "VENTILADOR_APAGADO_PLA") return SVG_IC.fan;
  if (cod === "PA_ALTO_POSIBLE_BOWDEN") return SVG_IC.gauge;
  if (cod === "BOQUILLA_LATON_ABRASIVO" || cod === "CAPA_EXCEDE_BOQUILLA" || cod === "CAPA_ALTA_BOQUILLA") return SVG_IC.nozzle;
  if (cod === "PICO_FLUJO_CERCA_TECHO") return SVG_IC.flow;
  return SVG_IC.warn;
}

function nombresAbrasivos(ctx) {
  const slots = ctx.slots_abrasivos || [];
  if (slots.length) return slots.map(s => `${s.material} (T${s.slot})`).join(", ");
  if (ctx.materiales_abrasivos?.length) return ctx.materiales_abrasivos.join(", ");
  // Informes antiguos sin desglose de slots.
  return String(ctx.material || "").split(/[;,+]/).map(s => s.trim())
    .filter(s => /(?:^|[\s_-])(?:CF|GF|Glow)(?:$|[\s_-])|carbon|fibra|fosforescente|luminoso/i.test(s))
    .join(", ");
}

function formatearFilaHallazgo(a, ctx, aj) {
  const cod = String(a.codigo || "");
  const isHot = a.severidad === "ROJO";
  let titulo = traducirTextoDinamico(a.titulo || "");
  let valor = "";
  let detalle = "";

  if (cod === "SALTO_TERMICO_C1_C2") {
    const t1 = aj.nozzle_temperature_initial_layer_actual;
    const tc = aj.nozzle_temperature;
    titulo = state.lang === "en" ? "Thermal jump" : "Salto térmico";
    if (t1 != null && tc != null) {
      valor = `Δ ${Math.abs(Math.round(t1 - tc))} °C`;
      detalle = state.lang === "en"
        ? `Layer 1 → body · ${Math.round(t1)} → ${Math.round(tc)} °C`
        : `Capa 1 → cuerpo · ${Math.round(t1)} → ${Math.round(tc)} °C`;
    }
  } else if (cod === "VENTILADOR_ALTO_TECNICO") {
    const familia = ctx.familia_material || "ASA";
    const fam = (ctx.materiales_abrasivos || []).find(s => s.toUpperCase().startsWith(familia + "-")) || familia;
    titulo = state.lang === "en" ? `High fan on ${fam}` : `Ventilador alto en ${fam}`;
    if (ctx.fan_min_pct != null && ctx.fan_max_pct != null && ctx.fan_min_pct !== ctx.fan_max_pct) {
      valor = `${Math.round(ctx.fan_min_pct)}–${Math.round(ctx.fan_max_pct)} %`;
    } else if (ctx.fan_max_pct != null) {
      valor = `${Math.round(ctx.fan_max_pct)} %`;
    }
  } else if (cod === "VENTILADOR_APAGADO_PLA") {
    titulo = state.lang === "en" ? "Part fan off on PLA" : "Ventilador apagado en PLA";
    valor = "0 %";
  } else if (cod === "PA_ALTO_POSIBLE_BOWDEN") {
    titulo = state.lang === "en" ? "High Pressure Advance" : "Pressure Advance alto";
    valor = ctx.pa_valor != null ? Number(ctx.pa_valor).toFixed(3) : "> 0.12";
  } else if (cod === "BOQUILLA_LATON_ABRASIVO") {
    const nombre = nombresAbrasivos(ctx);
    titulo = state.lang === "en" ? `Brass nozzle + ${nombre || "abrasive"}` : `Latón con ${nombre || "abrasivo"}`;
    valor = state.lang === "en" ? "Critical" : "Crítico";
    detalle = traducirTextoDinamico(a.detalle || "");
  } else if (cod === "CAMARA_BAJA_MEDIDA") {
    titulo = traducirTextoDinamico(a.titulo || "");
    detalle = traducirTextoDinamico(a.detalle || "");
  } else {
    detalle = traducirTextoDinamico(a.detalle || "");
  }

  return `<li class="${isHot ? "is-hot" : ""}">
    ${iconoHallazgo(cod)}
    <span class="item-title" title="${escHtml(titulo)}">${escHtml(titulo)}</span>
    <strong>${escHtml(valor)}</strong>
    ${detalle ? `<p class="detail">${escHtml(detalle)}</p>` : ""}
  </li>`;
}

function render() {
  const m = metricasActuales();
  const mg = margenActual(m);
  const insp = inspeccionarAlturaLocal(state.alturaMm, mg);
  const ctx = DATOS.contexto || {};
  const comps = DATOS.componentes || {};
  const bn = cuelloActual(m);
  const pr = DATOS.prueba || {};
  const aj = DATOS.ajustes_orca || {};
  const gFlow = DATOS.grafica_flujo_capas || {};
  const gTerm = DATOS.grafica_termica || {};
  const isLight = state.modo === "light";
  const fmt = v => v != null ? Number(v).toFixed(1) : "—";

  // Tema y estilo
  document.documentElement.lang = state.lang === "en" ? "en" : "es-MX";
  const shell = document.getElementById("app-shell");
  shell.className = `app-shell skin-${state.estilo}${isLight ? " light" : ""}`;

  ["macos27", "win11", "orca"].forEach(k => {
    const el = document.getElementById("b-" + k);
    if (el) el.classList.toggle("active", state.estilo === k);
  });
  document.getElementById("b-dark").classList.toggle("active", !isLight);
  document.getElementById("b-light").classList.toggle("active", isLight);
  document.getElementById("b-lang-es").classList.toggle("active", state.lang === "es");
  document.getElementById("b-lang-en").classList.toggle("active", state.lang === "en");

  // Textos del header y menú Opciones
  const verEl = document.getElementById("brand-version");
  if (verEl) verEl.textContent = `v${DATOS.version || "0.4.1"}`;
  document.getElementById("lbl-open-gcode").textContent = t("openGcode");
  document.getElementById("lbl-options").textContent = t("optionsBtn");
  document.getElementById("lbl-opt-prof").textContent = t("optProf");
  document.getElementById("lbl-opt-csv").textContent = t("optCsv");
  document.getElementById("lbl-opt-csv-sub").textContent = t("optCsvSub");
  const dockOptLbl = document.getElementById("lbl-opt-dock");
  if (dockOptLbl) dockOptLbl.textContent = t("optDock");
  document.getElementById("lbl-opt-comm").textContent = t("optComm");
  document.getElementById("lbl-opt-demo").textContent = t("optDemo");
  document.getElementById("lbl-opt-demo-sub").textContent = t("optDemoSub");
  document.getElementById("lbl-opt-guide").textContent = t("optGuide");
  document.getElementById("lbl-opt-mode").textContent = t("optMode");
  document.getElementById("lbl-opt-style").textContent = t("optStyle");
  document.getElementById("lbl-opt-lang").textContent = t("optLang");
  document.getElementById("b-dark").textContent = t("darkLbl");
  document.getElementById("b-light").textContent = t("lightLbl");
  setStatusTxt(state.fuenteTxt || ctx.archivo_gcode || t("ready"));

  // Franja de hardware
  document.getElementById("hw-printer").textContent = traducirTextoDinamico(ctx.impresora || (state.lang === "en" ? "Printer" : "Impresora"));
  const diamTxt = ctx.boquilla_diametro_mm ? `${ctx.boquilla_diametro_mm} mm` : "—";
  const boqMatDecl = esBoquillaDeclarada(ctx.boquilla_material);
  document.getElementById("hw-nozzle").textContent = boqMatDecl
    ? `${t("nozzleLbl")} ${diamTxt} · ${fmtBoquilla(ctx.boquilla_material)}`
    : `${t("nozzleLbl")} ${diamTxt}`;

  const colores = (ctx.colores_filamento || []).filter(c => /^#[0-9a-fA-F]{6}$/.test(String(c))).slice(0, 16);
  document.getElementById("hw-swatches").innerHTML = colores.map((c, idx) =>
    `<i style="background:${escHtml(c)}" title="T${idx + 1} · ${escHtml(c)}"></i>`
  ).join("");
  document.getElementById("hw-material").textContent = traducirTextoDinamico(ctx.material || "—");
  for (const id of ["hw-printer", "hw-material"]) {
    const el = document.getElementById(id);
    el.title = el.textContent;
  }

  const esSoloPerfil = !!ctx.solo_perfil || (!ctx.total_capas && !gFlow.disponible && !gTerm.disponible && !pr.reconocida);
  const totCapas = ctx.total_capas || 0;
  const conExtr = ctx.capas_con_extrusion || (gFlow.puntos ? gFlow.puntos.length : 0);
  const layerUnit = totCapas === 1 ? (state.lang === "en" ? "layer" : "capa") : t("layersWord");
  const layersTxt = totCapas > 0
    ? (conExtr > 0 && conExtr !== totCapas ? `${totCapas} ${layerUnit} (${conExtr} ${t("withExtrusion")})` : `${totCapas} ${layerUnit}`)
    : t("noLayersYet");
  document.getElementById("hw-layers").textContent = layersTxt;

  const durTxt = fmtDurShort(ctx.duracion_planeada_s);
  document.getElementById("hw-time-wrap").classList.toggle("hidden", !durTxt);
  document.getElementById("hw-time").textContent = durTxt || "";

  const diffEl = document.getElementById("hw-diff-chip");
  const diffAnt = (DATOS.resumen_tarjetita || {}).diff_anterior || null;
  if (diffEl) {
    const showDiff = !!(diffAnt && diffAnt.disponible);
    diffEl.classList.toggle("hidden", !showDiff);
    if (showDiff) diffEl.textContent = state.lang === "en" ? (diffAnt.texto_en || diffAnt.texto_es || "") : (diffAnt.texto_es || "");
  }

  // Determinar hallazgos vs datos faltantes (R04: usa fuente común dinámica avisosEfectivos)
  const avisosAll = avisosEfectivos(m, mg);
  const hallazgosAll = avisosAll.filter(a => a.categoria !== "FALTANTE" && a.codigo !== "CAMARA_NO_DEFINIDA");
  const faltantesAvisos = avisosAll.filter(a => a.categoria === "FALTANTE" || a.codigo === "CAMARA_NO_DEFINIDA");

  const tieneVernier = !!(pr.reconocida && pr.tipo === "FLUJO_MAXIMO" && pr.escalones_resumen && pr.escalones_resumen.length > 0);
  const tieneTerm = !!(gTerm.disponible && gTerm.puntos && gTerm.puntos.length >= 2);
  const tieneFlow = !!(gFlow.disponible && gFlow.puntos && gFlow.puntos.length);

  // Construir encabezado de decisión (Hero)
  let statusCls = "ok", statusIc = SVG_IC.ok, statusTxt = t("statusOk");
  let heroTitle = "", heroBadge = "", heroBadgeCls = "ok";
  let findingHtml = "", adviceHtml = "";
  let heroAvisoCodigo = null;

  const picoMax = gFlow.pico_max_mm3s != null ? Number(gFlow.pico_max_mm3s) : (m.sliceP98 != null ? Number(m.sliceP98) : null);
  const limPref = m.pref != null ? Number(m.pref) : null;
  const flujoExcede = gFlow.flujo_exceso_perfil_detectado != null
    ? (!tieneVernier && !!gFlow.flujo_exceso_perfil_detectado)
    : (!tieneVernier && tieneFlow && picoMax != null && limPref && limPref > 0 && picoMax > limPref * 1.15);
  const flujoTopado = !tieneVernier && tieneFlow && !flujoExcede && !gFlow.flujo_perfil_es_minimo_multislot && (gFlow.capas_topadas_total || 0) > 0 && limPref && limPref > 0;
  const maxExcedeMedidoHero = !tieneVernier && (mg.maxExcedeMedido || mg.maxExcedeTechoOp);

  const bloqueo = hallazgosAll.find(a => a.codigo === "BOQUILLA_LATON_ABRASIVO");
  const bloqueoTraslado = hallazgosAll.find(a => a.codigo === "TRASLADO_BAJO_POR_OBJETO");
  const conTope = tieneVernier && m.techo != null;
  const objetivo = t(state.goal);
  const porcentaje = m.activePct;
  if (bloqueo) {
    heroAvisoCodigo = bloqueo.codigo;
    statusCls = heroBadgeCls = "";
    statusIc = SVG_IC.warn;
    statusTxt = esSoloPerfil ? t("statusProfileRisk") : t("statusFix");
    heroTitle = state.lang === "en" ? "Incompatible brass nozzle" : "Boquilla de latón incompatible";
    heroBadge = state.lang === "en" ? "Critical" : "Crítico";
    const culpable = escHtml(nombresAbrasivos(ctx) || (state.lang === "en" ? "Abrasive filament" : "Filamento abrasivo"));
    findingHtml = state.lang === "en"
      ? `Abrasive filler in <strong>${culpable}</strong> wears down the brass nozzle.`
      : `La carga abrasiva de <strong>${culpable}</strong> desgasta la boquilla de latón.`;
    adviceHtml = `${SVG_IC.advice}<span>${t("nozzleAdvice")}</span>`;
  } else if (bloqueoTraslado) {
    heroAvisoCodigo = bloqueoTraslado.codigo;
    statusCls = heroBadgeCls = "";
    statusIc = SVG_IC.warn;
    statusTxt = t("statusFix");
    const mHolg = String(bloqueoTraslado.titulo || "").match(/(-?[\d.]+)\s*mm/);
    const valHolg = mHolg ? Number(mHolg[1]) : null;
    const esInterf = valHolg !== null && !Number.isNaN(valHolg) && valHolg < 0;
    heroTitle = esInterf
      ? (state.lang === "en" ? "Possible by-object interference" : "Posible interferencia entre objetos")
      : (state.lang === "en" ? "Low by-object clearance" : "Holgura baja entre objetos");
    heroBadge = mHolg
      ? (esInterf
          ? (state.lang === "en" ? `${mHolg[1]} mm interference` : `${mHolg[1]} mm interferencia`)
          : (state.lang === "en" ? `${mHolg[1]} mm clearance` : `${mHolg[1]} mm holgura`))
      : (state.lang === "en" ? "Interference risk" : "Posible interferencia");
    const detTrSinDup = String(bloqueoTraslado.detalle || "").replace(/\s*(?:Recomendación:|Si el trabajo lo permite,).*$/i, "");
    findingHtml = escHtml(traducirTextoDinamico(detTrSinDup));
    const actOrcaTr = bloqueoTraslado.accion_orca || bn.accion_orca || null;
    const advTrTxt = actOrcaTr
      ? (state.lang === "en"
          ? `Switch ${actOrcaTr.ajuste_en || "Print sequence"} to «${actOrcaTr.a_en || "By layer"}» or re-space objects.`
          : `Cambia ${actOrcaTr.ajuste_es || "Secuencia de impresión"} a «${actOrcaTr.a_es || "Por capa"}» o reordena la placa.`)
      : traducirTextoDinamico(bn.accion || "");
    adviceHtml = `${SVG_IC.advice}<span>${escHtml(advTrTxt)}</span>`;
  } else if (tieneVernier) {
    const isErr = bn.severidad === "ROJO";
    statusCls = isErr ? "" : "info";
    statusIc = isErr ? SVG_IC.warn : SVG_IC.info;
    statusTxt = tieneTerm ? t("statusLayer2") : t("statusMaxFlow");
    const limiteTelemetria = bn.tipo === "TERMICO_CALENTADOR" || bn.tipo === "RITMO_EJES";
    const fusion = bn.tipo === "ZONA_FUSION_BOQUILLA" && conTope;
    heroTitle = limiteTelemetria ? traducirTextoDinamico(bn.titulo)
      : (fusion ? (state.lang === "en" ? "Likely melt-zone / extruder limit" : "Posible límite de fusión / extrusor") : "Max Flowrate");
    heroBadge = conTope ? `${t("cleanCeiling")}: ${fmt(m.techo)} mm³/s` : "";
    heroBadgeCls = isErr ? "" : "info";
    if (limiteTelemetria || fusion) {
      findingHtml = escHtml(traducirTextoDinamico(bn.resumen || ""));
    } else {
      findingHtml = t(!conTope && m.falla != null ? "noCleanStep" : "hintVernier");
    }
    const esCustomMargen = state.marginPct !== PORCENTAJE_TOPE[state.goal];
    const etqObjetivo = esCustomMargen ? (state.lang === "en" ? "Custom" : "Ajustado") : objetivo;
    const recomendacion = conTope
      ? `<b>${etqObjetivo} · ${porcentaje} % ${t("goalBase")}</b> · ${fmt(m.active)} mm³/s`
      : (m.falla != null ? t("hintVernier") : t("measureFirst"));
    adviceHtml = `${SVG_IC.advice}<span>${limiteTelemetria ? escHtml(traducirTextoDinamico(bn.accion || "")) : recomendacion}</span>`;
  } else if (bn.tipo === "TERMICO_CALENTADOR" || bn.tipo === "RITMO_EJES") {
    const isErr = bn.severidad === "ROJO";
    statusCls = isErr ? "" : "warn";
    statusIc = SVG_IC.warn;
    statusTxt = t("statusLayer2");
    heroTitle = traducirTextoDinamico(bn.titulo || "—");
    heroBadge = bn.regla || "";
    heroBadgeCls = isErr ? "" : "warn";
    findingHtml = escHtml(traducirTextoDinamico(bn.resumen || ""));
    adviceHtml = `${SVG_IC.advice}<span>${escHtml(traducirTextoDinamico(bn.accion || ""))}</span>`;
  } else if (hallazgosAll.length && hallazgosAll[0].severidad === "ROJO") {
    const p0 = hallazgosAll[0];
    heroAvisoCodigo = p0.codigo;
    statusCls = "";
    statusIc = SVG_IC.warn;
    statusTxt = esSoloPerfil ? t("statusProfileRisk") : t("statusFix");
    heroTitle = traducirTextoDinamico(p0.titulo);
    heroBadge = state.lang === "en" ? "Critical" : "Crítico";
    heroBadgeCls = "";
    findingHtml = escHtml(traducirTextoDinamico(p0.detalle || bn.resumen || ""));
    adviceHtml = `${SVG_IC.advice}<span>${escHtml(traducirTextoDinamico(bn.accion || p0.detalle || ""))}</span>`;
  } else if (flujoExcede || maxExcedeMedidoHero) {
    heroAvisoCodigo = flujoExcede ? "FLUJO_SOBRE_LIMITE_PERFIL" : "FLUJO_MAX_EXCEDE_MEDIDO";
    const slotExc = (flujoExcede && gFlow.flujo_perfil_es_minimo_multislot)
      ? (gFlow.flujo_max_por_slot_observado || [])
          .filter(s => s && s.excede_limite_heuristico && s.limite_perfil_mm3s > 0)
          .sort((a, b) => (Number(b.flujo_max_observado_mm3s || 0) / Number(b.limite_perfil_mm3s)) - (Number(a.flujo_max_observado_mm3s || 0) / Number(a.limite_perfil_mm3s)))[0] || null
      : null;
    const refCap = (maxExcedeMedidoHero && !flujoExcede)
      ? (mg.maxExcedeMedido ? mg.medido : mg.techoOp)
      : (slotExc ? Number(slotExc.limite_perfil_mm3s) : limPref);
    const pkMostrar = (maxExcedeMedidoHero && !flujoExcede)
      ? mg.gcodeMax
      : (slotExc ? Number(slotExc.flujo_max_observado_mm3s) : picoMax);
    const pctOver = (refCap && pkMostrar != null) ? Math.round(((pkMostrar - refCap) / refCap) * 100) : 0;
    statusCls = "warn";
    statusIc = SVG_IC.warn;
    statusTxt = t("statusCheck");
    heroTitle = (maxExcedeMedidoHero && !flujoExcede)
      ? (mg.maxExcedeMedido
          ? (state.lang === "en" ? "Max peak exceeds measured ceiling" : "Pico máximo rebasa tu techo medido")
          : (state.lang === "en" ? "Max peak exceeds target ceiling" : "Pico máximo rebasa tu techo operativo"))
      : t("heroFlowHigh");
    heroBadge = pctOver > 0 ? `+${pctOver} %` : (state.lang === "en" ? "Warning" : "Aviso");
    heroBadgeCls = "warn";
    if (maxExcedeMedidoHero && !flujoExcede) {
      const refKindEn = mg.maxExcedeMedido
        ? `measured ceiling (<strong>${escHtml(fmt(refCap))} mm³/s</strong>)`
        : `target ceiling (<strong>${escHtml(fmt(refCap))} mm³/s</strong>, ${mg.objetivoPct}% of ${escHtml(fmt(mg.medido))} mm³/s measured)`;
      const refKindEs = mg.maxExcedeMedido
        ? `techo medido (<strong>${escHtml(fmt(refCap))} mm³/s</strong>)`
        : `techo operativo (<strong>${escHtml(fmt(refCap))} mm³/s</strong>, ${mg.objetivoPct} % de ${escHtml(fmt(mg.medido))} mm³/s medido)`;
      findingHtml = state.lang === "en"
        ? `Actual max flow of <strong>${escHtml(fmt(mg.gcodeMax))} mm³/s</strong> exceeds your ${refKindEn}${mg.gcodeP98 != null ? ` even though P98 is ${escHtml(fmt(mg.gcodeP98))} mm³/s` : ""}.`
        : `El flujo máximo real de <strong>${escHtml(fmt(mg.gcodeMax))} mm³/s</strong> rebasa tu ${refKindEs}${mg.gcodeP98 != null ? ` aunque el P98 sea ${escHtml(fmt(mg.gcodeP98))} mm³/s` : ""}.`;
      adviceHtml = `${SVG_IC.advice}<span>${state.lang === "en" ? "Review the peak layers or lower volumetric speed before printing." : "Revisa las capas pico o reduce velocidad antes de imprimir."}</span>`;
    } else if (slotExc) {
      const etqSlot = `T${slotExc.slot}${slotExc.material ? ` (${slotExc.material})` : ""}`;
      findingHtml = state.lang === "en"
        ? `Active slot <strong>${escHtml(etqSlot)}</strong> peaks at <strong>${escHtml(fmt(pkMostrar))} mm³/s</strong>, above its declared <strong>${escHtml(fmt(refCap))} mm³/s</strong> cap.`
        : `El slot activo <strong>${escHtml(etqSlot)}</strong> alcanza <strong>${escHtml(fmt(pkMostrar))} mm³/s</strong>, sobre su límite declarado de <strong>${escHtml(fmt(refCap))} mm³/s</strong>.`;
      adviceHtml = `${SVG_IC.advice}<span>${t("adviceFlow")}</span>`;
    } else {
      const cIni = gFlow.capas_exceso_inicio ?? gFlow.capa_pico_max ?? 1;
      const cFin = gFlow.capas_exceso_fin ?? cIni;
      const capasFrag = cFin !== cIni
        ? t("findingLayerRange").replace("{a}", escHtml(cIni)).replace("{b}", escHtml(cFin))
        : t("findingLayerSingle").replace("{a}", escHtml(cIni));
      findingHtml = t("findingFlowOverTpl")
        .replace("{pico}", escHtml(fmt(picoMax)))
        .replace("{capas}", capasFrag)
        .replace("{lim}", escHtml(fmt(limPref)));
      adviceHtml = `${SVG_IC.advice}<span>${t("adviceFlow")}</span>`;
    }
  } else if (hallazgosAll.length) {
    const p0 = hallazgosAll[0];
    heroAvisoCodigo = p0.codigo;
    statusCls = "warn";
    statusIc = SVG_IC.warn;
    statusTxt = esSoloPerfil ? t("statusProfile") : t("statusCheck");
    heroTitle = traducirTextoDinamico(p0.titulo);
    heroBadge = state.lang === "en" ? "Warning" : "Aviso";
    heroBadgeCls = "warn";
    findingHtml = escHtml(traducirTextoDinamico(p0.detalle || ""));
    adviceHtml = `${SVG_IC.advice}<span>${escHtml(traducirTextoDinamico(bn.accion || ""))}</span>`;
  } else {
    const seqNoEval = faltantesAvisos.some(a => a.codigo === "SECUENCIA_NO_DECLARADA");
    const slotsSinLimHero = !esSoloPerfil && ((gFlow.slots_sin_limite_flujo || []).length > 0);
    const revParcial = !esSoloPerfil && (seqNoEval || slotsSinLimHero);
    statusCls = esSoloPerfil ? "info" : (revParcial ? "warn" : "ok");
    statusIc = esSoloPerfil ? SVG_IC.info : (revParcial ? SVG_IC.warn : SVG_IC.ok);
    statusTxt = esSoloPerfil ? t("statusProfile") : (revParcial ? (state.lang === "en" ? "PARTIAL CHECK" : "REVISIÓN PARCIAL") : t("statusOk"));
    heroTitle = esSoloPerfil ? t("heroProfileOk") : (revParcial ? (state.lang === "en" ? "No conflicts found · incomplete data" : "Sin conflictos · revisión parcial") : t("heroOkTitle"));
    heroBadge = revParcial ? (state.lang === "en" ? "Partial" : "Parcial") : "OK";
    heroBadgeCls = revParcial ? "warn" : "ok";
    if (esSoloPerfil) {
      findingHtml = escHtml(traducirTextoDinamico(bn.resumen || ""));
      adviceHtml = `${SVG_IC.advice}<span>${t("adviceProfileOk")}</span>`;
    } else if (revParcial) {
      const motParts = [];
      if (seqNoEval) motParts.push(state.lang === "en" ? "print sequence not declared (travels not evaluable)" : "secuencia de impresión no declarada (traslados no evaluables)");
      if (slotsSinLimHero) motParts.push(state.lang === "en" ? "active filament without volumetric flow cap" : "filamento activo sin límite volumétrico declarado");
      findingHtml = escHtml(
        (state.lang === "en" ? "Could not evaluate completely: " : "No se pudo evaluar por completo: ") + motParts.join(" · ") + "."
      );
      adviceHtml = `${SVG_IC.advice}<span>${escHtml(state.lang === "en" ? "Check the Not set panel and Preview before printing." : "Revisa el panel Sin declarar y Previsualización antes de imprimir.")}</span>`;
    } else if (flujoTopado) {
      const nTop = Number(gFlow.capas_topadas_total || 0);
      findingHtml = t("findingFlowCappedTpl")
        .replace("{pico}", escHtml(fmt(picoMax)))
        .replace("{lim}", escHtml(fmt(limPref)))
        .replace("{n}", escHtml(nTop))
        .replace(/\b1 capas\b/g, "1 capa")
        .replace(/\b1 layers\b/g, "1 layer");
      adviceHtml = `${SVG_IC.advice}<span>${t("adviceFlowCapped")}</span>`;
    } else {
      if (picoMax != null && gFlow.flujo_perfil_es_minimo_multislot) {
        const capaPk = t("findingLayerSingle").replace("{a}", escHtml(gFlow.capa_pico_max || 1));
        findingHtml = state.lang === "en"
          ? `Peak of <strong>${escHtml(fmt(picoMax))} mm³/s</strong> on ${capaPk}, within your active per-slot profile limits.`
          : `Pico de <strong>${escHtml(fmt(picoMax))} mm³/s</strong> en ${capaPk}, dentro de los límites por slot activo.`;
      } else {
        findingHtml = (picoMax != null && limPref)
          ? t("findingFlowTpl").replace("{pico}", escHtml(fmt(picoMax))).replace("{capas}", t("findingLayerSingle").replace("{a}", escHtml(gFlow.capa_pico_max || 1))).replace("{lim}", escHtml(fmt(limPref)))
          : escHtml(t("findingsAllOk"));
      }
      adviceHtml = `${SVG_IC.advice}<span>${t("adviceFlowOk")}</span>`;
    }
  }

  const stEl = document.getElementById("diag-status");
  stEl.className = `flex status${statusCls ? " " + statusCls : ""}`;
  stEl.innerHTML = `${statusIc}<span>${escHtml(statusTxt)}</span>`;
  document.getElementById("hero-h1").innerHTML = `${escHtml(heroTitle)}${heroBadge ? ` <span class="hero-badge${heroBadgeCls ? " " + heroBadgeCls : ""}">${escHtml(heroBadge)}</span>` : ""}`;
  document.getElementById("hero-finding").innerHTML = findingHtml;
  document.getElementById("hero-advice").innerHTML = adviceHtml;

  // Barra discreta de modo demo real del taller
  const demoBar = document.getElementById("demo-bar");
  if (demoBar) {
    demoBar.classList.toggle("hidden", !state.demoId);
    if (state.demoId) {
      document.getElementById("demo-bar-lbl").textContent = t("demoBarLbl") + " ·";
      const d1 = document.getElementById("demo-btn-1");
      const d2 = document.getElementById("demo-btn-2");
      d1.textContent = t("demoCase1");
      d2.textContent = t("demoCase2");
      d1.classList.toggle("active", state.demoId === "by_object_14_4");
      d2.classList.toggle("active", state.demoId === "asa_max_flow_csv");
      const exitBtn = document.getElementById("demo-btn-exit");
      exitBtn.textContent = t("demoExit");
      exitBtn.classList.toggle("hidden", !state.datosUsuario);
    }
  }

  // Selector Calidad / Velocidad + margen editable (SÓLO en Max Flowrate)
  const goalPills = document.getElementById("goal-pills");
  const marginWrap = document.getElementById("margin-wrap");
  const convNote = document.getElementById("margin-conv-note");
  goalPills.classList.toggle("hidden", !conTope);
  if (marginWrap) marginWrap.classList.toggle("hidden", !conTope);
  if (convNote) {
    convNote.classList.toggle("hidden", !conTope);
    convNote.textContent = t("convEditable");
  }
  if (conTope) {
    goalPills.setAttribute("aria-label", t("cleanCeiling"));
    for (const [id, goal] of [["btn-gq", "quality"], ["btn-gs", "speed"]]) {
      const btn = document.getElementById(id);
      const isPreset = state.marginPct === PORCENTAJE_TOPE[goal];
      const base = `${t(goal)} · ${PORCENTAJE_TOPE[goal]} %`;
      btn.textContent = isPreset ? `${base} ${t("goalBase")}` : base;
      btn.setAttribute("aria-label", `${base} ${t("goalBase")}`);
      btn.setAttribute("aria-pressed", String(isPreset));
      btn.classList.toggle("active", isPreset);
    }
    const lblM = document.getElementById("lbl-margin");
    const inM = document.getElementById("pct-margin");
    if (lblM) lblM.textContent = t("marginLbl");
    if (inM && document.activeElement !== inM && Number(inM.value) !== state.marginPct) inM.value = String(state.marginPct);
  }

  // Selector de gráfica (2 pestañas v0.4: Trayectorias | Flujo y tiempo, + sub-toggle de eje único)
  const geomTray = DATOS.geometria_trayectorias || {};
  const tieneGeom = !esSoloPerfil && !!(geomTray.disponible && ((geomTray.objetos && geomTray.objetos.length) || (geomTray.perfil_xz && geomTray.perfil_xz.length)));
  const tieneDt = !esSoloPerfil && (DATOS.capas_inspeccion || []).some(r => r && r.dt != null && Number(r.dt) > 0);
  const tabStage = resolverStageTab();
  const stageBar = document.getElementById("stage-bar");
  const showStageBar = !esSoloPerfil && !tieneVernier && (tieneGeom || tieneFlow || tieneDt);
  if (stageBar) {
    stageBar.classList.toggle("hidden", !showStageBar);
    if (showStageBar) {
      const bTraj = document.getElementById("st-traj");
      const bFlow = document.getElementById("st-flow");
      const dotTraj = bloqueoTraslado ? `<span class="stage-dot"></span>` : "";
      const dotFlow = (!bloqueoTraslado && !hallazgosAll.length) ? `<span class="stage-dot ok"></span>` : "";
      bTraj.innerHTML = `${dotTraj}${escHtml(t("stageTraj"))}`;
      bFlow.innerHTML = `${dotFlow}${escHtml(t("stageFlow"))}`;
      bTraj.classList.toggle("hidden", !tieneGeom);
      bTraj.classList.toggle("active", tabStage === "traj");
      bFlow.classList.toggle("active", tabStage !== "traj");
      bTraj.setAttribute("aria-selected", String(tabStage === "traj"));
      bFlow.setAttribute("aria-selected", String(tabStage !== "traj"));

      const scaleEl = document.getElementById("scale-note");
      if (scaleEl) {
        const showScale = tabStage === "traj" && state.trajProj === "xz";
        scaleEl.classList.toggle("hidden", !showScale);
        scaleEl.textContent = t("scaleMag");
      }
      const subPills = document.getElementById("stage-sub-pills");
      const subA = document.getElementById("sub-a");
      const subB = document.getElementById("sub-b");
      if (subPills && subA && subB) {
        if (tabStage === "traj") {
          subPills.classList.remove("hidden");
          subA.textContent = t("projXZ");
          subB.textContent = t("projXY");
          subA.classList.toggle("active", state.trajProj === "xz");
          subB.classList.toggle("active", state.trajProj === "xy");
        } else if (tieneFlow && tieneDt && state.chartMode !== "thermal") {
          subPills.classList.remove("hidden");
          subA.textContent = t("subFlow");
          subB.textContent = t("subDt");
          subA.classList.toggle("active", state.flowSub !== "dt");
          subB.classList.toggle("active", state.flowSub === "dt");
        } else {
          subPills.classList.add("hidden");
        }
      }
    }
  }

  const canToggleChart = tieneTerm && (tieneFlow || tieneVernier);
  const cmPills = document.getElementById("chart-mode-pills");
  cmPills.classList.toggle("hidden", !canToggleChart);
  let modoGraf = "empty";
  if (tieneTerm && state.chartMode === "thermal") modoGraf = "thermal";
  else if (tieneVernier) modoGraf = "steps";
  else if (showStageBar && tabStage === "traj" && tieneGeom) modoGraf = "traj";
  else if (showStageBar && state.flowSub === "dt" && tieneDt) modoGraf = "dt";
  else if (tieneFlow) modoGraf = "flow";
  else if (tieneGeom) modoGraf = "traj";
  else if (tieneTerm) modoGraf = "thermal";

  if (canToggleChart) {
    document.getElementById("cm-thermal").textContent = t("chartTabThermal");
    document.getElementById("cm-flow").textContent = t("chartTabFlow");
    document.getElementById("cm-thermal").classList.toggle("active", modoGraf === "thermal");
    document.getElementById("cm-flow").classList.toggle("active", modoGraf !== "thermal");
    document.getElementById("cm-thermal").setAttribute("aria-pressed", String(modoGraf === "thermal"));
    document.getElementById("cm-flow").setAttribute("aria-pressed", String(modoGraf !== "thermal"));
  }

  // Render de gráfica SVG o estado vacío honesto
  const figEl = document.getElementById("plot-figure");
  const plotBox = document.getElementById("plot-box");
  figEl.classList.toggle("is-empty", modoGraf === "empty");
  figEl.classList.toggle("is-traj", modoGraf === "traj");
  figEl.classList.toggle("is-staged", showStageBar && modoGraf !== "traj" && modoGraf !== "empty");
  if (modoGraf === "traj") plotBox.innerHTML = renderPlotTrajectories(geomTray, insp);
  else if (modoGraf === "dt") plotBox.innerHTML = renderPlotExtrusionTime(DATOS.capas_inspeccion || [], insp);
  else if (modoGraf === "flow") plotBox.innerHTML = renderPlotFlow(gFlow, insp);
  else if (modoGraf === "thermal") plotBox.innerHTML = renderPlotThermal(gTerm, insp);
  else if (modoGraf === "steps") plotBox.innerHTML = renderPlotSteps(pr, m);
  else plotBox.innerHTML = renderEmptyStage(ctx, m, bloqueo);

  // Tira compacta «Triángulo de margen» (calibración vs pieza normal; separa P98 y Máx real)
  const mtEl = document.getElementById("margin-triangle");
  const mostrarTriangulo = !esSoloPerfil && (mg.declarado != null || mg.gcodeP98 != null || mg.gcodeMax != null || mg.medido != null);
  if (mtEl) {
    mtEl.classList.toggle("hidden", !mostrarTriangulo);
    if (mostrarTriangulo) {
      const focoMed = document.activeElement && document.activeElement.id === "measured-flow-in";
      const prevSel = focoMed ? document.activeElement.selectionStart : null;
      const valDecl = mg.limNoComp
        ? (state.lang === "en" ? "Not comparable" : "No comparable")
        : (mg.declarado != null ? `${fmt(mg.declarado)} mm³/s` : "—");
      const pctTxt = mg.pctCerca != null ? ` · ${mg.pctCerca}${state.lang === "en" ? "%" : " %"} ${t("mtNearCap")}` : "";
      const p98Txt = mg.gcodeP98 != null ? `P98 ${fmt(mg.gcodeP98)}` : "";
      const maxDiff = mg.gcodeMax != null && (mg.gcodeP98 == null || Math.abs(mg.gcodeMax - mg.gcodeP98) >= 0.1);
      const maxTxt = maxDiff ? `${p98Txt ? " · " : ""}${state.lang === "en" ? "Max" : "Máx"} ${fmt(mg.gcodeMax)}` : "";
      const valGc = (p98Txt || maxTxt) ? `${p98Txt}${maxTxt} mm³/s${pctTxt}` : "—";
      const gcCls = (!tieneVernier && (mg.maxExcedeMedido || mg.maxExcedeTechoOp)) ? " is-warn" : "";
      const valMedStr = state.medidoOverride != null ? String(state.medidoOverride) : (m.techo != null ? Number(m.techo).toFixed(1) : "");
      let deltaHtml = "";
      if (tieneVernier) {
        if (m.techo != null) {
          deltaHtml = `<span class="mt-item"><span>${escHtml(t("mtCalibRec"))} @ ${mg.objetivoPct}%:</span><strong class="mt-delta mono">${fmt(m.active)} mm³/s</strong><span class="origin-tag is-derived">${escHtml(t("originDerived"))}</span></span>`;
        }
      } else if (mg.margenPct != null) {
        const dCls = (mg.margenPct < 0 || mg.maxExcedeMedido) ? "is-hot" : ((mg.margenPct < 10 || mg.maxExcedeTechoOp) ? "is-warn" : "");
        const maxWarn = mg.maxExcedeMedido ? (state.lang === "en" ? " · Max > cap" : " · Máx > tope") : "";
        const eqTxt = (mg.medido != null && mg.techoOp != null && mg.gcodePico != null)
          ? `${Number(mg.medido).toFixed(2)} × ${mg.objetivoPct}% = ${Number(mg.techoOp).toFixed(2)} mm³/s → (${Number(mg.techoOp).toFixed(2)} − ${Number(mg.gcodePico).toFixed(2)}) / ${Number(mg.techoOp).toFixed(2)} = ${mg.margenPct > 0 ? "+" : ""}${mg.margenPct.toFixed(1)}%`
          : "";
        const eqHtml = eqTxt ? `<details class="formula-details"><summary>${escHtml(t("formulaBtn"))}</summary><div class="formula-eq mono">${escHtml(eqTxt)}</div></details>` : "";
        deltaHtml = `<span class="mt-item"><span>${escHtml(t("mtMargin"))} @ ${mg.objetivoPct}%:</span><strong class="mt-delta mono ${dCls}">${mg.margenPct > 0 ? "+" : ""}${mg.margenPct.toFixed(1)}${state.lang === "en" ? "%" : " %"}${escHtml(maxWarn)}</strong><span class="origin-tag is-derived">${escHtml(t("originDerived"))}</span><span class="conv-note">${escHtml(t("convEditable"))}</span></span>${eqHtml}`;
      }
      if (!focoMed) {
        mtEl.innerHTML =
          `<span class="mt-item"><span>${escHtml(t("mtProfile"))}:</span><strong class="mono">${escHtml(valDecl)}</strong><span class="origin-tag ${claseOrigen(mg.origenDeclarado)}">${escHtml(etiquetaOrigen(mg.origenDeclarado))}</span></span>` +
          `<span class="mt-item${gcCls}"><span>${escHtml(tieneVernier ? (state.lang === "en" ? "Test peak" : "Pico prueba") : t("mtGcode"))}:</span><strong class="mono">${escHtml(valGc)}</strong><span class="origin-tag">${escHtml(t("originGcode"))}</span></span>` +
          `<label class="mt-item" for="measured-flow-in"><span>${escHtml(t("mtYours"))}:</span><input id="measured-flow-in" class="mt-input mono" type="number" min="0.5" max="120" step="0.1" placeholder="${escHtml(t("mtMeasuredPh"))}" value="${escHtml(valMedStr)}" oninput="onMeasuredFlowInput(this.value)" /><span class="height-unit mono">mm³/s</span>` +
          `<span id="mt-med-orig" class="origin-tag ${claseOrigen(mg.origenMedido)}">${escHtml(etiquetaOrigen(mg.origenMedido))}</span></label>` +
          `<span id="mt-delta-slot" class="mt-item">${deltaHtml}</span>`;
      } else {
        const origM = document.getElementById("mt-med-orig");
        if (origM) {
          origM.className = `origin-tag ${claseOrigen(mg.origenMedido)}`;
          origM.textContent = etiquetaOrigen(mg.origenMedido);
        }
        const slotD = document.getElementById("mt-delta-slot");
        if (slotD) slotD.innerHTML = deltaHtml;
        if (prevSel != null) try { document.activeElement.setSelectionRange(prevSel, prevSel); } catch (e) {}
      }
    }
  }

  // Barra «¿Falló a una altura?» para CUALQUIER G-code + Vernier integrado en Max Flowrate
  const zMaxReal = obtenerZMax();
  const puedeInspeccionarAltura = !esSoloPerfil && (tieneVernier || (DATOS.capas_inspeccion || []).length > 0 || zMaxReal > 0);
  const vStrip = document.getElementById("vernier-strip");
  vStrip.classList.toggle("hidden", !puedeInspeccionarAltura);
  if (puedeInspeccionarAltura) {
    document.getElementById("lbl-vernier").textContent = tieneVernier ? t("vernier") : t("inspectHeightLbl");
    const zMax = zMaxReal > 0 ? zMaxReal : 10;
    const sl = document.getElementById("vernier-sl");
    sl.min = tieneVernier ? "0.5" : "0";
    sl.max = zMax.toFixed(1);
    sl.value = state.alturaMm != null ? String(state.alturaMm) : sl.min;
    sl.setAttribute("aria-valuetext", state.alturaMm != null ? `${state.alturaMm.toFixed(1)} mm` : t("measureFirst"));
    const inH = document.getElementById("height-num");
    if (inH) {
      inH.max = zMax.toFixed(1);
      if (document.activeElement !== inH) inH.value = state.alturaMm != null ? state.alturaMm.toFixed(1) : "";
    }
    const origEl = document.getElementById("height-origin");
    if (origEl) {
      origEl.classList.toggle("hidden", state.alturaMm == null);
      origEl.textContent = tieneVernier ? t("originMeasured") : t("originSelected");
    }
    const clrBtn = document.getElementById("height-clear");
    if (clrBtn) {
      clrBtn.classList.toggle("hidden", state.alturaMm == null);
      clrBtn.setAttribute("aria-label", t("clearHeightAria"));
    }
    document.getElementById("vernier-val").textContent = state.alturaMm != null ? `${state.alturaMm.toFixed(1)} mm` : "—";
    document.getElementById("vernier-caps").textContent = tieneVernier && m.falla != null ? `${t("fail")}: ${fmt(m.falla)} mm³/s` : "";
  }

  // Un único protagonista: sólo ofrecer Copiar límite cuando Max Flowrate calculó un nuevo tope real.
  const nozzleBtn = document.getElementById("btn-nozzle");
  const nozzleTip = document.getElementById("nozzle-tip");
  nozzleBtn.classList.toggle("hidden", !bloqueo);
  nozzleBtn.textContent = t("nozzleHelp");
  nozzleBtn.setAttribute("aria-expanded", String(state.nozzleOpen));
  nozzleTip.classList.toggle("hidden", !bloqueo || !state.nozzleOpen);
  nozzleTip.innerHTML = `${t("nozzleInstall")}<strong>${t("nozzlePath")}</strong>`;
  const copyBtn = document.getElementById("btn-copy");
  const accionFlujo = conTope;
  copyBtn.className = accionFlujo && !bloqueo ? "copy-btn" : "ui-btn";
  copyBtn.classList.toggle("hidden", esSoloPerfil || !conTope || !!bloqueo);
  const valCopy = valorFlujoCopiar(m);
  const copyLbl = document.getElementById("copy-label");
  if (state.copiedMsg) {
    copyLbl.textContent = state.copiedMsg;
  } else if (valCopy != null) {
    const etqCopy = state.marginPct !== PORCENTAJE_TOPE[state.goal] ? `${state.marginPct} %` : objetivo;
    copyLbl.textContent = conTope
      ? `${t("copyCapPre")} ${fmt(valCopy)} mm³/s (${etqCopy})`
      : `${t("copyLimitPre")} ${fmt(valCopy)} ${t("copyUnit")}`;
  } else {
    copyLbl.textContent = t("copyNone");
  }
  const hint = document.getElementById("action-hint");
  hint.classList.toggle("hidden", !!bloqueo || esSoloPerfil || !conTope);
  hint.textContent = t("hintPaste");
  const actRow = document.getElementById("actions-row");
  if (actRow) actRow.classList.toggle("hidden", !bloqueo && !conTope);

  // Columna derecha: Tarjeta prioritaria «Qué revisar en OrcaSlicer» (v0.4)
  const secOrcaAct = document.getElementById("sec-orca-action");
  const hrOrcaAct = document.getElementById("hr-orca-action");
  const avisoHeroObj = hallazgosAll.find(a => a.codigo === heroAvisoCodigo) || hallazgosAll[0] || null;
  const accionOrca = (avisoHeroObj && avisoHeroObj.accion_orca) || bn.accion_orca || null;
  const showOrcaAct = !!(accionOrca && !esSoloPerfil && (bloqueo || bloqueoTraslado || hallazgosAll.length > 0));
  if (secOrcaAct && hrOrcaAct) {
    secOrcaAct.classList.toggle("hidden", !showOrcaAct);
    hrOrcaAct.classList.toggle("hidden", !showOrcaAct);
    if (showOrcaAct) {
      const isEn = state.lang === "en";
      document.getElementById("lbl-orca-action").textContent = t("orcaActionH");
      const origAct = document.getElementById("orig-orca-action");
      if (origAct) origAct.textContent = etiquetaOrigen((avisoHeroObj && avisoHeroObj.origen) || "G-CODE");
      const esWarnAct = !(avisoHeroObj && avisoHeroObj.severidad === "ROJO");
      document.getElementById("box-orca-action").innerHTML = `
        <div class="orca-action-card${esWarnAct ? " is-warn" : ""}">
          <div class="orca-action-lead">${escHtml(isEn ? (accionOrca.lead_en || accionOrca.lead_es) : accionOrca.lead_es)}</div>
          <div class="orca-path-box mono">${escHtml(isEn ? (accionOrca.ruta_en || accionOrca.ruta_es) : accionOrca.ruta_es)}</div>
          <div class="orca-setting-row">
            <span class="orca-setting-name">${escHtml(isEn ? (accionOrca.ajuste_en || accionOrca.ajuste_es) : accionOrca.ajuste_es)}</span>
            <span class="orca-setting-val">
              <span class="orca-val-old">${escHtml(isEn ? (accionOrca.de_en || accionOrca.de_es) : accionOrca.de_es)}</span>
              <span>→</span>
              <span class="orca-val-new">${escHtml(isEn ? (accionOrca.a_en || accionOrca.a_es) : accionOrca.a_es)}</span>
            </span>
          </div>
          <div class="orca-action-note">${escHtml(isEn ? (accionOrca.nota_en || accionOrca.nota_es) : accionOrca.nota_es)}</div>
        </div>`;
    }
  }

  // Columna derecha: Qué cambió cerca de X mm (inspección asimétrica en vivo + selector de objeto)
  const secHr = document.getElementById("sec-height-report");
  const hrRule = document.getElementById("hr-height-report");
  if (secHr && hrRule) {
    const showInsp = !!(insp && insp.disponible);
    secHr.classList.toggle("hidden", !showInsp);
    hrRule.classList.toggle("hidden", !showInsp);
    if (showInsp) {
      document.getElementById("lbl-height-report").textContent = t("hrTitle").replace("{z}", insp.altura_mm.toFixed(1));
      document.getElementById("badge-height-report").textContent = `C${insp.capa_objetivo} · ${t("hrLayers").replace("{a}", insp.ventana.capa_desde).replace("{b}", insp.ventana.capa_hasta)}`;
      const pickerEl = document.getElementById("height-obj-picker");
      if (pickerEl) {
        const coinc = insp.coincidencias_objetos || [];
        pickerEl.classList.toggle("hidden", coinc.length <= 1);
        if (coinc.length > 1) {
          pickerEl.innerHTML = coinc.map(o =>
            `<button type="button" class="demo-pill${Number(o.obj_idx) === Number(insp.obj_idx) ? " active" : ""}" onclick="selectInspectObj(${Number(o.obj_idx)})">${escHtml(t("hrObjLbl"))} ${Number(o.obj_idx)} · C${Number(o.capa)}</button>`
          ).join("");
        }
      }
      document.getElementById("height-report-summary").textContent = insp.resumen;
      const ulH = document.getElementById("list-height-changes");
      if (insp.cambios && insp.cambios.length) {
        ulH.innerHTML = insp.cambios.map(ch =>
          `<li class="${ch.origen === "MEDIDO" ? "is-measured" : ""}">` +
          `<span class="hr-title">${escHtml(ch.titulo)}${ch.capa != null ? ` · C${escHtml(ch.capa)}` : ""}</span>` +
          `<span class="origin-tag ${claseOrigen(ch.origen)}">${escHtml(etiquetaOrigen(ch.origen))}</span>` +
          `<p class="hr-detail">${escHtml(ch.detalle)}</p>` +
          `</li>`
        ).join("");
      } else {
        ulH.innerHTML = "";
      }
    }
  }

  // Columna derecha: Telemetría CSV separada de Otros hallazgos (evita inflar el contador con estados OK)
  const filasTel = [];
  if (DATOS.capa_evaluacion === "CAPA_2_TELEMETRIA") {
    const cal = comps.calentador || {};
    const rit = comps.ritmo || {};
    if (cal.valor && cal.valor !== "—") {
      const clsC = cal.estado === "ERROR" ? "is-hot" : (cal.estado === "OK" ? "is-ok" : "");
      filasTel.push(`<li class="${clsC}">${SVG_IC.thermo}<span class="item-title">${escHtml(t("compHeater"))} · ${escHtml(traducirTextoDinamico(cal.etiqueta || ""))}</span><strong>${escHtml(traducirTextoDinamico(cal.valor))}</strong><p class="detail">${escHtml(traducirTextoDinamico(cal.detalle || ""))}</p></li>`);
    }
    if (rit.valor && rit.valor !== "—") {
      const clsR = rit.estado === "AVISO" ? "" : (rit.estado === "OK" ? "is-ok" : "is-info");
      filasTel.push(`<li class="${clsR}">${SVG_IC.clock}<span class="item-title">${escHtml(t("compRhythm"))} · ${escHtml(traducirTextoDinamico(rit.etiqueta || ""))}</span><strong>${escHtml(traducirTextoDinamico(rit.valor))}</strong><p class="detail">${escHtml(traducirTextoDinamico(rit.detalle || ""))}</p></li>`);
    }
  }
  const secTel = document.getElementById("sec-telemetry");
  const hrTel = document.getElementById("hr-telemetry");
  if (secTel && hrTel) {
    secTel.classList.toggle("hidden", !filasTel.length);
    hrTel.classList.toggle("hidden", !filasTel.length);
    if (filasTel.length) {
      document.getElementById("lbl-telemetry").textContent = t("telemetryH");
      document.getElementById("list-telemetry").innerHTML = filasTel.join("");
    }
  }

  // Columna derecha: Otros hallazgos (M17: contar todos y permitir desplegar extras)
  const otrosHallazgos = hallazgosAll.filter(a => a.codigo !== heroAvisoCodigo);
  const todosAside = [];
  if (bloqueo && ["TERMICO_CALENTADOR", "RITMO_EJES"].includes(bn.tipo)) {
    todosAside.push(formatearFilaHallazgo({ ...bn, detalle: bn.accion }, ctx, aj));
  }
  otrosHallazgos.forEach(a => todosAside.push(formatearFilaHallazgo(a, ctx, aj)));
  const maxVis = state.mostrarTodosHallazgos ? todosAside.length : 4;
  const visiblesAside = todosAside.slice(0, maxVis);
  const extrasCount = Math.max(0, todosAside.length - 4);

  document.getElementById("lbl-findings").textContent = t("findingsH");
  document.getElementById("cnt-findings").textContent = String(todosAside.length);
  document.getElementById("list-findings").innerHTML = visiblesAside.length
    ? visiblesAside.join("")
    : `<li class="is-ok">${SVG_IC.ok}<span class="item-title">${escHtml(t("findingsEmpty"))}</span><strong>OK</strong></li>`;
  const btnMore = document.getElementById("btn-more-findings");
  if (btnMore) {
    btnMore.classList.toggle("hidden", extrasCount <= 0);
    if (extrasCount > 0) {
      btnMore.textContent = state.mostrarTodosHallazgos
        ? t("lessFindings")
        : t("moreFindingsTpl").replace("{n}", String(extrasCount));
    }
  }

  // Columna derecha: Sin declarar (cámara, material boquilla y slots activos sin límite de flujo)
  const filasMissing = [];
  (gFlow.slots_sin_limite_flujo || []).forEach(sl => {
    const obsV = sl.flujo_max_observado_mm3s != null ? `${Number(sl.flujo_max_observado_mm3s).toFixed(1)} mm³/s` : "—";
    const titSl = state.lang === "en"
      ? `${t("slotNoLimTitle")} ${sl.slot} · ${t("slotNoLimSub")}`
      : `${t("slotNoLimTitle")} ${sl.slot} · ${t("slotNoLimSub")}`;
    const detSl = state.lang === "en"
      ? `Observed peak ${obsV} has no declared profile cap to compare against.`
      : `Pico observado ${obsV} sin tope comparable en el perfil.`;
    filasMissing.push(`<li>${SVG_IC.missing}<span class="item-name">${escHtml(titSl)}</span><p class="detail">${escHtml(detSl)}</p></li>`);
  });
  faltantesAvisos.forEach(a => {
    const fam = ctx.familia_material || "ASA";
    const tit = a.codigo === "CAMARA_NO_DEFINIDA"
      ? `${t("missingChamberTitle")} ${fam}`
      : traducirTextoDinamico(a.titulo || "");
    filasMissing.push(`<li>${SVG_IC.missing}<span class="item-name">${escHtml(tit)}</span></li>`);
  });
  if (!boqMatDecl) {
    const det = ctx.abrasivo_detectado ? t("missingNozzleDet") : t("missingNozzleDetGen");
    filasMissing.push(`<li>${SVG_IC.missing}<span class="item-name">${escHtml(t("missingNozzleTitle"))}</span><p class="detail">${escHtml(det)}</p></li>`);
  }
  document.getElementById("lbl-missing").textContent = t("missingH");
  document.getElementById("cnt-missing").textContent = String(filasMissing.length);
  document.getElementById("list-missing").innerHTML = filasMissing.length
    ? filasMissing.join("")
    : `<li class="is-ok">${SVG_IC.ok}<span class="item-name" style="color:var(--muted);">${escHtml(t("missingEmpty"))}</span></li>`;

  // v0.4: colapsar secciones vacías cuando ya hay contenido prioritario en el panel derecho (cero espacio muerto)
  const hayContextoDerecho = showOrcaAct || !!(insp && insp.disponible) || filasTel.length > 0;
  const ocultarFindings = hayContextoDerecho && todosAside.length === 0;
  const ocultarMissing = hayContextoDerecho && filasMissing.length === 0;
  const secF = document.getElementById("sec-findings");
  const hrF = document.getElementById("hr-findings");
  const secM = document.getElementById("sec-missing");
  if (secF) secF.classList.toggle("hidden", ocultarFindings);
  if (secM) secM.classList.toggle("hidden", ocultarMissing);
  if (hrF) hrF.classList.toggle("hidden", ocultarFindings || ocultarMissing);

  // Parámetros físicos al pie de la columna derecha (oculta vacíos para no contradecir "Sin declarar: 0")
  const cods = new Set(avisosAll.map(a => a.codigo));
  const capCls = cods.has("CAPA_EXCEDE_BOQUILLA") ? "is-hot" : (cods.has("CAPA_ALTA_BOQUILLA") ? "is-warn" : "");
  const bedCls = cods.has("CAMA_FRIA_MATERIAL_TECNICO") ? "is-hot" : (cods.has("PLA_CAMA_ALTA_MULTIMATERIAL") ? "is-warn" : "");
  const chipsHtml = [];
  if (ctx.retraccion_mm != null) chipsHtml.push(`<div><dt>${escHtml(t("physRetract"))}</dt><dd>${escHtml(Number(ctx.retraccion_mm).toFixed(1) + " mm")}</dd></div>`);
  if (ctx.altura_capa_mm != null) chipsHtml.push(`<div class="${capCls}"><dt>${escHtml(t("physLayer"))}</dt><dd>${escHtml(Number(ctx.altura_capa_mm).toFixed(2) + " mm")}</dd></div>`);
  if (ctx.cama_temp_c != null) chipsHtml.push(`<div class="${bedCls}"><dt>${escHtml(t("physBed"))}</dt><dd>${escHtml(Math.round(ctx.cama_temp_c) + " °C")}</dd></div>`);
  const chipsEl = document.getElementById("quick-chips");
  const hrChips = document.getElementById("hr-chips");
  if (chipsEl) {
    chipsEl.classList.toggle("hidden", !chipsHtml.length);
    chipsEl.innerHTML = chipsHtml.join("");
  }
  if (hrChips) hrChips.classList.toggle("hidden", !chipsHtml.length);

  // Footer y popover de límites
  const nParams = ctx.total_parametros_gcode ? `${ctx.total_parametros_gcode} ${t("footParams")}` : "";
  const footParts = [t("footReadOnly"), nParams, t("footZeroFake")].filter(Boolean);
  document.getElementById("foot-left").innerHTML = footParts.map(p => escHtml(p)).join('<i class="foot-dot"></i>');
  document.getElementById("foot-loc").textContent = t("footLoc");
  document.getElementById("foot-comm-label").textContent = t("footCommunity");

  document.getElementById("lbl-limits-title").textContent = t("limitsTitle");
  document.getElementById("limits-content").innerHTML =
    (DATOS.limites || []).map(l => `<div>• ${escHtml(traducirTextoDinamico(l))}</div>`).join("") +
    `<div class="mono" style="margin-top:6px;color:var(--muted);">${escHtml(t("rulesLbl"))}: ${escHtml((DATOS.reglas_disparadas || []).join(", "))} · ${escHtml(t("sessionLbl"))}: ${escHtml(ctx.session_id || t("noCsv"))} · SHA-256: ${escHtml(ctx.sha256_16 || "—")}</div>`;

  // Tip pipeline
  const tipEl = document.getElementById("pipe-tip");
  tipEl.classList.toggle("hidden", !state.pipeTipOpen);
  if (state.pipeTipOpen) document.getElementById("pipe-tip-txt").innerHTML = t("pipeTipHtml");

  renderMenus();
  renderGuia();
  renderComunidad();
}

document.addEventListener("click", () => { if (state.optionsOpen || state.limitsOpen) cerrarMenus(); });
document.addEventListener("keydown", e => {
  if (e.key === "Escape") {
    if (state.commOpen) { toggleComm(); return; }
    state.nozzleOpen = false;
    state.optionsOpen = false; state.limitsOpen = false; state.guideOpen = false; state.commOpen = false; state.pipeTipOpen = false;
    render();
  }
});
window.addEventListener("beforeprint", construirHojaPdf);
render();
iniciarPuenteOrca();
</script>
</body>
</html>
"""
