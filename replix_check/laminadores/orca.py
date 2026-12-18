"""Lector y analizador de G-code para OrcaSlicer (adaptador v0.1).

Analiza en una pasada:
- Metadatos del perfil y firma del laminador (`base.py`).
- Detección de las 6 pruebas de calibración de OrcaSlicer (`orca_pruebas.py`, puro).
- Plan real de temperaturas (capa 1 vs cuerpo) y flujo volumétrico pico pedido en el cuerpo del G-code.
"""

from __future__ import annotations

import gzip
import hashlib
import math
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from replix_check.laminadores.base import (
    abrir_lineas_gcode,
    leer_metadatos_gcode,
    leer_metadatos_lineas,
    primer_numero,
)
from replix_check.laminadores import orca_pruebas
from replix_check.laminadores.traslados import revisar_traslados_por_objeto

_RE_MOV = re.compile(r"([XYZEF])(-?\d*\.?\d+)")
_RE_BOQUILLA = re.compile(r"^(M104|M109)\b.*?S(\d+(?:\.\d+)?)")
_RE_CAMA = re.compile(r"^(M140|M190)\b.*?S(\d+(?:\.\d+)?)")
_RE_M73_R = re.compile(r"^M73\b.*?\bR(\d+(?:\.\d+)?)")


def _analizar_plan_desde_lineas(
    lineas: Iterable[str],
    meta: dict[str, Any],
    prueba: dict[str, Any],
) -> dict[str, Any]:
    diam_fil = meta.get("diametro_filamento_mm") or 1.75
    area_fil = math.pi * (diam_fil / 2.0) ** 2

    capas_plan: list[dict[str, Any]] = []
    capa_num = 0
    z_actual = 0.0
    pos_x: float | None = None
    pos_y: float | None = None
    f_actual: float | None = None  # mm/min
    modo_relativo_e = True
    e_prev = 0.0

    temp_boq_actual: float | None = None
    temp_cama_actual: float | None = None
    r_inicial_min: float | None = None
    r_ultimo_min: float | None = None

    flujos_tramo: list[float] = []
    flujo_pico_por_capa: dict[int, float] = {}
    temp_boq_por_capa: dict[int, float] = {}
    temp_cama_por_capa: dict[int, float] = {}
    z_por_capa: dict[int, float] = {}
    r_por_capa: dict[int, float] = {}

    for raw in lineas:
        s = raw.strip()
        if not s:
            continue
        if s.startswith(";LAYER_CHANGE"):
            capa_num += 1
            if temp_boq_actual is not None and temp_boq_actual > 0:
                temp_boq_por_capa[capa_num] = temp_boq_actual
            if temp_cama_actual is not None and temp_cama_actual > 0:
                temp_cama_por_capa[capa_num] = temp_cama_actual
            continue
        if s.startswith(";Z:") and capa_num > 0:
            zv = primer_numero(s[3:])
            if zv is not None:
                z_actual = zv
                z_por_capa[capa_num] = zv
            continue
        if s.startswith(";"):
            continue

        # Quitar comentario inline
        cmd = s.split(";", 1)[0].strip()
        if not cmd:
            continue

        if cmd.startswith("M82"):
            modo_relativo_e = False
            continue
        if cmd.startswith("M83"):
            modo_relativo_e = True
            continue
        if cmd.startswith("G92"):
            for eje, val_s in _RE_MOV.findall(cmd):
                if eje == "E":
                    try:
                        e_prev = float(val_s)
                    except ValueError:
                        pass
            continue

        mb = _RE_BOQUILLA.match(cmd)
        if mb:
            t_val = float(mb.group(2))
            temp_boq_actual = t_val
            if capa_num > 0 and t_val > 0:
                temp_boq_por_capa[capa_num] = t_val
            continue

        mc = _RE_CAMA.match(cmd)
        if mc:
            c_val = float(mc.group(2))
            temp_cama_actual = c_val
            if capa_num > 0 and c_val > 0:
                temp_cama_por_capa[capa_num] = c_val
            continue

        mr = _RE_M73_R.match(cmd)
        if mr:
            rv = float(mr.group(1))
            if r_inicial_min is None and capa_num <= 2 and rv > 0:
                r_inicial_min = rv
            r_ultimo_min = rv
            if capa_num > 0 and capa_num not in r_por_capa:
                r_por_capa[capa_num] = rv
            continue

        if cmd.startswith(("G0 ", "G1 ")):
            nx, ny, de = pos_x, pos_y, 0.0
            tiene_e = False
            for eje, val_s in _RE_MOV.findall(cmd):
                try:
                    v = float(val_s)
                except ValueError:
                    continue
                if eje == "X":
                    nx = v
                elif eje == "Y":
                    ny = v
                elif eje == "Z":
                    z_actual = v
                    if capa_num > 0 and capa_num not in z_por_capa:
                        z_por_capa[capa_num] = v
                elif eje == "F" and v > 0:
                    f_actual = v
                elif eje == "E":
                    tiene_e = True
                    if modo_relativo_e:
                        de = v
                    else:
                        de = v - e_prev
                        e_prev = v

            if tiene_e and de > 0 and f_actual and f_actual > 0 and pos_x is not None and pos_y is not None and nx is not None and ny is not None:
                dist = math.hypot(nx - pos_x, ny - pos_y)
                if dist >= 0.5:  # ignorar micro-segmentos que inflan ruido numérico
                    vel_mm_s = f_actual / 60.0
                    dt_s = dist / vel_mm_s
                    if dt_s > 0.002:
                        vol_mm3 = de * area_fil
                        flujo_mm3s = vol_mm3 / dt_s
                        # Filtrar picos imposibles de purga (>120 mm³/s)
                        if 0.1 <= flujo_mm3s <= 120.0 and capa_num >= 2:
                            flujos_tramo.append(flujo_mm3s)
                            prev_max = flujo_pico_por_capa.get(capa_num, 0.0)
                            if flujo_mm3s > prev_max:
                                flujo_pico_por_capa[capa_num] = flujo_mm3s

            pos_x, pos_y = nx, ny

    for c in range(1, capa_num + 1):
        capas_plan.append({
            "capa": c,
            "z_mm": round(z_por_capa.get(c, 0.0), 3),
            "boquilla_pedida_c": temp_boq_por_capa.get(c),
            "cama_pedida_c": temp_cama_por_capa.get(c),
            "flujo_pico_mm3s": round(flujo_pico_por_capa[c], 2) if c in flujo_pico_por_capa else None,
            "r_min": r_por_capa.get(c),
        })

    # Percentil 98 del flujo volumétrico pedido en el cuerpo (evita 1 solo punto atípico de puente/purga)
    flujo_pico_p98 = None
    flujo_pico_max = None
    if flujos_tramo:
        flujos_ord = sorted(flujos_tramo)
        idx98 = min(len(flujos_ord) - 1, int(len(flujos_ord) * 0.98))
        flujo_pico_p98 = round(flujos_ord[idx98], 2)
        flujo_pico_max = round(flujos_ord[-1], 2)

    # Duración planeada: preferir estimated printing time, luego M73 R inicial
    duracion_plan_s = meta.get("duracion_estimada_s")
    if duracion_plan_s is None and r_inicial_min is not None:
        duracion_plan_s = round(r_inicial_min * 60.0, 1)

    return {
        "meta": meta,
        "prueba_calibracion": prueba,
        "total_capas_gcode": capa_num,
        "z_max_mm": round(max(z_por_capa.values()), 2) if z_por_capa else None,
        "duracion_planeada_s": duracion_plan_s,
        "boquilla_capa1_gcode_c": temp_boq_por_capa.get(1) or meta.get("boquilla_temp_capa1_c"),
        "boquilla_cuerpo_gcode_c": temp_boq_por_capa.get(2) or temp_boq_por_capa.get(3) or meta.get("boquilla_temp_c"),
        "flujo_pico_p98_mm3s": flujo_pico_p98,
        "flujo_pico_max_mm3s": flujo_pico_max,
        "capas_plan": capas_plan,
    }


