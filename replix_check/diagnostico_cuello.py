"""Motor puro de diagnóstico de pre-vuelo y flujo volumétrico — Replix Check v0.3.0.

Reglas base:
- Módulo 100 % puro (sin base de datos, sin red, sin dependencias externas).
- Cada dato lleva su origen (`G-CODE`, `MEDIDO`, `DECLARADO`, `DERIVADO`, `NO_EVALUABLE`).
- No certifica ni garantiza resistencia mecánica de piezas.
- Puntos de partida editables (`DERIVADO`, convención ajustable 50–95 %):
    * Calidad = 70 % del último escalón sano.
    * Velocidad = 86 % del último escalón sano.
"""

from __future__ import annotations

import math
import re
import unicodedata
from datetime import datetime, timezone
from typing import Any

from replix_check.inspeccion_altura import inspeccionar_altura_falla
from replix_check.laminadores.base import normalizar_material_boquilla
from replix_check.laminadores.orca_pruebas import UNIDAD_POR_TIPO_PRUEBA
from replix_check.telemetria_csv import alinear_telemetria_con_capas

VERSION_MOTOR = "0.3.0"

# Constantes con nombre (alineadas con core/analisis_capas.py y decisiones v0.1)
FACTOR_CALIDAD = 0.70
FACTOR_VELOCIDAD = 0.86
UMBRAL_CAIDA_BOQUILLA_C = 3.0
DURACION_MIN_CAIDA_S = 30.0
MIN_MUESTRAS_R4 = 10
MIN_DURACION_R4_S = 30.0
UMBRAL_RITMO_MIN = 0.95
UMBRAL_CAPA_AMARILLO = 0.75
UMBRAL_CAPA_ROJO = 0.90
TOLERANCIA_HEURISTICA_PERFIL = 1.15

MATERIALES_CAMARA = frozenset({"asa", "abs", "pa", "pc", "ppa"})
CAMARA_REF_MIN_C = {"asa": 45.0, "abs": 45.0, "pa": 45.0, "pc": 55.0, "ppa": 55.0}

_PATRON_FIBRA = re.compile(r"(?:^|[\s\-_])(?:CF|GF)(?:$|[\s\-_])|carbon|fibra", re.IGNORECASE)
_PATRON_GLOW = re.compile(r"(?:^|[\s\-_])(?:glow|fosforescente|luminoso)(?:$|[\s\-_])", re.IGNORECASE)
_RE_HEX_STRICT = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")


def _norm(texto: Any) -> str:
    if not texto:
        return ""
    s = unicodedata.normalize("NFKD", str(texto).strip().lower())
    return "".join(c for c in s if not unicodedata.combining(c))


def _familia_material(texto: Any) -> str:
    n = _norm(texto)
    for fam in ("ppa", "asa", "abs", "petg", "pctg", "pla", "tpu", "pc", "pa"):
        if re.search(rf"(?:^|[\s;,+\-_]){fam}(?:$|[\s;,+\-_0-9])", n):
            return fam
    return ""


def _es_abrasivo(material: Any, perfil: Any = "") -> tuple[bool, str | None]:
    txt = f"{material or ''} {perfil or ''}"
    if _PATRON_FIBRA.search(txt):
        return True, "fibra (CF/GF)"
    if _PATRON_GLOW.search(txt):
        return True, "partículas Glow"
    return False, None


def _separar_filamentos(texto: Any) -> list[str]:
    # Conservar huecos entre slots y el sufijo de nombres como PLA+.
    return [s.strip().strip("\"'") for s in re.split(r"[;,]|\+(?=\s*[\w\"'])", str(texto or ""))]


def _abrasivos_por_slot(material: str, meta: dict[str, Any]) -> dict[int, str]:
    """Usa la numeración visible de Orca (T1 en adelante), incluso tras deduplicar tipos."""
    original = meta.get("materiales_por_slot") if material == meta.get("material_perfil") else None
    tipos = _separar_filamentos(original or material)
    perfiles = _separar_filamentos(meta.get("nombre_perfil_filamento"))
    usados = meta.get("slots_usados") or []
    resultado = {}
    for orden, i in enumerate(usados or range(max(len(tipos), len(perfiles)))):
        pos = orden if usados and not original and len(tipos) == len(usados) else i
        tipo = tipos[pos] if pos < len(tipos) else ""
        perfil = perfiles[i] if i < len(perfiles) else ""
        if _es_abrasivo(tipo)[0]:
            resultado[i + 1] = tipo
        elif _es_abrasivo(perfil)[0]:
            resultado[i + 1] = perfil
    return resultado


def _es_laton(material_boquilla: Any) -> bool:
    return normalizar_material_boquilla(material_boquilla) == "laton"


def _es_acero_endurecido(material_boquilla: Any) -> bool:
    return normalizar_material_boquilla(material_boquilla) == "acero_endurecido"


def _z_hasta_escalon(esc: dict[str, Any]) -> float | None:
    for clave in ("z_hasta", "z_fin", "z_mm", "z_ini"):
        v = esc.get(clave)
        if v is not None:
            return float(v)
    return None


def resolver_flujo_por_altura(escalones: list[dict[str, Any]], altura_mm: float | None) -> dict[str, Any]:
    """Resuelve último escalón sano y escalón de falla desde la altura medida con vernier."""
    if altura_mm is None or altura_mm <= 0 or not escalones:
        return {"ok": False, "motivo": "Sin medida de altura o sin escalones de flujo máximo."}

    z_vals = [z for e in escalones if (z := _z_hasta_escalon(e)) is not None]
    z_max = max(z_vals) if z_vals else None
    if z_max is not None and altura_mm > z_max + 0.5:
        return {"ok": False, "motivo": f"Altura {altura_mm} mm supera la pieza ({z_max:.2f} mm)."}

    falla = None
    sano = None
    idx_falla = None
    for idx, esc in enumerate(escalones, start=1):
        z_h = _z_hasta_escalon(esc)
        if z_h is None:
            continue
        if z_h >= altura_mm:
            falla = esc
            idx_falla = idx
            sano = escalones[idx - 2] if idx > 1 else None
            break

    if falla is None:
        # Salió sana hasta arriba
        ultimo = escalones[-1]
        tope = float(ultimo["valor"]) if ultimo.get("valor") is not None else None
        return {
            "ok": tope is not None,
            "tope_no_encontrado": True,
            "tope_sano_mm3s": round(tope, 2) if tope is not None else None,
            "falla_mm3s": None,
            "escalon_sano": ultimo.get("n") or len(escalones),
            "escalon_falla": None,
            "altura_mm": round(altura_mm, 2),
        }

    if sano is None:
        return {
            "ok": True,
            "fallo_desde_inicio": True,
            "tope_sano_mm3s": None,
            "falla_mm3s": round(float(falla["valor"]), 2) if falla.get("valor") is not None else None,
            "escalon_sano": None,
            "escalon_falla": falla.get("n") or idx_falla,
            "altura_mm": round(altura_mm, 2),
        }

    return {
        "ok": True,
        "tope_no_encontrado": False,
        "fallo_desde_inicio": False,
        "tope_sano_mm3s": round(float(sano["valor"]), 2) if sano.get("valor") is not None else None,
        "falla_mm3s": round(float(falla["valor"]), 2) if falla.get("valor") is not None else None,
        "escalon_sano": sano.get("n") or (idx_falla - 1 if idx_falla else None),
        "escalon_falla": falla.get("n") or idx_falla,
        "altura_mm": round(altura_mm, 2),
    }


