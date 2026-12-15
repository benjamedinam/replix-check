"""Motor puro de diagnóstico de cuellos de botella — Replix Check v0.1.

Reglas que no cambian:
- Módulo 100 % puro (sin base de datos, sin red, sin dependencias externas).
- Cero datos inventados: cada dato lleva su origen (`G-CODE`, `MEDIDO`, `DECLARADO`, `DERIVADO`, `NO_EVALUABLE`).
- No certifica ni garantiza resistencia mecánica de piezas.
- Techos prácticos iniciales (`DERIVADO`):
    * Calidad / Fuerza = 70 % del último escalón sano.
    * Velocidad segura = 86 % (−14 %) del último escalón sano.

Implementa exactamente las 6 reglas v0.1:
- R1: Pre-vuelo físico (sólo G-code, cualquier impresora).
- R2: Perfil vs. tope de flujo (G-code + medición física con vernier o referencia).
- R3: Cuello térmico / calentador (telemetría: caída >= 3.0 °C sostenida >= 30 s).
- R4: Cuello de zona de fusión / boquilla (vernier + calentador firme + ritmo >= 95 %).
- R5: Cuello de ritmo / ejes (telemetría: duración real > 5 % más lenta que el plan sin pausas).
- R6: Estabilidad térmica y entorno (oscilación >= 3.0 °C o cámara fría en ASA/ABS/PA).
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Any

VERSION_MOTOR = "0.2.0"

# Constantes con nombre (alineadas con core/analisis_capas.py y decisiones v0.1)
FACTOR_CALIDAD = 0.70
FACTOR_VELOCIDAD = 0.86
UMBRAL_CAIDA_BOQUILLA_C = 3.0
DURACION_MIN_CAIDA_S = 30.0
UMBRAL_RITMO_MIN = 0.95
UMBRAL_CAPA_AMARILLO = 0.75
UMBRAL_CAPA_ROJO = 0.90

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
    n = _norm(material_boquilla)
    return n in ("laton", "brass", "cobre", "copper")


def _es_acero_endurecido(material_boquilla: Any) -> bool:
    n = _norm(material_boquilla)
    return "acero" in n or "steel" in n or "hardened" in n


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
    es_solo_perfil = bool(meta.get("solo_perfil")) or (
        not analisis_gcode.get("total_capas_gcode")
        and not meta.get("tamano_bytes")
        and meta.get("sha256_16") == "vivo-orca"
    )
    es_espiral = es_prueba_flujo or str(meta.get("nombre_perfil_proceso", "")).lower().find("spiral") >= 0
    escalones = prueba.get("escalones") or []

    # Datos de hardware declarados o leídos del G-code
    impresora = hw.get("impresora") or meta.get("modelo_impresora_gcode") or "No declarada"
    impresora_origen = "DECLARADO" if hw.get("impresora") else ("G-CODE" if meta.get("modelo_impresora_gcode") else "NO_EVALUABLE")

    boquilla_diam = hw.get("boquilla_diametro_mm") or meta.get("boquilla_diametro_mm")
    boquilla_diam_origen = "DECLARADO" if hw.get("boquilla_diametro_mm") else ("G-CODE" if meta.get("boquilla_diametro_mm") else "NO_EVALUABLE")

    boquilla_mat = hw.get("boquilla_material") or None
    material_nombre = hw.get("material") or meta.get("material_perfil") or "No declarado"
    familia_mat = _familia_material(material_nombre) or _familia_material(meta.get("nombre_perfil_filamento"))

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

    # R1.1 Abrasivo con latón
    por_slot = _abrasivos_por_slot(material_nombre, meta)
    materiales_abrasivos = list(dict.fromkeys(por_slot.values()))
    abrasivo, tipo_abr = _es_abrasivo(" ".join(materiales_abrasivos))
    if abrasivo and _es_laton(boquilla_mat):
        _subir_color("ROJO")
        culpables = ", ".join(materiales_abrasivos)
        ubicacion = ", ".join(f"{nombre} (T{slot})" for slot, nombre in por_slot.items())
        avisos_r1.append({
            "codigo": "BOQUILLA_LATON_ABRASIVO",
            "severidad": "ROJO",
            "titulo": f"Boquilla de latón incompatible con {culpables}",
            "detalle": f"La carga abrasiva de {ubicacion} desgasta el latón. Cambia a acero endurecido antes de imprimir.",
            "origen": "DECLARADO+G-CODE",
        })

    # R1.2 Altura de capa vs diámetro de boquilla
    altura_capa = meta.get("altura_capa_mm")
    if altura_capa and boquilla_diam and boquilla_diam > 0:
        ratio_capa = altura_capa / boquilla_diam
        if not es_espiral:
            if ratio_capa > UMBRAL_CAPA_ROJO:
                _subir_color("ROJO")
                avisos_r1.append({
                    "codigo": "CAPA_EXCEDE_BOQUILLA",
                    "severidad": "ROJO",
                    "titulo": f"Capa {altura_capa:.2f} mm ({ratio_capa*100:.0f} % de boquilla)",
                    "detalle": "Supera el 90 % del diámetro de boquilla: riesgo alto de mala unión.",
                    "origen": "G-CODE",
                })
            elif ratio_capa > UMBRAL_CAPA_AMARILLO:
                _subir_color("AMARILLO")
                avisos_r1.append({
                    "codigo": "CAPA_ALTA_BOQUILLA",
                    "severidad": "AMARILLO",
                    "titulo": f"Capa {altura_capa:.2f} mm ({ratio_capa*100:.0f} % de boquilla)",
                    "detalle": "Supera el 75 % del diámetro; vigila unión entre capas.",
                    "origen": "G-CODE",
                })

    # R1.3 Temperaturas pedidas en G-code vs rango declarado (etiqueta / TDS)
    t_c1 = analisis_gcode.get("boquilla_capa1_gcode_c")
    t_cuerpo = analisis_gcode.get("boquilla_cuerpo_gcode_c")
    if temp_min_ref is not None and temp_max_ref is not None:
        if t_c1 is not None and (t_c1 < temp_min_ref or t_c1 > temp_max_ref):
            _subir_color("AMARILLO")
            diff = t_c1 - temp_max_ref if t_c1 > temp_max_ref else t_c1 - temp_min_ref
            signo = "+" if diff > 0 else ""
            avisos_r1.append({
                "codigo": "BOQUILLA_CAPA1_FUERA_RANGO",
                "severidad": "AMARILLO",
                "titulo": f"Capa 1 pide {t_c1:.0f} °C ({signo}{diff:.0f} °C sobre rango)",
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

    # R1.4 Cama fría o cámara en materiales propensos a deformación
    cama_c = meta.get("cama_temp_c")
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
        if not tiene_tel and not meta.get("camara_temp_c"):
            _subir_color("AMARILLO")
            avisos_r1.append({
                "codigo": "CAMARA_NO_DEFINIDA",
                "severidad": "AMARILLO",
                "categoria": "FALTANTE",
                "titulo": f"Sin cámara declarada para {familia_mat.upper()}",
                "detalle": "Precalienta cámara cerrada si buscas minimizar warping y delaminación.",
                "origen": "G-CODE",
            })

    # R1.5 Salto brusco de temperatura entre Capa 1 y cuerpo (>= 15 °C)
    if t_c1 is not None and t_cuerpo is not None and abs(t_c1 - t_cuerpo) >= 15.0:
        _subir_color("AMARILLO")
        avisos_r1.append({
            "codigo": "SALTO_TERMICO_C1_C2",
            "severidad": "AMARILLO",
            "titulo": f"Salto térmico Capa 1 → cuerpo ({t_c1:.0f} → {t_cuerpo:.0f} °C)",
            "detalle": "Diferencia ≥ 15 °C: las primeras capas del cuerpo se imprimen mientras la boquilla sigue ajustando.",
            "origen": "G-CODE",
        })

    # R1.6 Pressure Advance extremo (> 0.12 suele ser valor de Bowden puesto por error en directo)
    pa_hab_raw = str(meta.get("pa_habilitado") or "").strip().lower()
    pa_activo = pa_hab_raw in ("1", "true", "yes", "on")
    pa_val = meta.get("pa_valor")
    if pa_activo and pa_val is not None and pa_val > 0.12:
        _subir_color("AMARILLO")
        avisos_r1.append({
            "codigo": "PA_ALTO_POSIBLE_BOWDEN",
            "severidad": "AMARILLO",
            "titulo": f"Pressure Advance alto ({pa_val:.3f})",
            "detalle": "Valores > 0.12 en extrusor directo pueden abrir huecos en esquinas; confirma si es extrusor Bowden.",
            "origen": "G-CODE",
        })

    # R1.7 Ventilador de capa vs. polímero (ASA/ABS con ventilador alto o PLA sin ventilador)
    fan_min = meta.get("fan_min_pct")
    fan_max = meta.get("fan_max_pct")
    if familia_mat in MATERIALES_CAMARA and fan_max is not None and fan_max > 45.0:
        _subir_color("AMARILLO")
        avisos_r1.append({
            "codigo": "VENTILADOR_ALTO_TECNICO",
            "severidad": "AMARILLO",
            "titulo": f"Ventilador hasta {fan_max:.0f} % en {familia_mat.upper()}",
            "detalle": "Enfriamiento alto en polímeros técnicos aumenta riesgo de warping y menor unión entre capas.",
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

    # R1.8 Pico real de flujo del slice rozando el techo configurado del perfil (>= 90 %)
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
    capas_exceso_lista: list[int] = []
    if flujo_lim_meta and flujo_lim_meta > 0:
        capas_exceso_lista = [
            int(p["capa"]) for p in serie_flujo_capas_pre if float(p["flujo_mm3s"]) > float(flujo_lim_meta)
        ]
    capas_exceso_inicio = min(capas_exceso_lista) if capas_exceso_lista else None
    capas_exceso_fin = max(capas_exceso_lista) if capas_exceso_lista else None
    exceso_pct = (
        round(((pico_max_slice - flujo_lim_meta) / flujo_lim_meta) * 100.0, 1)
        if (pico_max_slice is not None and flujo_lim_meta and flujo_lim_meta > 0 and pico_max_slice > flujo_lim_meta)
        else None
    )

    if not es_prueba_flujo and pico_max_slice is not None and flujo_lim_meta and flujo_lim_meta > 0:
        pct_pico_lim = (pico_max_slice / flujo_lim_meta) * 100.0
        if pct_pico_lim >= 90.0:
            _subir_color("AMARILLO")
            avisos_r1.append({
                "codigo": "PICO_FLUJO_CERCA_TECHO",
                "severidad": "AMARILLO",
                "categoria": "HALLAZGO",
                "titulo": f"Pico de flujo en capa {capa_pico_max}: {pico_max_slice:.1f} / {flujo_lim_meta:.1f} mm³/s ({pct_pico_lim:.0f} %)",
                "detalle": "Esta pieza roza o supera el techo de flujo de tu perfil; reduce velocidad o verifica con Max Flowrate.",
                "origen": "G-CODE",
            })

    # Asegurar categoría en cada aviso y ordenar: ROJO > HALLAZGO cuantificado > otros HALLAZGO > FALTANTE
    _prio_codigo = {
        "BOQUILLA_LATON_ABRASIVO": 0,
        "CAPA_EXCEDE_BOQUILLA": 1,
        "CAMA_FRIA_MATERIAL_TECNICO": 2,
        "PICO_FLUJO_CERCA_TECHO": 3,
        "BOQUILLA_CAPA1_FUERA_RANGO": 4,
        "BOQUILLA_CUERPO_FUERA_RANGO": 5,
        "SALTO_TERMICO_C1_C2": 6,
        "VENTILADOR_ALTO_TECNICO": 7,
        "VENTILADOR_APAGADO_PLA": 8,
        "PA_ALTO_POSIBLE_BOWDEN": 9,
        "CAPA_ALTA_BOQUILLA": 10,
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

    # ------------------------------------------------------------------
    # R2: PERFIL VS TOPE DE FLUJO + TECHOS CALIDAD (70%) / VELOCIDAD (86%)
    # ------------------------------------------------------------------
    altura_mm = med.get("altura_mm")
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

    # R5: Ritmo / Ejes
    if tiene_tel:
        dur_real = telemetria.get("duracion_activa_s")
        dur_plan = analisis_gcode.get("duracion_planeada_s")
        if dur_real and dur_plan and dur_real > 0 and dur_plan > 0 and not telemetria.get("tuvo_pausa"):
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
                nodo_ritmo = {
                    "estado": "OK",
                    "etiqueta": "Más rápido que plan",
                    "valor": f"{pct_real:.0f} % del plan",
                    "detalle": (
                        f"{dur_real:.0f} s reales vs. {dur_plan:.0f} s planeados (plan/real = {pct_real:.0f} %). "
                        "Terminó más rápido de lo estimado, sin cuello cinemático."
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
        desv_p95 = telemetria.get("boquilla_desvio_p95_c")
        desv_max = desv_p95 if desv_p95 is not None else telemetria.get("boquilla_desvio_max_c")

        if caida_sost:
            reglas_activas.append("R3")
            capa_c = telemetria.get("caida_detectada_capa")
            flujo_en_caida = None
            if capa_c and es_prueba_flujo:
                for esc in escalones:
                    if esc.get("capa_desde") and esc.get("capa_hasta") and esc["capa_desde"] <= capa_c <= esc["capa_hasta"]:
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
        elif b_min is not None and b_max is not None:
            nodo_calentador = {
                "estado": "OK",
                "etiqueta": "Firme",
                "valor": f"{b_min:.0f}–{b_max:.0f} °C",
                "detalle": f"Desvío máximo {desv_max:.1f} °C contra objetivo.",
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
                "detalle": "Límite mecánico honesto: las propiedades de hoja técnica suelen requerir cámara caliente.",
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

    # R4 & diagnóstico principal de cuello de botella
    cuello: dict[str, Any]
    if tiene_tel and nodo_calentador["estado"] == "ERROR":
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
    elif tope_sano is not None and tiene_tel and nodo_calentador["estado"] == "OK" and (razon_ritmo is None or razon_ritmo >= UMBRAL_RITMO_MIN):
        reglas_activas.append("R4")
        etq_mat = "acero endurecido" if _es_acero_endurecido(boquilla_mat) else (boquilla_mat or "boquilla actual")
        ejes = " y sin freno de ejes" if razon_ritmo is not None else ""
        evidencia = f"La falla en {falla_flujo:.1f} mm³/s" if falla_flujo is not None else "El tope medido"
        cuello = {
            "tipo": "ZONA_FUSION_BOQUILLA",
            "regla": "R4",
            "severidad": "AMARILLO",
            "titulo": f"Límite de fusión en {etq_mat} ({tope_sano:.1f} mm³/s)",
            "resumen": f"Calentador firme ({nodo_calentador['valor']}){ejes}. {evidencia} apunta a la zona de fusión.",
            "accion": f"Usa {flujo_calidad:.1f} mm³/s para Calidad o {flujo_velocidad:.1f} mm³/s para Velocidad en OrcaSlicer.",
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
        cuello = {
            "tipo": "TOPE_VERNIER_SIN_TELEMETRIA",
            "regla": "R2",
            "severidad": "INFO",
            "titulo": f"Tope medido por vernier: {tope_sano:.1f} mm³/s (sin telemetría)",
            "resumen": "Evaluado sólo con G-code y medida física; conecta CSV para separar calentador vs. zona de fusión.",
            "accion": f"Usa {flujo_calidad:.1f} mm³/s para Calidad o {flujo_velocidad:.1f} mm³/s para Velocidad en OrcaSlicer.",
        }
        nodo_boquilla = {
            "estado": "AVISO",
            "etiqueta": f"{tope_sano:.1f} máx",
            "valor": f"{tope_sano:.1f} mm³/s",
            "detalle": "Tope por vernier (sin telemetría térmica en vivo).",
            "origen": "DECLARADO",
        }
    else:
        _acciones_r1 = {
            "BOQUILLA_LATON_ABRASIVO": "Cambia a boquilla de acero endurecido en tu impresora y perfil antes de imprimir.",
            "CAPA_EXCEDE_BOQUILLA": "Baja la altura de capa a ≤ 75 % del diámetro de la boquilla.",
            "CAMA_FRIA_MATERIAL_TECNICO": "Sube la temperatura de cama según la hoja técnica del polímero.",
            "PICO_FLUJO_CERCA_TECHO": "Reduce la velocidad en esas capas o verifica el límite con Max Flowrate.",
            "SALTO_TERMICO_C1_C2": "Acerca la temperatura de capa 1 a la del cuerpo (diferencia < 15 °C).",
            "VENTILADOR_ALTO_TECNICO": "Baja el ventilador de capa a ≤ 45 % para reducir warping y mejorar unión.",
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

    # Serie para gráfica térmica (cruzando capa real con flujo del escalón o pico del G-code)
    flujo_por_capa: dict[int, float] = {}
    if es_prueba_flujo:
        for esc in escalones:
            c1, c2, val = esc.get("capa_desde"), esc.get("capa_hasta"), esc.get("valor")
            if c1 and c2 and val is not None:
                for c in range(int(c1), int(c2) + 1):
                    flujo_por_capa[c] = float(val)
    else:
        for cp in analisis_gcode.get("capas_plan") or []:
            if cp.get("flujo_pico_mm3s") is not None:
                flujo_por_capa[int(cp["capa"])] = float(cp["flujo_pico_mm3s"])

    serie_grafica: list[dict[str, Any]] = []
    if tiene_tel:
        for pto in telemetria.get("serie_capas") or []:
            c = int(pto["capa"])
            if c < 2:
                continue
            serie_grafica.append({
                "capa": c,
                "flujo_mm3s": flujo_por_capa.get(c),
                "boq_real_c": pto["boq_real_med_c"],
                "boq_obj_c": pto["boq_obj_c"],
            })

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
        "Replix Check mide y diagnostica el proceso; no certifica ni garantiza resistencia mecánica de piezas.",
        "Los techos de Calidad (70 %) y Velocidad (86 %) son reglas prácticas iniciales (origen: DERIVADO).",
    ]
    if not tiene_tel:
        limites.append("Evaluado en Capa 1 (sólo G-code): sin telemetría térmica ni de ritmo en vivo.")
    if altura_mm is not None:
        limites.append("La altura de falla proviene de medición declarada por el operador (vernier/inspección visual).")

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
            "pico_p98_mm3s": analisis_gcode.get("flujo_pico_p98_mm3s"),
            "pico_max_mm3s": round(pico_max_slice, 2) if pico_max_slice is not None else None,
            "capa_pico_max": capa_pico_max,
            "capas_exceso_inicio": capas_exceso_inicio,
            "capas_exceso_fin": capas_exceso_fin,
            "capas_exceso_total": len(capas_exceso_lista),
            "exceso_pct": exceso_pct,
            "puntos": serie_flujo_capas,
        },
        "limites": limites,
    }