def analizar_gcode_orca(ruta: str | Path) -> dict[str, Any]:
    """Analiza un G-code de OrcaSlicer en disco y devuelve metadatos, prueba detectada, traslados y plan físico."""
    meta = leer_metadatos_gcode(ruta)
    prueba = orca_pruebas.reconocer_archivo(str(ruta))
    res = _analizar_plan_desde_lineas(abrir_lineas_gcode(ruta), meta, prueba)
    if meta.get("secuencia_impresion") == "by object":
        res["traslados"] = revisar_traslados_por_objeto(abrir_lineas_gcode(ruta))
    else:
        res["traslados"] = {
            "secuencia": meta.get("secuencia_impresion") or "by layer",
            "traslados_riesgosos": [],
            "peor_holgura_mm": None,
            "estado": "SIN_RIESGO",
        }
    return res


def analizar_gcode_orca_bytes(datos: bytes, nombre: str = "subido.gcode") -> dict[str, Any]:
    """Analiza un G-code o `.gcode.gz` directamente en memoria (sin escribir en disco)."""
    crudo = gzip.decompress(datos) if (datos[:2] == b"\x1f\x8b" or nombre.lower().endswith(".gz")) else datos
    sha16 = hashlib.sha256(crudo).hexdigest()[:16]
    texto = crudo.decode("utf-8", errors="ignore")
    lineas = texto.splitlines(keepends=True)
    meta = leer_metadatos_lineas(lineas, nombre=nombre, tamano_bytes=len(datos), sha256_16=sha16)
    prueba = orca_pruebas.reconocer(lineas)
    res = _analizar_plan_desde_lineas(lineas, meta, prueba)
    if meta.get("secuencia_impresion") == "by object":
        res["traslados"] = revisar_traslados_por_objeto(lineas)
    else:
        res["traslados"] = {
            "secuencia": meta.get("secuencia_impresion") or "by layer",
            "traslados_riesgosos": [],
            "peor_holgura_mm": None,
            "estado": "SIN_RIESGO",
        }
    return res