def diagnosticar(
    analisis_gcode: dict[str, Any],
    telemetria: dict[str, Any] | None = None,
    hardware: dict[str, Any] | None = None,
    medicion: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Ejecuta las 6 reglas puras (R1–R6) y devuelve el diccionario JSON del reporte."""
    hw = hardware or {}
    med = medicion or {}
    meta = analisis_gcode.get("meta") or {}
    prueba = analisis_gcode.get("prueba_calibracion") or {}
    tiene_tel = bool(telemetria and telemetria.get("disponible"))

    es_prueba_flujo = bool(prueba.get("reconocida") and prueba.get("tipo") == "FLUJO_MAXIMO")
    formato_no_compat = bool(analisis_gcode.get("formato_no_compatible"))
    es_solo_perfil = (not formato_no_compat) and (
        bool(meta.get("solo_perfil")) or (
            not analisis_gcode.get("total_capas_gcode")
            and not meta.get("tamano_bytes")
            and meta.get("sha256_16") == "vivo-orca"
        )
    )
    es_espiral = es_prueba_flujo or str(meta.get("nombre_perfil_proceso", "")).lower().find("spiral") >= 0
    escalones = prueba.get("escalones") or []

    # C02: separar hardware del G-code vs hardware vivo/declarado; nunca ocultar bloqueos del G-code
    impresora = hw.get("impresora") or meta.get("modelo_impresora_gcode") or "No declarada"
    impresora_origen = "DECLARADO" if hw.get("impresora") else ("G-CODE" if meta.get("modelo_impresora_gcode") else "NO_EVALUABLE")

    diam_gcode = meta.get("boquilla_diametro_mm")
    diam_hw = hw.get("boquilla_diametro_mm")
    mat_gcode_raw = meta.get("boquilla_material_gcode")
    mat_gcode_norm = normalizar_material_boquilla(mat_gcode_raw) or (str(mat_gcode_raw).strip() if mat_gcode_raw else None)
    mat_hw_raw = hw.get("boquilla_material")
    mat_hw_norm = normalizar_material_boquilla(mat_hw_raw) or (str(mat_hw_raw).strip() if mat_hw_raw else None)

    if not es_solo_perfil and diam_gcode is not None:
        boquilla_diam = diam_gcode
        boquilla_diam_origen = "G-CODE"
    elif diam_hw is not None:
        boquilla_diam = diam_hw
        boquilla_diam_origen = "DECLARADO"
    else:
        boquilla_diam = diam_gcode
        boquilla_diam_origen = "G-CODE" if diam_gcode is not None else "NO_EVALUABLE"

    if not es_solo_perfil and mat_gcode_norm is not None:
        boquilla_mat = mat_gcode_norm
    elif mat_hw_norm is not None:
        boquilla_mat = mat_hw_norm
    else:
        boquilla_mat = mat_gcode_norm

    discrepancia_diam = bool(
        not es_solo_perfil
        and diam_gcode is not None
        and diam_hw is not None
        and abs(float(diam_gcode) - float(diam_hw)) > 0.01
    )
    discrepancia_mat = bool(
        not es_solo_perfil
        and mat_gcode_norm is not None
        and mat_hw_norm is not None
        and (normalizar_material_boquilla(mat_gcode_norm) or mat_gcode_norm.lower())
        != (normalizar_material_boquilla(mat_hw_norm) or mat_hw_norm.lower())
    )
    discrepancia_hardware = discrepancia_diam or discrepancia_mat

    material_nombre = hw.get("material") or meta.get("material_perfil") or "No declarado"
    familia_mat = _familia_material(material_nombre) or _familia_material(meta.get("nombre_perfil_filamento"))
    familias_activas = {
        _familia_material(m) for m in _separar_filamentos(material_nombre) if _familia_material(m)
    }
    if familia_mat:
        familias_activas.add(familia_mat)

    temp_min_ref = hw.get("temp_min_c")
    temp_max_ref = hw.get("temp_max_c")

    # ------------------------------------------------------------------
    # R1: PRE-VUELO FÍSICO (Sólo G-code, cualquier impresora)
    # ------------------------------------------------------------------
    avisos_r1: list[dict[str, Any]] = []
    peor_r1 = "VERDE"

    def _subir_color(nuevo: str) -> None:
        nonlocal peor_r1
        orden = {"VERDE": 0, "AMARILLO": 1, "ROJO": 2}
        if orden.get(nuevo, 0) > orden.get(peor_r1, 0):
            peor_r1 = nuevo

    # A02: formato G-code sin capas reconocibles bloquea veredicto verde
    if formato_no_compat:
        _subir_color("ROJO")
        avisos_r1.append({
            "codigo": "FORMATO_NO_COMPATIBLE",
            "severidad": "ROJO",
            "titulo": "Formato G-code no compatible (0 capas detectadas)",
            "detalle": "El archivo contiene extrusión pero ningún marcador de capa reconocible (;LAYER_CHANGE / ; CHANGE_LAYER). No se puede emitir un pre-vuelo verde.",
            "origen": "G-CODE",
        })

    # C02: discrepancia explícita entre hardware del G-code y el perfil activo de Orca
    if discrepancia_hardware:
        _subir_color("ROJO")
        partes_disc: list[str] = []
        if discrepancia_diam:
            partes_disc.append(f"diámetro G-code {diam_gcode} mm vs. perfil activo {diam_hw} mm")
        if discrepancia_mat:
            partes_disc.append(f"material G-code {mat_gcode_norm} vs. perfil activo {mat_hw_norm}")
        avisos_r1.append({
            "codigo": "DISCREPANCIA_BOQUILLA_PERFIL",
            "severidad": "ROJO",
            "titulo": "Discrepancia entre boquilla del G-code y perfil activo",
            "detalle": f"Se detectó {', '.join(partes_disc)}. Confirma la boquilla instalada y vuelve a laminar.",
            "origen": "G-CODE+DECLARADO",
        })

    # R1.0 Traslado bajo entre piezas en impresión secuencial («by object», clase Orca #17990)
    traslados_info = analisis_gcode.get("traslados") or {}
    z_hop_adic = traslados_info.get("z_hop_adicional_mm")
    if traslados_info.get("estado") == "RIESGO" and traslados_info.get("traslados_riesgosos"):
        _subir_color("ROJO")
        lista_tr = traslados_info["traslados_riesgosos"]
        peor_h = traslados_info.get("peor_holgura_mm")
        if z_hop_adic is None and peor_h is not None:
            z_hop_adic = round((abs(peor_h) + 1.0) if peor_h < 0.0 else (1.0 - peor_h), 2)
        primero = lista_tr[0]
        tras_cc = " tras cambio de filamento" if primero.get("cambio_color") else ""
        n_tr = len(lista_tr)
        nota_zhop = (
            f" Recomendación: eleva Z-hop adicional al menos +{z_hop_adic:.2f} mm, vuelve a laminar y verifica la trayectoria."
            if z_hop_adic is not None
            else " Recomendación: aumenta Z-hop, vuelve a laminar y verifica la trayectoria."
        )
        if peor_h is not None and peor_h < 0.0:
            pref_tr = (
                f"1 traslado presenta posible interferencia ({peor_h:.2f} mm) contra una pieza terminada{tras_cc} (línea {primero.get('linea')}).{nota_zhop}"
                if n_tr == 1
                else f"{n_tr} traslados presentan posible interferencia (hasta {peor_h:.2f} mm) contra una pieza terminada{tras_cc} (primera en línea {primero.get('linea')}).{nota_zhop}"
            )
            tit_tr = f"Posible interferencia entre objetos ({peor_h:.2f} mm)"
        elif peor_h is not None:
            pref_tr = (
                f"1 traslado pasa a solo {peor_h:.2f} mm sobre una pieza terminada{tras_cc} (línea {primero.get('linea')}).{nota_zhop}"
                if n_tr == 1
                else f"{n_tr} traslados pasan a solo {peor_h:.2f} mm sobre una pieza terminada{tras_cc} (primera en línea {primero.get('linea')}).{nota_zhop}"
            )
            tit_tr = f"Holgura baja entre objetos ({peor_h:.2f} mm)"
        else:
            pref_tr = f"{n_tr} traslado(s) cruzan a < 1.0 mm sobre una pieza terminada{tras_cc} (línea {primero.get('linea')}).{nota_zhop}"
            tit_tr = "Posible interferencia entre objetos"
        avisos_r1.append({
            "codigo": "TRASLADO_BAJO_POR_OBJETO",
            "severidad": "ROJO",
            "titulo": tit_tr,
            "detalle": pref_tr,
            "origen": "G-CODE",
        })

    # R01: si el mapa 2D por objeto alcanzó su tope de segmentos, nunca emitir un pre-vuelo verde ciego
    if traslados_info.get("cobertura_parcial"):
        _subir_color("AMARILLO")
        avisos_r1.append({
            "codigo": "TRASLADOS_COBERTURA_PARCIAL",
            "severidad": "AMARILLO",
            "categoria": "HALLAZGO",
            "titulo": "Cobertura geométrica parcial por objeto (revisión inconclusa)",
            "detalle": (
                "El archivo superó el límite de 250,000 segmentos del mapa 2D por objeto; "
                "los traslados posteriores no quedaron cubiertos. Revisa la vista previa en OrcaSlicer antes de imprimir."
            ),
            "origen": "G-CODE",
        })

    # R1.1 Abrasivo con latón (R05: evalúa tanto el material del G-code como el declarado; CLI nunca oculta abrasivos del G-code)
    por_slot: dict[int, str] = {}
    if not es_solo_perfil and meta.get("material_perfil"):
        por_slot.update(_abrasivos_por_slot(str(meta.get("material_perfil")), meta))
    por_slot_hw = _abrasivos_por_slot(material_nombre, meta)
    for slot_k, mat_v in por_slot_hw.items():
        por_slot.setdefault(slot_k, mat_v)
    materiales_abrasivos = list(dict.fromkeys(por_slot.values()))
    abrasivo, tipo_abr = _es_abrasivo(" ".join(materiales_abrasivos))
    laton_gcode = _es_laton(mat_gcode_norm) if not es_solo_perfil else False
    laton_hw = _es_laton(mat_hw_norm)
    if abrasivo and (laton_gcode or laton_hw):
        _subir_color("ROJO")
        culpables = ", ".join(materiales_abrasivos)
        ubicacion = ", ".join(f"{nombre} (T{slot})" for slot, nombre in por_slot.items())
        fuente_laton = "G-code" if laton_gcode and not laton_hw else ("perfil activo" if laton_hw and not laton_gcode else "G-code y perfil")
        avisos_r1.append({
            "codigo": "BOQUILLA_LATON_ABRASIVO",
            "severidad": "ROJO",
            "titulo": f"Boquilla de latón incompatible con {culpables}",
            "detalle": f"La carga abrasiva de {ubicacion} desgasta el latón ({fuente_laton}). Cambia a acero endurecido antes de imprimir.",
            "origen": "G-CODE" if laton_gcode else "DECLARADO+G-CODE",
        })

    # R1.2 Altura de capa vs diámetro de boquilla (evalúa el peor diámetro si difieren G-code y perfil)
    altura_capa = meta.get("altura_capa_mm")
    diams_eval = [d for d in (diam_gcode if not es_solo_perfil else None, diam_hw) if d and d > 0]
    diam_peor = min(diams_eval) if diams_eval else boquilla_diam
    if altura_capa and diam_peor and diam_peor > 0:
        ratio_capa = altura_capa / diam_peor
        if not es_espiral:
            if ratio_capa > UMBRAL_CAPA_ROJO:
                _subir_color("ROJO")
                avisos_r1.append({
                    "codigo": "CAPA_EXCEDE_BOQUILLA",
                    "severidad": "ROJO",
                    "titulo": f"Capa {altura_capa:.2f} mm ({ratio_capa*100:.0f} % de boquilla)",
                    "detalle": f"Supera el 90 % de la boquilla ({diam_peor} mm): riesgo alto de mala unión.",
                    "origen": "G-CODE",
                })
            elif ratio_capa > UMBRAL_CAPA_AMARILLO:
                _subir_color("AMARILLO")
                avisos_r1.append({
                    "codigo": "CAPA_ALTA_BOQUILLA",
                    "severidad": "AMARILLO",
                    "titulo": f"Capa {altura_capa:.2f} mm ({ratio_capa*100:.0f} % de boquilla)",
                    "detalle": f"Supera el 75 % de la boquilla ({diam_peor} mm); vigila unión entre capas.",
                    "origen": "G-CODE",
                })

    # R1.3 Temperaturas pedidas en G-code vs rango declarado (etiqueta / TDS)
    t_c1 = analisis_gcode.get("boquilla_capa1_gcode_c")
    t_cuerpo = analisis_gcode.get("boquilla_cuerpo_gcode_c")
    if temp_min_ref is not None and temp_max_ref is not None:
        if t_c1 is not None and (t_c1 < temp_min_ref or t_c1 > temp_max_ref):
            _subir_color("AMARILLO")
            if t_c1 > temp_max_ref:
                diff_txt = f"+{t_c1 - temp_max_ref:.0f} °C sobre rango"
            else:
                diff_txt = f"{t_c1 - temp_min_ref:.0f} °C bajo rango"
            avisos_r1.append({
                "codigo": "BOQUILLA_CAPA1_FUERA_RANGO",
                "severidad": "AMARILLO",
                "titulo": f"Capa 1 pide {t_c1:.0f} °C ({diff_txt})",
                "detalle": f"Rango declarado: {temp_min_ref:.0f}–{temp_max_ref:.0f} °C.",
                "origen": "G-CODE+DECLARADO",
            })
        if t_cuerpo is not None and (t_cuerpo < temp_min_ref or t_cuerpo > temp_max_ref):
            _subir_color("AMARILLO")
            avisos_r1.append({
                "codigo": "BOQUILLA_CUERPO_FUERA_RANGO",
                "severidad": "AMARILLO",
                "titulo": f"Cuerpo pide {t_cuerpo:.0f} °C fuera de rango",
                "detalle": f"Rango declarado: {temp_min_ref:.0f}–{temp_max_ref:.0f} °C.",
                "origen": "G-CODE+DECLARADO",
            })

    # R1.4 Cama fría o cámara en materiales propensos a deformación (M12: cámara independiente de CSV)
    cama_c = meta.get("cama_temp_c")
    tiene_camara_tel = bool(tiene_tel and telemetria.get("camara_med_c") is not None)
    if familia_mat in MATERIALES_CAMARA:
        if cama_c is not None and cama_c <= 50:
            _subir_color("ROJO")
            avisos_r1.append({
                "codigo": "CAMA_FRIA_MATERIAL_TECNICO",
                "severidad": "ROJO",
                "titulo": f"Cama a {cama_c:.0f} °C para {familia_mat.upper()}",
                "detalle": "Temperatura muy baja para este polímero: alto riesgo de despegue.",
                "origen": "G-CODE",
            })
        if not tiene_camara_tel and not meta.get("camara_temp_c"):
            _subir_color("AMARILLO")
            avisos_r1.append({
                "codigo": "CAMARA_NO_DEFINIDA",
                "severidad": "AMARILLO",
                "categoria": "FALTANTE",
                "titulo": f"Sin cámara declarada para {familia_mat.upper()}",
                "detalle": "Precalienta cámara cerrada si buscas minimizar warping y delaminación.",
                "origen": "G-CODE",
            })

    # R1.4b Conflicto multi-material: PLA en cama >= 75 °C (condicional en modo sólo perfil)
    if "pla" in familias_activas and cama_c is not None and cama_c >= 75.0:
        _subir_color("AMARILLO")
        if es_solo_perfil and len(familias_activas) > 1:
            otros_m = ", ".join(sorted(f.upper() for f in familias_activas if f != "pla"))
            avisos_r1.append({
                "codigo": "PLA_CAMA_ALTA_MULTIMATERIAL",
                "severidad": "AMARILLO",
                "titulo": "Posible conflicto de materiales",
                "detalle": f"El perfil incluye {otros_m} y PLA con cama a {cama_c:.0f} °C.",
                "origen": "DECLARADO",
            })
        else:
            avisos_r1.append({
                "codigo": "PLA_CAMA_ALTA_MULTIMATERIAL",
                "severidad": "AMARILLO",
                "titulo": f"PLA en cama a {cama_c:.0f} °C",
                "detalle": "Cama ≥ 75 °C ablanda el PLA y eleva el riesgo de atasco o deformación (salvo uso exclusivo como interfaz de soporte).",
                "origen": "G-CODE",
            })

    # R1.5 Salto brusco de temperatura entre Capa 1 y cuerpo (>= 20 °C; +5..15 °C es normal)
    if t_c1 is not None and t_cuerpo is not None and abs(t_c1 - t_cuerpo) >= 20.0:
        _subir_color("AMARILLO")
        avisos_r1.append({
            "codigo": "SALTO_TERMICO_C1_C2",
            "severidad": "AMARILLO",
            "titulo": f"Salto térmico Capa 1 → cuerpo ({t_c1:.0f} → {t_cuerpo:.0f} °C)",
            "detalle": "Diferencia ≥ 20 °C: las primeras capas del cuerpo se imprimen mientras la boquilla sigue ajustando.",
            "origen": "G-CODE",
        })

    # R1.6 Pressure Advance extremo en extrusor directo (se omite si retracción >= 3 mm sugiere Bowden)
    pa_hab_raw = str(meta.get("pa_habilitado") or "").strip().lower()
    pa_activo = pa_hab_raw in ("1", "true", "yes", "on")
    pa_val = meta.get("pa_valor")
    retraccion_val = meta.get("retraccion_mm")
    es_posible_bowden = retraccion_val is not None and retraccion_val >= 3.0
    if pa_activo and pa_val is not None and pa_val > 0.12 and not es_posible_bowden:
        _subir_color("AMARILLO")
        avisos_r1.append({
            "codigo": "PA_ALTO_POSIBLE_BOWDEN",
            "severidad": "AMARILLO",
            "titulo": f"Pressure Advance alto ({pa_val:.3f})",
            "detalle": "Valores > 0.12 en extrusor directo pueden abrir huecos en esquinas; confirma si es extrusor Bowden.",
            "origen": "G-CODE",
        })

    # R1.7 Ventilador constante vs. polímero (usa fan_min_pct para no confundir con ráfagas en puentes/voladizos)
    fan_min = meta.get("fan_min_pct")
    fan_max = meta.get("fan_max_pct")
    if familia_mat in MATERIALES_CAMARA:
        if fan_min is not None and fan_min > 35.0:
            _subir_color("AMARILLO")
            avisos_r1.append({
                "codigo": "VENTILADOR_ALTO_TECNICO",
                "severidad": "AMARILLO",
                "titulo": f"Ventilador constante en {fan_min:.0f} % para {familia_mat.upper()}",
                "detalle": "Enfriamiento constante > 35 % en polímeros técnicos aumenta riesgo de warping y menor unión entre capas.",
                "origen": "G-CODE",
            })
        elif fan_min is None and fan_max is not None and fan_max > 55.0:
            _subir_color("AMARILLO")
            avisos_r1.append({
                "codigo": "VENTILADOR_ALTO_TECNICO",
                "severidad": "AMARILLO",
                "titulo": f"Ventilador hasta {fan_max:.0f} % en {familia_mat.upper()}",
                "detalle": "Verifica que este enfriamiento sólo aplique a puentes/voladizos y no a capas normales.",
                "origen": "G-CODE",
            })
    elif familia_mat == "pla" and fan_max is not None and fan_max <= 0.0:
        _subir_color("AMARILLO")
        avisos_r1.append({
            "codigo": "VENTILADOR_APAGADO_PLA",
            "severidad": "AMARILLO",
            "titulo": "Ventilador de capa en 0 % para PLA",
            "detalle": "Sin enfriamiento en PLA los voladizos y puentes suelen deformarse.",
            "origen": "G-CODE",
        })

    # R1.8 Perfil de flujo del slice: registra capas donde Orca topa velocidad (>= 92 % del límite) sin alarma redundante
    serie_flujo_capas_pre: list[dict[str, Any]] = []
    pico_max_slice = None
    capa_pico_max = None
    for cp in analisis_gcode.get("capas_plan") or []:
        fp = cp.get("flujo_pico_mm3s")
        if fp is not None:
            fv = float(fp)
            c_idx = int(cp["capa"])
            serie_flujo_capas_pre.append({"capa": c_idx, "flujo_mm3s": fv, "z_mm": cp.get("z_mm")})
            if pico_max_slice is None or fv > pico_max_slice:
                pico_max_slice = fv
                capa_pico_max = c_idx

    flujo_lim_meta = hw.get("flujo_perfil_normal_mm3s") or meta.get("flujo_max_perfil_mm3s")
    capas_topadas_lista: list[int] = []
    capas_exceso_lista: list[int] = []
    if flujo_lim_meta and flujo_lim_meta > 0:
        capas_topadas_lista = [
            int(p["capa"]) for p in serie_flujo_capas_pre if float(p["flujo_mm3s"]) >= float(flujo_lim_meta) * 0.92
        ]
        capas_exceso_lista = [
            int(p["capa"]) for p in serie_flujo_capas_pre if float(p["flujo_mm3s"]) > float(flujo_lim_meta) * 1.15
        ]
    capas_exceso_inicio = min(capas_exceso_lista) if capas_exceso_lista else None
    capas_exceso_fin = max(capas_exceso_lista) if capas_exceso_lista else None
    capas_topadas_inicio = min(capas_topadas_lista) if capas_topadas_lista else None
    capas_topadas_fin = max(capas_topadas_lista) if capas_topadas_lista else None
    exceso_pct = (
        round(((pico_max_slice - flujo_lim_meta) / flujo_lim_meta) * 100.0, 1)
        if (pico_max_slice is not None and flujo_lim_meta and flujo_lim_meta > 0 and pico_max_slice > flujo_lim_meta * 1.15)
        else None
    )

    # Sólo alertar si el G-code supera en > 15 % el límite declarado (tolerancia heurística +15 %)
    flujos_slots_obs = analisis_gcode.get("flujo_max_por_slot_observado") or []
    es_min_multislot = bool(meta.get("flujo_perfil_es_minimo_multislot"))
    flujo_exceso_perfil_detectado = False
    if not es_prueba_flujo and es_min_multislot and flujos_slots_obs:
        excesos_slot = [s for s in flujos_slots_obs if s.get("excede_limite_heuristico")]
        if excesos_slot:
            flujo_exceso_perfil_detectado = True
            _subir_color("AMARILLO")
            peor_s = max(excesos_slot, key=lambda s: float(s.get("flujo_max_observado_mm3s") or 0.0))
            det_slots = ", ".join(
                f"T{s['slot']} ({s.get('material') or 'slot'}): {s['flujo_max_observado_mm3s']:.1f} > {s['limite_perfil_mm3s']:.1f} mm³/s"
                for s in excesos_slot
            )
            avisos_r1.append({
                "codigo": "FLUJO_SOBRE_LIMITE_PERFIL",
                "severidad": "AMARILLO",
                "categoria": "HALLAZGO",
                "titulo": f"Flujo en T{peor_s['slot']} ({peor_s['flujo_max_observado_mm3s']:.1f} mm³/s) supera su límite ({peor_s['limite_perfil_mm3s']:.1f})",
                "detalle": f"Exceso detectado por slot activo (tolerancia heurística +15 %): {det_slots}. Revisa el perfil o scripts de posprocesado.",
                "origen": "G-CODE",
            })
    elif not es_prueba_flujo and pico_max_slice is not None and flujo_lim_meta and flujo_lim_meta > 0:
        if pico_max_slice > flujo_lim_meta * TOLERANCIA_HEURISTICA_PERFIL:
            flujo_exceso_perfil_detectado = True
            _subir_color("AMARILLO")
            nota_multi = (
                " Nota: este límite es el mínimo entre los slots activos; valida cada herramienta por separado."
                if es_min_multislot
                else ""
            )
            avisos_r1.append({
                "codigo": "FLUJO_SOBRE_LIMITE_PERFIL",
                "severidad": "AMARILLO",
                "categoria": "HALLAZGO",
                "titulo": f"Flujo en G-code ({pico_max_slice:.1f} mm³/s) supera el límite declarado ({flujo_lim_meta:.1f})",
                "detalle": f"OrcaSlicer normalmente limita el flujo al perfil (tolerancia heurística +15 %); revisa el límite por slot activo o scripts de posprocesado.{nota_multi}",
                "origen": "G-CODE",
            })

    # Asegurar categoría en cada aviso y ordenar: ROJO > HALLAZGO cuantificado > otros HALLAZGO > FALTANTE
    _prio_codigo = {
        "FORMATO_NO_COMPATIBLE": -2,
        "DISCREPANCIA_BOQUILLA_PERFIL": -1,
        "TRASLADO_BAJO_POR_OBJETO": 0,
        "BOQUILLA_LATON_ABRASIVO": 1,
        "CAPA_EXCEDE_BOQUILLA": 2,
        "CAMA_FRIA_MATERIAL_TECNICO": 3,
        "TRASLADOS_COBERTURA_PARCIAL": 3,
        "PLA_CAMA_ALTA_MULTIMATERIAL": 4,
        "FLUJO_MAX_EXCEDE_MEDIDO": 4,
        "FLUJO_SOBRE_LIMITE_PERFIL": 5,
        "BOQUILLA_CAPA1_FUERA_RANGO": 6,
        "BOQUILLA_CUERPO_FUERA_RANGO": 7,
        "SALTO_TERMICO_C1_C2": 8,
        "VENTILADOR_ALTO_TECNICO": 9,
        "VENTILADOR_APAGADO_PLA": 10,
        "PA_ALTO_POSIBLE_BOWDEN": 11,
        "CAPA_ALTA_BOQUILLA": 12,
        "CAMARA_NO_DEFINIDA": 50,
    }
    for av in avisos_r1:
        av.setdefault("categoria", "HALLAZGO")
    avisos_r1.sort(
        key=lambda a: (
            0 if a.get("severidad") == "ROJO" else 1,
            0 if a.get("categoria") != "FALTANTE" else 1,
            _prio_codigo.get(str(a.get("codigo") or ""), 20),
        )
    )

    # Detectar si la impresión en CSV se detuvo antes de completar (respetando estado explícito del CSV)
    tot_capas_gcode = int(analisis_gcode.get("total_capas_gcode") or 0)
    capa_max_csv = telemetria.get("capa_max_vista") if tiene_tel else None
    prog_max_csv = telemetria.get("progreso_max_pct") if tiene_tel else None
    estado_final_csv = telemetria.get("estado_final_csv") if tiene_tel else None
    if not tiene_tel:
        impresion_detenida = False
    elif estado_final_csv == "CANCELADO":
        impresion_detenida = True
    elif estado_final_csv == "COMPLETADO":
        impresion_detenida = False
    else:
        impresion_detenida = bool(
            (capa_max_csv is not None and tot_capas_gcode > 0 and capa_max_csv < tot_capas_gcode * 0.90)
            or (prog_max_csv is not None and prog_max_csv < 92.0)
        )

    # ------------------------------------------------------------------
    # R2: PERFIL VS TOPE DE FLUJO + TECHOS CALIDAD (70%) / VELOCIDAD (86%)
    # ------------------------------------------------------------------
    altura_mm = med.get("altura_mm")
    altura_origen = "DECLARADO" if altura_mm is not None else None
    altura_detenida_mm = None
    if es_prueba_flujo and impresion_detenida and capa_max_csv is not None:
        z_lookup = {int(cp["capa"]): cp.get("z_mm") for cp in (analisis_gcode.get("capas_plan") or []) if cp.get("z_mm")}
        z_stop = z_lookup.get(int(capa_max_csv))
        if z_stop is not None and z_stop > 0:
            # Referencia de última capa vista en CSV: NO inventa falla de flujo sin confirmación con vernier.
            altura_detenida_mm = round(float(z_stop), 2)

    tope_sano = med.get("tope_sano_mm3s")
    falla_flujo = None
    res_altura = None

    if es_prueba_flujo and altura_mm is not None:
        res_altura = resolver_flujo_por_altura(escalones, float(altura_mm))
        if res_altura.get("ok"):
            tope_sano = res_altura.get("tope_sano_mm3s")
            falla_flujo = res_altura.get("falla_mm3s")

    flujo_calidad = round(tope_sano * FACTOR_CALIDAD, 1) if tope_sano is not None else None
    flujo_velocidad = round(tope_sano * FACTOR_VELOCIDAD, 1) if tope_sano is not None else None

    flujo_perfil_ref = hw.get("flujo_perfil_normal_mm3s")
    if flujo_perfil_ref is None:
        # Separar siempre el techo configurado del perfil (`filament_max_volumetric_speed`) del P98 del slice
        flujo_perfil_ref = meta.get("flujo_max_perfil_mm3s")

    estado_perfil_flujo = "NO_EVALUABLE"
    if tope_sano is not None and flujo_perfil_ref is not None and tope_sano > 0:
        if flujo_perfil_ref <= flujo_velocidad:
            estado_perfil_flujo = "SOBRADO"
        elif flujo_perfil_ref <= tope_sano:
            estado_perfil_flujo = "AL_LIMITE"
        else:
            estado_perfil_flujo = "EXCEDIDO"

    # ------------------------------------------------------------------
    # R3, R4, R5, R6: EVALUACIÓN CON TELEMETRÍA REAL (CAPA 2)
    # ------------------------------------------------------------------
    # Nodos de hardware (los 4 bloques visuales)
    nodo_calentador: dict[str, Any] = {
        "estado": "NO_EVALUABLE",
        "etiqueta": "Sin telemetría",
        "valor": "—",
        "detalle": "Conecta un CSV real para medir estabilidad del calentador.",
        "origen": "NO_EVALUABLE",
    }
    nodo_boquilla: dict[str, Any] = {
        "estado": "NO_EVALUABLE",
        "etiqueta": "Sin dato",
        "valor": f"{boquilla_diam:.2g} mm" if boquilla_diam else "—",
        "detalle": "Falta medida física de flujo máximo.",
        "origen": boquilla_diam_origen,
    }
    nodo_ritmo: dict[str, Any] = {
        "estado": "NO_EVALUABLE",
        "etiqueta": "Sin telemetría",
        "valor": "—",
        "detalle": "Sin CSV real para comparar tiempo ejecutado vs. G-code.",
        "origen": "NO_EVALUABLE",
    }
    def _etq_avisos(n: int) -> str:
        if n <= 0:
            return "Correcto"
        return "1 aviso" if n == 1 else f"{n} avisos"

    nodo_entorno: dict[str, Any] = {
        "estado": "OK" if not avisos_r1 else ("ERROR" if peor_r1 == "ROJO" else "AVISO"),
        "etiqueta": _etq_avisos(len(avisos_r1)),
        "valor": f"Base {t_c1:.0f}°" if t_c1 else ("Perfil" if es_solo_perfil else "G-code"),
        "detalle": avisos_r1[0]["titulo"] if avisos_r1 else "Sin alertas de pre-vuelo.",
        "origen": "DECLARADO" if es_solo_perfil else "G-CODE",
    }

    razon_ritmo = None
    reglas_activas: list[str] = ["R1"]
    if estado_perfil_flujo != "NO_EVALUABLE" or tope_sano is not None:
        reglas_activas.append("R2")

    # R5: Ritmo / Ejes (distingue impresión detenida antes vs estimación alta del laminador)
    if tiene_tel:
        dur_real = telemetria.get("duracion_activa_s")
        dur_plan = analisis_gcode.get("duracion_planeada_s")
        if impresion_detenida:
            val_det = (
                f"Capa {capa_max_csv}/{tot_capas_gcode}"
                if (capa_max_csv is not None and tot_capas_gcode > 0)
                else (f"{prog_max_csv:.0f} %" if prog_max_csv is not None else "Incompleta")
            )
            dur_nota = (
                f" ({dur_real:.0f} s reales vs. {dur_plan:.0f} s est.)"
                if (dur_real and dur_plan)
                else ""
            )
            z_nota = (
                f" Última capa en Z ≈ {altura_detenida_mm:.1f} mm; confirma la altura de falla con el vernier."
                if altura_detenida_mm is not None
                else ""
            )
            nodo_ritmo = {
                "estado": "INFO",
                "etiqueta": "Detenida antes",
                "valor": val_det,
                "detalle": f"La sesión terminó antes de la última capa{dur_nota}; el tiempo total no se compara.{z_nota}",
                "origen": "MEDIDO",
            }
        elif dur_real and dur_plan and dur_real > 0 and dur_plan > 0 and not telemetria.get("tuvo_pausa"):
            # razón = plan / real (1.0 = exacto; < 0.95 = real tardó > 5 % más)
            razon_cruda = dur_plan / dur_real
            razon_ritmo = round(razon_cruda, 3)
            pct_real = round(razon_cruda * 100.0, 1)
            pct = round(razon_ritmo * 100.0, 1)
            if razon_ritmo < UMBRAL_RITMO_MIN:
                reglas_activas.append("R5")
                nodo_ritmo = {
                    "estado": "AVISO",
                    "etiqueta": "Lento vs. plan",
                    "valor": f"{pct:.1f} %",
                    "detalle": f"Plan/real = {pct_real:.0f} % ({dur_real:.0f} s reales vs. {dur_plan:.0f} s planeados; revisar aceleración).",
                    "origen": "MEDIDO",
                }
            elif razon_cruda > 1.2:
                capas_pref = (
                    f"Última capa en CSV: {capa_max_csv}/{tot_capas_gcode}. "
                    if (capa_max_csv and tot_capas_gcode)
                    else ""
                )
                nodo_ritmo = {
                    "estado": "INFO",
                    "etiqueta": "Estimación alta",
                    "valor": f"{dur_real:.0f} s vs {dur_plan:.0f} s est.",
                    "detalle": (
                        f"{capas_pref}Tiempo activo {dur_real:.0f} s frente a {dur_plan:.0f} s estimados por el laminador; "
                        "revisa aceleración/jerk declarados en el perfil."
                    ),
                    "origen": "MEDIDO",
                }
            else:
                nodo_ritmo = {
                    "estado": "OK",
                    "etiqueta": "Correcto",
                    "valor": f"{pct:.1f} %",
                    "detalle": f"{dur_real:.0f} s reales contra {dur_plan:.0f} s planeados (plan/real = {pct_real:.0f} %).",
                    "origen": "MEDIDO",
                }
        elif telemetria.get("tuvo_pausa"):
            nodo_ritmo = {
                "estado": "NO_EVALUABLE",
                "etiqueta": "Con pausa",
                "valor": "Pausada",
                "detalle": "Hubo pausa durante la sesión; el ritmo no se evalúa.",
                "origen": "MEDIDO",
            }

        # R3 & R6: Calentador + estabilidad térmica
        caida_sost = bool(telemetria.get("caida_termica_sostenida"))
        peor_delta = float(telemetria.get("caida_peor_delta_c") or 0.0)
        b_min = telemetria.get("boquilla_cuerpo_min_c")
        b_max = telemetria.get("boquilla_cuerpo_max_c")
        desv_real_max = telemetria.get("boquilla_desvio_max_c")
        desv_p95 = telemetria.get("boquilla_desvio_p95_c")
        desv_max = desv_real_max if desv_real_max is not None else desv_p95

        if caida_sost:
            reglas_activas.append("R3")
            capa_c = telemetria.get("caida_detectada_capa")
            flujo_en_caida = None
            if capa_c and es_prueba_flujo:
                z_lookup_r3 = {int(cp["capa"]): cp.get("z_mm") for cp in (analisis_gcode.get("capas_plan") or []) if cp.get("z_mm") is not None}
                z_caida = z_lookup_r3.get(int(capa_c))
                for esc in escalones:
                    if esc.get("capa_desde") and esc.get("capa_hasta") and esc["capa_desde"] <= capa_c <= esc["capa_hasta"]:
                        flujo_en_caida = esc.get("valor")
                        break
                    if z_caida is not None and esc.get("z_ini") is not None and esc.get("z_fin") is not None:
                        if float(esc["z_ini"]) - 0.01 <= float(z_caida) <= float(esc["z_fin"]) + 0.01:
                            flujo_en_caida = esc.get("valor")
                            break
            txt_desde = f" desde ~{flujo_en_caida} mm³/s" if flujo_en_caida else (f" desde capa {capa_c}" if capa_c else "")
            nota_acero = " (el acero endurecido transfiere menos calor que latón/alto flujo)" if _es_acero_endurecido(boquilla_mat) else ""
            nodo_calentador = {
                "estado": "ERROR",
                "etiqueta": f"{peor_delta:.1f} °C",
                "valor": f"{b_min:.1f} °C mín",
                "detalle": f"Caída térmica sostenida ≥ 30 s{txt_desde}{nota_acero}.",
                "origen": "MEDIDO",
                "flujo_inicio_caida_mm3s": flujo_en_caida,
            }
        elif desv_max is not None and desv_max >= UMBRAL_CAIDA_BOQUILLA_C:
            reglas_activas.append("R6")
            nodo_calentador = {
                "estado": "AVISO",
                "etiqueta": f"±{desv_max:.1f} °C",
                "valor": f"{b_min:.0f}–{b_max:.0f} °C" if (b_min and b_max) else "Oscila",
                "detalle": "Oscilación térmica ≥ 3 °C fuera de rampa; revisar PID o corrientes de aire.",
                "origen": "MEDIDO",
            }
        elif b_min is not None and b_max is not None and desv_max is not None:
            nodo_calentador = {
                "estado": "OK",
                "etiqueta": "Firme",
                "valor": f"{b_min:.0f}–{b_max:.0f} °C",
                "detalle": f"Desvío máximo {desv_max:.1f} °C contra objetivo.",
                "origen": "MEDIDO",
            }
        elif b_min is not None and b_max is not None:
            nodo_calentador = {
                "estado": "NO_EVALUABLE",
                "etiqueta": "En transición",
                "valor": f"{b_min:.0f}–{b_max:.0f} °C",
                "detalle": "Todas las muestras ocurrieron durante un cambio de temperatura objetivo; faltan lecturas estables.",
                "origen": "MEDIDO",
            }

        # R6: Cámara medida en materiales técnicos
        cam_med = telemetria.get("camara_med_c")
        cam_ref = CAMARA_REF_MIN_C.get(familia_mat)
        if cam_med is not None and cam_ref is not None and cam_med < cam_ref:
            reglas_activas.append("R6")
            avisos_r1.append({
                "codigo": "CAMARA_BAJA_MEDIDA",
                "severidad": "AMARILLO",
                "categoria": "HALLAZGO",
                "titulo": f"Cámara medida {cam_med:.0f} °C (ref. {familia_mat.upper()} ≥ {cam_ref:.0f} °C)",
                "detalle": "Cámara bajo referencia: la adhesión entre capas puede quedar por debajo de la hoja técnica.",
                "origen": "MEDIDO",
            })
            if peor_r1 == "VERDE":
                peor_r1 = "AMARILLO"

        nodo_entorno = {
            "estado": "OK" if not avisos_r1 else ("ERROR" if peor_r1 == "ROJO" else "AVISO"),
            "etiqueta": _etq_avisos(len(avisos_r1)),
            "valor": f"Cám {cam_med:.0f}°" if cam_med is not None else (f"Base {t_c1:.0f}°" if t_c1 else "G-code"),
            "detalle": avisos_r1[0]["titulo"] if avisos_r1 else "Perfil y entorno dentro de rango.",
            "origen": "MEDIDO+G-CODE" if cam_med is not None else "G-CODE",
        }

    # R4 & diagnóstico principal de cuello de botella (A08: cobertura mínima real para R4)
    muestras_r4 = 0
    if tiene_tel:
        if "muestras_validas_boquilla" in telemetria and telemetria.get("muestras_validas_boquilla") is not None:
            muestras_r4 = int(telemetria.get("muestras_validas_boquilla") or 0)
        elif telemetria.get("muestras"):
            muestras_r4 = sum(
                1 for m in telemetria["muestras"]
                if m.get("boq_real") is not None and m.get("boq_obj") is not None and float(m["boq_obj"]) > 0
            )
    dur_activa_r4 = (
        telemetria.get("duracion_termica_valida_s")
        if (tiene_tel and "duracion_termica_valida_s" in telemetria and telemetria.get("duracion_termica_valida_s") is not None)
        else (telemetria.get("duracion_activa_s") if tiene_tel else None)
    )
    cobertura_r4_ok = bool(
        tiene_tel
        and muestras_r4 >= MIN_MUESTRAS_R4
        and dur_activa_r4 is not None
        and float(dur_activa_r4) >= MIN_DURACION_R4_S
    )
    hay_falla_fisica_r4 = bool(
        falla_flujo is not None
        or (tope_sano is not None and not (res_altura and res_altura.get("tope_no_encontrado")))
    )

    cuello: dict[str, Any]
    if formato_no_compat:
        cuello = {
            "tipo": "FORMATO_NO_COMPATIBLE",
            "regla": "R1",
            "severidad": "ROJO",
            "titulo": "Formato G-code no compatible (0 capas detectadas)",
            "resumen": "Se encontraron movimientos de extrusión pero ningún marcador de capa reconocible (;LAYER_CHANGE / ; CHANGE_LAYER).",
            "accion": "Verifica que el G-code provenga de OrcaSlicer, Bambu Studio o PrusaSlicer con comentarios de capa habilitados.",
        }
    elif tiene_tel and nodo_calentador["estado"] == "ERROR":
        cuello = {
            "tipo": "TERMICO_CALENTADOR",
            "regla": "R3",
            "severidad": "ROJO",
            "titulo": f"Cuello de botella térmico ({nodo_calentador['etiqueta']})",
            "resumen": nodo_calentador["detalle"],
            "accion": "Baja el flujo máximo debajo del punto de caída, revisa PID/calcetín o cambia a boquilla de alto flujo.",
        }
        nodo_boquilla = {
            "estado": "ERROR",
            "etiqueta": "Transferencia",
            "valor": f"{tope_sano:.1f} máx" if tope_sano else (f"{boquilla_diam:.2g} mm" if boquilla_diam else "—"),
            "detalle": "La transferencia térmica de la boquilla/hotend limita el flujo.",
            "origen": "MEDIDO+DECLARADO",
        }
    elif (
        tope_sano is not None
        and tiene_tel
        and cobertura_r4_ok
        and hay_falla_fisica_r4
        and nodo_calentador["estado"] == "OK"
        and (razon_ritmo is None or razon_ritmo >= UMBRAL_RITMO_MIN)
    ):
        reglas_activas.append("R4")
        etq_mat = "acero endurecido" if _es_acero_endurecido(boquilla_mat) else (boquilla_mat or "boquilla actual")
        evidencia = f"La falla en {falla_flujo:.1f} mm³/s" if falla_flujo is not None else "El tope medido"
        cuello = {
            "tipo": "ZONA_FUSION_BOQUILLA",
            "regla": "R4",
            "severidad": "AMARILLO",
            "titulo": f"Posible límite de fusión / extrusor ({tope_sano:.1f} mm³/s)",
            "resumen": (
                f"No se observó caída térmica sostenida en las muestras disponibles ({nodo_calentador['valor']}, {muestras_r4} muestras en {dur_activa_r4:.0f} s); "
                f"revisa capacidad de fusión o arrastre/patinamiento de extrusor ({evidencia}, {etq_mat})."
            ),
            "accion": f"Punto de partida sugerido: {flujo_calidad:.1f} mm³/s (70 %) o {flujo_velocidad:.1f} mm³/s (86 %) en OrcaSlicer (objetivo ajustable).",
        }
        nodo_boquilla = {
            "estado": "AVISO",
            "etiqueta": "Tope físico",
            "valor": f"{tope_sano:.1f} mm³/s",
            "detalle": f"Último escalón sano en {etq_mat}.",
            "origen": "MEDIDO+DECLARADO",
        }
    elif tiene_tel and nodo_ritmo["estado"] == "AVISO":
        cuello = {
            "tipo": "RITMO_EJES",
            "regla": "R5",
            "severidad": "AMARILLO",
            "titulo": f"Límite de ritmo/aceleración ({nodo_ritmo['valor']})",
            "resumen": nodo_ritmo["detalle"],
            "accion": "Subir el flujo máximo en Orca no acelerará esta pieza; revisa aceleración/límites del firmware.",
        }
        if tope_sano is not None:
            nodo_boquilla = {
                "estado": "OK",
                "etiqueta": f"{tope_sano:.1f} máx",
                "valor": f"{tope_sano:.1f} mm³/s",
                "detalle": "Tope medido con vernier.",
                "origen": "DECLARADO",
            }
    elif tope_sano is not None:
        sin_cob_txt = (
            f"Cobertura insuficiente en CSV ({muestras_r4} muestras / {dur_activa_r4 or 0:.0f} s; mínimo {MIN_MUESTRAS_R4} y {MIN_DURACION_R4_S:.0f} s) para descartar caída térmica."
            if tiene_tel
            else "Evaluado sólo con G-code y medida física; conecta CSV para revisar estabilidad térmica."
        )
        cuello = {
            "tipo": "TOPE_VERNIER_SIN_TELEMETRIA",
            "regla": "R2",
            "severidad": "INFO",
            "titulo": f"Tope medido por vernier: {tope_sano:.1f} mm³/s" + (" (cobertura CSV insuficiente)" if tiene_tel else " (sin telemetría)"),
            "resumen": sin_cob_txt,
            "accion": f"Usa {flujo_calidad:.1f} mm³/s para Calidad o {flujo_velocidad:.1f} mm³/s para Velocidad en OrcaSlicer.",
        }
        nodo_boquilla = {
            "estado": "AVISO",
            "etiqueta": f"{tope_sano:.1f} máx",
            "valor": f"{tope_sano:.1f} mm³/s",
            "detalle": "Tope por vernier (sin cobertura térmica suficiente).",
            "origen": "DECLARADO",
        }
    else:
        accion_zhop = (
            f"Eleva Z-hop adicional al menos +{z_hop_adic:.2f} mm, vuelve a laminar y verifica la trayectoria."
            if z_hop_adic is not None
            else "Aumenta Z-hop, vuelve a laminar y verifica el orden de impresión por objeto."
        )
        _acciones_r1 = {
            "FORMATO_NO_COMPATIBLE": "Verifica que el G-code incluya marcadores de capa (;LAYER_CHANGE / ; CHANGE_LAYER).",
            "DISCREPANCIA_BOQUILLA_PERFIL": "Confirma la boquilla instalada físicamente en la impresora y vuelve a laminar con el perfil correcto.",
            "TRASLADO_BAJO_POR_OBJETO": accion_zhop,
            "TRASLADOS_COBERTURA_PARCIAL": "Revisa manualmente los traslados entre objetos en la vista previa de OrcaSlicer antes de imprimir.",
            "BOQUILLA_LATON_ABRASIVO": "Cambia a boquilla de acero endurecido en tu impresora y perfil antes de imprimir.",
            "CAPA_EXCEDE_BOQUILLA": "Baja la altura de capa a ≤ 75 % del diámetro de la boquilla.",
            "CAMA_FRIA_MATERIAL_TECNICO": "Sube la temperatura de cama según la hoja técnica del polímero.",
            "PLA_CAMA_ALTA_MULTIMATERIAL": "Confirma qué material imprime la primera capa y si el PLA sólo se usa como interfaz de soporte.",
            "FLUJO_SOBRE_LIMITE_PERFIL": "Revisa el límite volumétrico de cada slot activo o scripts de posprocesado.",
            "FLUJO_MAX_EXCEDE_MEDIDO": "El pico máximo supera tu techo operativo; baja velocidad o revisa las capas pico.",
            "SALTO_TERMICO_C1_C2": "Acerca la temperatura de capa 1 a la del cuerpo (diferencia < 20 °C).",
            "VENTILADOR_ALTO_TECNICO": "Baja el ventilador constante de capa a ≤ 35 % para reducir warping y mejorar unión.",
            "VENTILADOR_APAGADO_PLA": "Activa el ventilador de capa en PLA para evitar voladizos deformados.",
            "PA_ALTO_POSIBLE_BOWDEN": "Confirma si usas extrusor directo; en directo el PA suele estar entre 0.02 y 0.08.",
            "CAMARA_NO_DEFINIDA": "Declara temperatura de cámara o precalienta el recinto para minimizar warping.",
        }
        accion_principal = (
            _acciones_r1.get(str(avisos_r1[0].get("codigo") or ""), avisos_r1[0].get("detalle") or "")
            if avisos_r1
            else "Lamina una prueba Max Flowrate si quieres medir tu tope físico real."
        )
        if es_solo_perfil:
            titulo_pv = "Perfil activo revisado" if not avisos_r1 else f"Perfil activo: {avisos_r1[0]['titulo']}"
            resumen_pv = "Perfil activo de OrcaSlicer (aún sin G-code); lamina una pieza o abre un .gcode para analizar el flujo por capa."
        else:
            titulo_pv = "Pre-vuelo G-code completado" if not avisos_r1 else f"Pre-vuelo: {avisos_r1[0]['titulo']}"
            resumen_pv = "Impresión normal sin prueba de flujo asociada; se evaluó el G-code" + (" y la telemetría real." if tiene_tel else " sin telemetría en vivo.")
        cuello = {
            "tipo": "SOLO_PREVUELO",
            "regla": "R1",
            "severidad": "ROJO" if peor_r1 == "ROJO" else ("AMARILLO" if peor_r1 == "AMARILLO" else "OK"),
            "titulo": titulo_pv,
            "resumen": resumen_pv,
            "accion": accion_principal,
        }
        if boquilla_diam:
            nodo_boquilla = {
                "estado": "ERROR" if any(a["codigo"] == "BOQUILLA_LATON_ABRASIVO" for a in avisos_r1) else ("OK" if boquilla_mat else "NO_EVALUABLE"),
                "etiqueta": boquilla_mat or "Sin material",
                "valor": f"{boquilla_diam:.2g} mm",
                "detalle": "Sin prueba de flujo máximo en esta sesión." if boquilla_mat else "Declara el material de boquilla en OrcaSlicer.",
                "origen": boquilla_diam_origen,
            }

    # Serie para gráfica térmica (alineada por File_Position si está disponible, o por Current_Layer)
    capas_plan_lista = analisis_gcode.get("capas_plan") or []
    alineacion_metodo: str | None = None
    tel_por_capa: dict[int, dict[str, Any]] = {}
    serie_tel_alineada: list[dict[str, Any]] = []
    if tiene_tel:
        alin = alinear_telemetria_con_capas(telemetria, capas_plan_lista)
        alineacion_metodo = alin["metodo"]
        tel_por_capa = alin["por_capa"]
        serie_tel_alineada = alin["serie_capas"]

    flujo_por_capa: dict[int, float] = {}
    if es_prueba_flujo:
        for esc in escalones:
            c1, c2, val = esc.get("capa_desde"), esc.get("capa_hasta"), esc.get("valor")
            if c1 and c2 and val is not None:
                for c in range(int(c1), int(c2) + 1):
                    flujo_por_capa[c] = float(val)
    else:
        for cp in capas_plan_lista:
            if cp.get("flujo_pico_mm3s") is not None:
                flujo_por_capa[int(cp["capa"])] = float(cp["flujo_pico_mm3s"])

    serie_grafica: list[dict[str, Any]] = []
    if tiene_tel:
        for pto in serie_tel_alineada:
            c = int(pto["capa"])
            if c < 2:
                continue
            serie_grafica.append({
                "capa": c,
                "flujo_mm3s": flujo_por_capa.get(c),
                "boq_real_c": pto["boq_real_med_c"],
                "boq_obj_c": pto["boq_obj_c"],
            })

    # Triángulo de margen operativo (Perfil DECLARADO vs G-code vs Prueba MEDIDO)
    def _num_valido(val: Any) -> float | None:
        if val is None or isinstance(val, bool):
            return None
        try:
            n = float(val)
        except (TypeError, ValueError):
            return None
        return n if math.isfinite(n) else None

    medido_override = _num_valido(med.get("techo_medido_mm3s"))
    medido_mm3s: float | None = None
    if medido_override is not None and medido_override > 0:
        medido_mm3s = round(medido_override, 2)
    elif tope_sano is not None and _num_valido(tope_sano) is not None and float(tope_sano) > 0:
        medido_mm3s = round(float(tope_sano), 2)

    obj_pct_raw = _num_valido(med.get("objetivo_pct"))
    objetivo_pct = int(round(max(50.0, min(95.0, obj_pct_raw)))) if obj_pct_raw is not None else int(round(FACTOR_VELOCIDAD * 100))

    declarado_mm3s = round(float(flujo_perfil_ref), 2) if (flujo_perfil_ref is not None and _num_valido(flujo_perfil_ref) is not None) else None
    origen_declarado = (
        "DECLARADO" if hw.get("flujo_perfil_normal_mm3s") is not None
        else ("G-CODE" if meta.get("flujo_max_perfil_mm3s") is not None else "NO_EVALUABLE")
    )

    p98_val = _num_valido(analisis_gcode.get("flujo_pico_p98_mm3s"))
    max_raw = _num_valido(analisis_gcode.get("flujo_pico_max_mm3s"))
    gcode_p98_mm3s = round(p98_val, 2) if p98_val is not None else None
    gcode_max_mm3s = (
        round(max_raw, 2) if max_raw is not None
        else (round(float(pico_max_slice), 2) if pico_max_slice is not None else gcode_p98_mm3s)
    )
    gcode_pico_mm3s = gcode_p98_mm3s if gcode_p98_mm3s is not None else gcode_max_mm3s

    hist_flujo = analisis_gcode.get("flujo_histograma_s") or []
    tiempo_extr_total = _num_valido(analisis_gcode.get("tiempo_extrusion_total_s"))
    if tiempo_extr_total is None or tiempo_extr_total <= 0:
        suma_dt = sum(
            dt for cp in capas_plan_lista
            if (dt := _num_valido(cp.get("tiempo_extrusion_s"))) is not None and dt > 0
        )
        tiempo_extr_total = suma_dt if suma_dt > 0 else None

    ref_flujo_pct = declarado_mm3s if (declarado_mm3s and declarado_mm3s > 0) else medido_mm3s
    gcode_pct_cerca_techo: float | None = None
    origen_pct_cerca = "NO_EVALUABLE"
    if ref_flujo_pct and ref_flujo_pct > 0:
        umbral_85 = 0.85 * ref_flujo_pct
        if hist_flujo:
            dt_tot_h = 0.0
            dt_high_h = 0.0
            for par in hist_flujo:
                if not isinstance(par, (list, tuple)) or len(par) < 2:
                    continue
                b_val = _num_valido(par[0])
                b_dt = _num_valido(par[1])
                if b_val is not None and b_dt is not None and b_dt > 0:
                    dt_tot_h += b_dt
                    if b_val >= umbral_85:
                        dt_high_h += b_dt
            if dt_tot_h > 0:
                pct_raw = min(100.0, (dt_high_h / dt_tot_h) * 100.0)
                gcode_pct_cerca_techo = round(pct_raw, 2) if (0.0 < pct_raw < 1.0) else round(pct_raw, 1)
                origen_pct_cerca = "SEGMENTOS_HISTOGRAMA"
        elif tiempo_extr_total and tiempo_extr_total > 0:
            tiempo_cerca = 0.0
            tiene_al_menos_un_dt = False
            for cp in capas_plan_lista:
                dt = _num_valido(cp.get("tiempo_extrusion_s"))
                fp = _num_valido(cp.get("flujo_pico_mm3s"))
                if dt is not None and dt > 0:
                    tiene_al_menos_un_dt = True
                    if fp is not None and fp >= umbral_85:
                        tiempo_cerca += dt
            if tiene_al_menos_un_dt:
                gcode_pct_cerca_techo = round(min(100.0, (tiempo_cerca / tiempo_extr_total) * 100.0), 1)
                origen_pct_cerca = "APROXIMACION_CAPA"

    techo_operativo_mm3s = round(medido_mm3s * objetivo_pct / 100.0, 2) if medido_mm3s is not None else None
    margen_pct = (
        round(((techo_operativo_mm3s - gcode_pico_mm3s) / techo_operativo_mm3s) * 100.0, 1)
        if (techo_operativo_mm3s is not None and techo_operativo_mm3s > 0 and gcode_pico_mm3s is not None)
        else None
    )
    max_excede_techo_op = bool(
        techo_operativo_mm3s is not None and techo_operativo_mm3s > 0
        and gcode_max_mm3s is not None and gcode_max_mm3s > techo_operativo_mm3s
    )
    max_excede_medido = bool(
        medido_mm3s is not None and medido_mm3s > 0
        and gcode_max_mm3s is not None and gcode_max_mm3s > medido_mm3s
    )
    # A04: si el máximo real rebasa el techo medido/operativo en una pieza normal, no emitir verde ciego
    if not es_prueba_flujo and (max_excede_medido or max_excede_techo_op):
        _subir_color("AMARILLO")
        ref_txt = f"tu techo medido ({medido_mm3s:.1f} mm³/s)" if max_excede_medido else f"tu techo operativo ({techo_operativo_mm3s:.1f} mm³/s)"
        avisos_r1.append({
            "codigo": "FLUJO_MAX_EXCEDE_MEDIDO",
            "severidad": "AMARILLO",
            "categoria": "HALLAZGO",
            "titulo": f"Pico máximo ({gcode_max_mm3s:.1f} mm³/s) rebasa {ref_txt}",
            "detalle": (
                f"Aunque el percentil P98 sea {gcode_p98_mm3s:.1f} mm³/s" if gcode_p98_mm3s is not None else "Hay tramos por encima del límite"
            ) + ", el máximo real de extrusión excede tu referencia medida.",
            "origen": "DERIVADO",
        })
        avisos_r1.sort(
            key=lambda a: (
                0 if a.get("severidad") == "ROJO" else 1,
                0 if a.get("categoria") != "FALTANTE" else 1,
                _prio_codigo.get(str(a.get("codigo") or ""), 20),
            )
        )
        if cuello.get("tipo") == "SOLO_PREVUELO" and cuello.get("severidad") == "OK":
            cuello["severidad"] = "AMARILLO"
            cuello["titulo"] = f"Pre-vuelo: {avisos_r1[0]['titulo']}"
        nodo_entorno["estado"] = "ERROR" if peor_r1 == "ROJO" else "AVISO"
        nodo_entorno["etiqueta"] = _etq_avisos(len(avisos_r1))
        nodo_entorno["detalle"] = avisos_r1[0]["titulo"]

    margen_operativo = {
        "declarado_mm3s": declarado_mm3s,
        "origen_declarado": origen_declarado,
        "gcode_pico_mm3s": gcode_pico_mm3s,
        "gcode_p98_mm3s": gcode_p98_mm3s,
        "gcode_max_mm3s": gcode_max_mm3s,
        "gcode_pct_tiempo_cerca_techo": gcode_pct_cerca_techo,
        "origen_pct_cerca_techo": origen_pct_cerca,
        "flujo_histograma_s": hist_flujo,
        "ref_flujo_cerca_techo_mm3s": round(ref_flujo_pct, 2) if ref_flujo_pct else None,
        "medido_mm3s": medido_mm3s,
        "origen_medido": "MEDIDO" if medido_mm3s is not None else "NO_EVALUABLE",
        "objetivo_pct": objetivo_pct,
        "convencion_editable": True,
        "tolerancia_heuristica_perfil_pct": 15,
        "techo_operativo_mm3s": techo_operativo_mm3s,
        "margen_pct": margen_pct,
        "max_excede_techo_operativo": max_excede_techo_op,
        "max_excede_medido": max_excede_medido,
        "origen_margen": "DERIVADO" if medido_mm3s is not None else "NO_EVALUABLE",
    }

    # Inspección asimétrica por altura Z mm (para cualquier G-code si el operador marcó altura_mm)
    obj_idx_med = int(med["obj_idx"]) if med.get("obj_idx") is not None else None
    inspeccion_altura = inspeccionar_altura_falla(
        capas_plan_lista,
        altura_mm,
        telemetria=telemetria if tiene_tel else None,
        traslados=traslados_info,
        limite_perfil_mm3s=declarado_mm3s,
        techo_medido_mm3s=medido_mm3s,
        obj_idx=obj_idx_med,
    )

    # Lista compacta de capas para inspección en vivo en el navegador (sin depender de Python)
    tr_peor_por_capa: dict[int, float] = {}
    for tr_item in traslados_info.get("traslados_riesgosos") or []:
        c_tr = tr_item.get("capa")
        h_tr = _num_valido(tr_item.get("holgura_mm"))
        if c_tr is not None and h_tr is not None:
            ci = int(c_tr)
            if ci not in tr_peor_por_capa or h_tr < tr_peor_por_capa[ci]:
                tr_peor_por_capa[ci] = round(h_tr, 2)

    capas_inspeccion: list[dict[str, Any]] = []
    for cp in capas_plan_lista:
        c_raw = cp.get("capa")
        if c_raw is None:
            continue
        ci = int(c_raw)
        td = tel_por_capa.get(ci) or {}
        fn_val = cp.get("fan_pct")
        fx_val = cp.get("fan_max_pct")
        fila_c: dict[str, Any] = {
            "c": ci,
            "oi": int(cp.get("obj_idx") or 1),
            "z": cp.get("z_mm"),
            "fl": cp.get("flujo_pico_mm3s"),
            "fm": cp.get("flujo_medio_mm3s"),
            "dt": cp.get("tiempo_extrusion_s"),
            "tb": cp.get("boquilla_pedida_c"),
            "tc": cp.get("cama_pedida_c"),
            "fn": fn_val,
            "vl": cp.get("vel_max_mms"),
            "ty": list(cp.get("tipos_linea") or []),
            "cf": 1 if cp.get("cambio_filamento") else 0,
            "tr": tr_peor_por_capa.get(ci),
            "to": td.get("boq_real_med_c"),
            "cam": td.get("camara_med_c"),
            "dc": td.get("caida_max_c"),
            "cn": td.get("camara_min_c"),
            "cx": td.get("camara_max_c"),
        }
        if fx_val is not None and fx_val != fn_val:
            fila_c["fx"] = fx_val
        if td.get("boq_real_min_c") is not None:
            fila_c["tn"] = td.get("boq_real_min_c")
        if td.get("boq_real_max_c") is not None:
            fila_c["tx"] = td.get("boq_real_max_c")
        if td.get("boq_obj_c") is not None:
            fila_c["ob"] = td.get("boq_obj_c")
        if td.get("pausa"):
            fila_c["pa"] = 1
        capas_inspeccion.append(fila_c)

    # Ajustes concretos recomendados para OrcaSlicer
    ajustes_orca = {
        "filament_max_volumetric_speed_calidad": flujo_calidad,
        "filament_max_volumetric_speed_velocidad": flujo_velocidad,
        "nozzle_temperature": t_cuerpo,
        "nozzle_temperature_initial_layer_recomendada": (
            temp_max_ref if (temp_max_ref is not None and t_c1 is not None and t_c1 > temp_max_ref) else t_c1
        ),
        "nozzle_temperature_initial_layer_actual": t_c1,
    }

    limites = [
        "Replix Check analiza el G-code y la telemetría adjunta; no certifica ni garantiza resistencia mecánica.",
        "Los porcentajes de Calidad (70 %) y Velocidad (86 %) son puntos de partida editables.",
    ]
    if not tiene_tel:
        limites.append("Evaluado sólo con G-code (sin CSV de telemetría térmica ni de tiempos reales).")
    if altura_mm is not None:
        limites.append("La altura de falla proviene de medición declarada por el operador (vernier/inspección visual).")
    elif altura_detenida_mm is not None:
        limites.append(
            f"La sesión se detuvo cerca de Z={altura_detenida_mm:.1f} mm; confirma con vernier dónde empezaron los defectos antes de fijar un tope."
        )

    # Serie de flujo por capa del G-code laminado (ya calculada en R1.8)
    serie_flujo_capas = serie_flujo_capas_pre

    colores_raw = hw.get("colores_filamento") or meta.get("colores_filamento") or []
    colores_fil: list[str] = []
    for c in colores_raw:
        cs = str(c).strip()
        if _RE_HEX_STRICT.match(cs):
            if len(cs) == 4:
                cs = "#" + "".join(ch * 2 for ch in cs[1:])
            colores_fil.append(cs.upper())
        if len(colores_fil) >= 16:
            break
    colores_origen = "DECLARADO" if hw.get("colores_filamento") else ("G-CODE" if meta.get("colores_filamento") else "NO_EVALUABLE")
    imagen_imp = hw.get("imagen_impresora") or {"disponible": False, "data_uri": None, "origen": "SVG_RESPALDO", "archivo": None}

    return {
        "version": VERSION_MOTOR,
        "generado_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "capa_evaluacion": "CAPA_2_TELEMETRIA" if tiene_tel else "CAPA_1_SOLO_GCODE",
        "alineacion_telemetria": alineacion_metodo,
        "reglas_disparadas": sorted(set(reglas_activas)),
        "contexto": {
            "archivo_gcode": meta.get("archivo"),
            "solo_perfil": es_solo_perfil,
            "sha256_16": meta.get("sha256_16"),
            "laminador": meta.get("laminador"),
            "impresora": impresora,
            "impresora_origen": impresora_origen,
            "imagen_impresora": imagen_imp,
            "colores_filamento": colores_fil,
            "colores_origen": colores_origen,
            "boquilla_diametro_mm": boquilla_diam,
            "boquilla_material": boquilla_mat or "No declarada",
            "hardware_del_gcode": {
                "boquilla_diametro_mm": diam_gcode,
                "boquilla_material": mat_gcode_norm,
            },
            "hardware_perfil_activo": {
                "boquilla_diametro_mm": diam_hw,
                "boquilla_material": mat_hw_norm,
            },
            "discrepancia_hardware": discrepancia_hardware,
            "material": material_nombre,
            "familia_material": familia_mat.upper() if familia_mat else None,
            "abrasivo_detectado": abrasivo,
            "materiales_abrasivos": materiales_abrasivos,
            "slots_abrasivos": [{"slot": slot, "material": nombre} for slot, nombre in por_slot.items()],
            "tipo_abrasivo": tipo_abr,
            "perfil_filamento": meta.get("nombre_perfil_filamento") or None,
            "perfil_proceso": meta.get("nombre_perfil_proceso") or None,
            "total_capas": analisis_gcode.get("total_capas_gcode"),
            "capas_con_extrusion": len(serie_flujo_capas_pre),
            "z_max_mm": analisis_gcode.get("z_max_mm"),
            "duracion_planeada_s": analisis_gcode.get("duracion_planeada_s"),
            "filamento_estimado_g": meta.get("filamento_estimado_g"),
            "altura_capa_mm": meta.get("altura_capa_mm"),
            "cama_temp_c": cama_c,
            "pa_activo": pa_activo,
            "pa_valor": pa_val,
            "fan_min_pct": fan_min,
            "fan_max_pct": fan_max,
            "retraccion_mm": meta.get("retraccion_mm"),
            "total_parametros_gcode": meta.get("total_parametros_gcode"),
            "pipeline_activo": hw.get("pipeline_activo"),
            "session_id": telemetria.get("session_id") if tiene_tel else None,
            "claves_ocultadas": meta.get("claves_ocultadas") or [],
        },
        "prueba": {
            "reconocida": bool(prueba.get("reconocida")),
            "tipo": prueba.get("tipo"),
            "unidad": prueba.get("unidad") or (UNIDAD_POR_TIPO_PRUEBA.get(str(prueba.get("tipo") or "")) if prueba.get("reconocida") else None),
            "regla": prueba.get("regla"),
            "num_escalones": len(escalones),
            "escalon_min": escalones[0].get("valor") if escalones else None,
            "escalon_max": escalones[-1].get("valor") if escalones else None,
            "escalones_resumen": [
                {"n": e.get("n") or idx, "valor": e.get("valor"), "z_hasta": _z_hasta_escalon(e)}
                for idx, e in enumerate(escalones, start=1)
            ],
        },
        "flujo": {
            "tope_sano_mm3s": tope_sano,
            "falla_mm3s": falla_flujo,
            "altura_vernier_mm": altura_mm,
            "altura_detenida_mm": altura_detenida_mm,
            "altura_origen": altura_origen,
            "calidad_mm3s": flujo_calidad,
            "velocidad_mm3s": flujo_velocidad,
            "perfil_actual_mm3s": flujo_perfil_ref,
            "estado_perfil": estado_perfil_flujo,
            "flujo_pico_p98_gcode_mm3s": analisis_gcode.get("flujo_pico_p98_mm3s"),
            "origen_techos": "DERIVADO" if tope_sano is not None else "NO_EVALUABLE",
        },
        "semaforo_prevuelo": {
            "color": peor_r1,
            "avisos": avisos_r1,
        },
        "cuello_botella": cuello,
        "componentes": {
            "calentador": nodo_calentador,
            "boquilla": nodo_boquilla,
            "ritmo": nodo_ritmo,
            "entorno": nodo_entorno,
        },
        "ajustes_orca": ajustes_orca,
        "grafica_termica": {
            "disponible": bool(serie_grafica),
            "objetivo_c": telemetria.get("boquilla_obj_med_c") if tiene_tel else t_cuerpo,
            "puntos": serie_grafica,
        },
        "grafica_flujo_capas": {
            "disponible": bool(serie_flujo_capas),
            "limite_perfil_mm3s": flujo_perfil_ref,
            "flujo_perfil_es_minimo_multislot": es_min_multislot,
            "flujo_exceso_perfil_detectado": flujo_exceso_perfil_detectado,
            "flujo_max_por_slot_observado": flujos_slots_obs,
            "pico_p98_mm3s": analisis_gcode.get("flujo_pico_p98_mm3s"),
            "pico_max_mm3s": round(pico_max_slice, 2) if pico_max_slice is not None else None,
            "capa_pico_max": capa_pico_max,
            "capas_topadas_inicio": capas_topadas_inicio,
            "capas_topadas_fin": capas_topadas_fin,
            "capas_topadas_total": len(capas_topadas_lista),
            "capas_exceso_inicio": capas_exceso_inicio,
            "capas_exceso_fin": capas_exceso_fin,
            "capas_exceso_total": len(capas_exceso_lista),
            "exceso_pct": exceso_pct,
            "puntos": serie_flujo_capas,
        },
        "margen_operativo": margen_operativo,
        "inspeccion_altura": inspeccion_altura,
        "capas_inspeccion": capas_inspeccion,
        "limites": limites,
    }
