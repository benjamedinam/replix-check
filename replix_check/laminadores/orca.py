"""Lector y analizador de G-code para OrcaSlicer (adaptador v0.3.0).

Analiza en una pasada:
- Metadatos del perfil y firma del laminador (`base.py`).
- Detección de las 6 pruebas de calibración de OrcaSlicer (`orca_pruebas.py`, puro).
- Plan real por capa: temperaturas, ventilador de capa (`P0`), velocidad y flujo
  (pico y medio ponderado), tiempo y volumen de extrusión, `;TYPE:...`, cambio de
  filamento y desplazamiento en bytes UTF-8 para alinear `file_position` de Klipper.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from replix_check.laminadores.base import (
    MAX_GCODE_UNCOMPRESSED_BYTES,
    MAX_LINEA_BYTES,
    ErrorTamanoArchivo,
    abrir_lineas_gcode,
    descomprimir_gzip_limitado,
    es_marcador_cambio_capa,
    extraer_tipo_linea_marcador,
    extraer_z_marcador,
    iter_lineas_y_bytes_gcode,
    leer_metadatos_gcode,
    leer_metadatos_lineas,
    longitud_arco_xy,
    resolver_ij_desde_r,
)
from replix_check.laminadores import orca_pruebas
from replix_check.laminadores.traslados import (
    _extraer_nombre_exclude_object,
    _extraer_nombre_objeto_comentario,
    revisar_traslados_por_objeto,
)

HIST_FLUJO_BIN_MM3S = 0.01

_RE_CMD_MOV_ORCA = re.compile(r"^G0*([0-3])(?=\s|[XYZEFIJR]|$)(.*)$", re.IGNORECASE)
_RE_CMD_G92_ORCA = re.compile(r"^G0*92(?=\s|[XYZE]|$)(.*)$", re.IGNORECASE)
_RE_MOV_ORCA = re.compile(r"([XYZEFIJR])(-?\d*\.?\d+)", re.IGNORECASE)
_RE_BOQUILLA_PLAN = re.compile(r"^(M104|M109)\b.*?S(\d+(?:\.\d+)?)")
_RE_CAMA = re.compile(r"^(M140|M190)\b.*?S(\d+(?:\.\d+)?)")
_RE_M73_R = re.compile(r"^M73\b.*?\bR(\d+(?:\.\d+)?)")
_RE_M106_ORCA = re.compile(r"^M106\b(.*)$")
_RE_M107_ORCA = re.compile(r"^M107\b(.*)$")
_RE_PARAM_P_ORCA = re.compile(r"\bP(\d+)\b")
_RE_PARAM_S_ORCA = re.compile(r"\bS(\d+(?:\.\d+)?)\b")
_RE_CAMBIO_T_ORCA = re.compile(r"^T([0-9]|1[0-5])\b")


def _analizar_plan_desde_lineas(
    lineas: Iterable[str],
    meta: dict[str, Any],
    prueba: dict[str, Any],
    largos_bytes: Iterable[int] | None = None,
) -> dict[str, Any]:
    diam_fil = meta.get("diametro_filamento_mm") or 1.75
    area_fil = math.pi * (diam_fil / 2.0) ** 2
    flujos_por_slot = meta.get("flujos_por_slot") or []
    slots_usados = meta.get("slots_usados") or []
    herramienta_actual = int(slots_usados[0]) if len(slots_usados) == 1 else 0
    herramienta_vista: int | None = None

    capas_plan: list[dict[str, Any]] = []
    capa_num = 0
    z_actual = 0.0
    pos_x: float | None = None
    pos_y: float | None = None
    f_actual: float | None = None  # mm/min
    absoluto_xyz = True
    modo_relativo_e = True
    e_prev = 0.0

    temp_boq_actual: float | None = None
    temp_cama_actual: float | None = None
    fan_actual_pct: float | None = None
    r_inicial_min: float | None = None
    r_ultimo_min: float | None = None
    offset_bytes = 0

    usa_marcas_objeto = False
    obj_nombre_actual: str | None = None
    obj_idx_por_nombre: dict[str, int] = {}
    obj_idx_actual = 1
    z_max_obj_actual: float | None = None
    obj_idx_por_capa: dict[int, int] = {}
    capa_tiene_extrusion = False
    movimientos_extrusion_count = 0
    arcos_detectados = 0

    flujos_tramo: list[float] = []
    flujos_tramo_todos: list[float] = []
    flujo_max_global: float | None = None
    hist_flujo_bins: dict[float, list[float]] = {}  # bin -> [dt_sum, fl_weighted_sum]
    flujo_max_por_slot_obs: dict[int, float] = {}
    flujo_pico_por_capa: dict[int, float] = {}
    temp_boq_por_capa: dict[int, float] = {}
    temp_cama_por_capa: dict[int, float] = {}
    fan_por_capa: dict[int, float] = {}
    fan_max_por_capa: dict[int, float] = {}
    vel_max_por_capa: dict[int, float] = {}
    tiempo_extr_por_capa: dict[int, float] = {}
    vol_extr_por_capa: dict[int, float] = {}
    tipos_por_capa: dict[int, list[str]] = {}
    tipos_vistos_capa: set[str] = set()
    cambio_fil_por_capa: dict[int, bool] = {}
    byte_inicio_por_capa: dict[int, int] = {}
    byte_fin_por_capa: dict[int, int] = {}
    z_por_capa: dict[int, float] = {}
    r_por_capa: dict[int, float] = {}
    herramientas_por_capa: dict[int, list[int]] = {}
    # Geometría compacta observable por objeto y por capa (alzado X-Z + huella Capa 1 X-Y)
    bounds_obj: dict[int, list[float]] = {}  # obj_idx -> [x_min, x_max, y_min, y_max, z_min, z_max]
    c1_bounds_por_obj: dict[int, list[float]] = {}  # obj_idx -> [x_min, x_max, y_min, y_max] de su 1a capa real
    z_primera_capa_por_obj: dict[int, float] = {}
    nombre_obj_por_idx: dict[int, str] = {}
    x_rango_por_capa: dict[int, list[float]] = {}  # capa -> [x_min, x_max]
    c1_bounds: list[float] | None = None  # [x_min, x_max, y_min, y_max]
    c1_largo_extr_mm = 0.0
    c1_tramos_muestra: list[list[float]] = []  # hasta 96 segmentos compactos [x0, y0, x1, y1] de Capa 1
    c1_tramos_vistos = 0
    tipo_linea_actual: str | None = None
    _tipos_aux_huella = ("skirt", "brim", "wipe tower", "prime tower", "custom", "support")
    g92_off_x = 0.0
    g92_off_y = 0.0
    g92_off_z = 0.0

    def _extremos_segmento_o_arco(
        ax0: float, ay0: float, ax1: float, ay1: float,
        es_arc: bool, iof: float | None, jof: float | None, hor: bool,
    ) -> tuple[float, float, float, float, float]:
        if not es_arc or (iof is None and jof is None):
            return min(ax0, ax1), max(ax0, ax1), min(ay0, ay1), max(ay0, ay1), math.hypot(ax1 - ax0, ay1 - ay0)
        iv = iof or 0.0
        jv = jof or 0.0
        r = math.hypot(iv, jv)
        if r <= 1e-6:
            return min(ax0, ax1), max(ax0, ax1), min(ay0, ay1), max(ay0, ay1), math.hypot(ax1 - ax0, ay1 - ay0)
        cx, cy = ax0 + iv, ay0 + jv
        largo = longitud_arco_xy(ax0, ay0, ax1, ay1, iv, jv, hor)
        if math.hypot(ax1 - ax0, ay1 - ay0) <= 1e-4:
            return cx - r, cx + r, cy - r, cy + r, largo
        xs = [ax0, ax1]
        ys = [ay0, ay1]
        a0 = math.atan2(ay0 - cy, ax0 - cx)
        a1 = math.atan2(ay1 - cy, ax1 - cx)
        two_pi = 2.0 * math.pi
        if hor:
            barrido = (a0 - a1) % two_pi
            if barrido <= 1e-6:
                barrido = two_pi
            for ang in (0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi):
                delta = (a0 - ang) % two_pi
                if delta <= barrido + 1e-6:
                    xs.append(cx + r * math.cos(ang))
                    ys.append(cy + r * math.sin(ang))
        else:
            barrido = (a1 - a0) % two_pi
            if barrido <= 1e-6:
                barrido = two_pi
            for ang in (0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi):
                delta = (ang - a0) % two_pi
                if delta <= barrido + 1e-6:
                    xs.append(cx + r * math.cos(ang))
                    ys.append(cy + r * math.sin(ang))
        return min(xs), max(xs), min(ys), max(ys), largo

    iter_largos = iter(largos_bytes) if largos_bytes is not None else None

    for raw in lineas:
        largo_bytes = next(iter_largos) if iter_largos is not None else len(raw.encode("utf-8"))
        s = raw.strip()
        if not s:
            offset_bytes += largo_bytes
            continue
        if es_marcador_cambio_capa(s):
            if capa_num > 0:
                byte_fin_por_capa[capa_num] = offset_bytes
            capa_num += 1
            capa_tiene_extrusion = False
            tipo_linea_actual = None
            byte_inicio_por_capa[capa_num] = offset_bytes
            obj_idx_por_capa[capa_num] = obj_idx_actual
            tipos_vistos_capa = set()
            if temp_boq_actual is not None and temp_boq_actual > 0:
                temp_boq_por_capa[capa_num] = temp_boq_actual
            if temp_cama_actual is not None and temp_cama_actual > 0:
                temp_cama_por_capa[capa_num] = temp_cama_actual
            if fan_actual_pct is not None:
                fan_por_capa[capa_num] = fan_actual_pct
                fan_max_por_capa[capa_num] = fan_actual_pct
            offset_bytes += largo_bytes
            continue
        z_marc = extraer_z_marcador(s)
        if z_marc is not None:
            if (
                not usa_marcas_objeto
                and z_max_obj_actual is not None
                and (round(z_max_obj_actual * 1000) - round(z_marc * 1000)) >= 150
            ):
                obj_idx_actual += 1
                z_max_obj_actual = z_marc
            z_actual = z_marc
            if capa_num > 0:
                z_por_capa[capa_num] = z_marc
                if not capa_tiene_extrusion:
                    obj_idx_por_capa[capa_num] = obj_idx_actual
            if z_max_obj_actual is None or z_marc > z_max_obj_actual:
                z_max_obj_actual = z_marc
            offset_bytes += largo_bytes
            continue
        if s.startswith(";"):
            tipo_txt = extraer_tipo_linea_marcador(s)
            if capa_num > 0 and tipo_txt is not None:
                tipo_linea_actual = tipo_txt
                if tipo_txt not in tipos_vistos_capa:
                    tipos_vistos_capa.add(tipo_txt)
                    tipos_por_capa.setdefault(capa_num, []).append(tipo_txt)
                offset_bytes += largo_bytes
                continue
            resto_up = s[1:].lstrip().upper()
            if capa_num > 0 and resto_up.startswith("CHANGE_FILAMENT"):
                cambio_fil_por_capa[capa_num] = True
            elif "printing object" in s.lower():
                nombre_obj = _extraer_nombre_objeto_comentario(s)
                if nombre_obj:
                    usa_marcas_objeto = True
                    if nombre_obj not in obj_idx_por_nombre:
                        obj_idx_por_nombre[nombre_obj] = len(obj_idx_por_nombre) + 1
                    nuevo_idx = obj_idx_por_nombre[nombre_obj]
                    nombre_obj_por_idx[nuevo_idx] = nombre_obj
                    if obj_nombre_actual is not None and nuevo_idx != obj_idx_actual:
                        z_max_obj_actual = None
                    obj_nombre_actual = nombre_obj
                    obj_idx_actual = nuevo_idx
                    if capa_num > 0 and not capa_tiene_extrusion:
                        obj_idx_por_capa[capa_num] = obj_idx_actual
            offset_bytes += largo_bytes
            continue

        # Quitar comentario inline
        cmd = s.split(";", 1)[0].strip()
        if not cmd:
            offset_bytes += largo_bytes
            continue

        cmd_up = cmd.upper()
        if cmd_up.startswith("EXCLUDE_OBJECT_START"):
            nombre_obj = _extraer_nombre_exclude_object(cmd)
            if nombre_obj:
                usa_marcas_objeto = True
                if nombre_obj not in obj_idx_por_nombre:
                    obj_idx_por_nombre[nombre_obj] = len(obj_idx_por_nombre) + 1
                nuevo_idx = obj_idx_por_nombre[nombre_obj]
                nombre_obj_por_idx[nuevo_idx] = nombre_obj
                if obj_nombre_actual is not None and nuevo_idx != obj_idx_actual:
                    z_max_obj_actual = None
                obj_nombre_actual = nombre_obj
                obj_idx_actual = nuevo_idx
                if capa_num > 0 and not capa_tiene_extrusion:
                    obj_idx_por_capa[capa_num] = obj_idx_actual
            offset_bytes += largo_bytes
            continue

        m_t = _RE_CAMBIO_T_ORCA.match(cmd_up)
        if cmd_up == "M6211" or cmd_up.startswith("M6211 "):
            if capa_num > 0:
                cambio_fil_por_capa[capa_num] = True
            offset_bytes += largo_bytes
            continue
        if m_t:
            t_num = int(m_t.group(1))
            es_cambio = (herramienta_vista is not None and t_num != herramienta_vista) or (herramienta_vista is None and t_num > 0)
            herramienta_vista = t_num
            herramienta_actual = t_num
            if capa_num > 0 and es_cambio:
                cambio_fil_por_capa[capa_num] = True
            offset_bytes += largo_bytes
            continue

        if cmd_up in ("G90", "G090") or cmd_up.startswith(("G90 ", "G90\t", "G090 ", "G090\t")):
            absoluto_xyz = True
            offset_bytes += largo_bytes
            continue
        if cmd_up in ("G91", "G091") or cmd_up.startswith(("G91 ", "G91\t", "G091 ", "G091\t")):
            absoluto_xyz = False
            offset_bytes += largo_bytes
            continue
        if cmd_up in ("M82", "M082") or cmd_up.startswith(("M82 ", "M82\t")):
            modo_relativo_e = False
            offset_bytes += largo_bytes
            continue
        if cmd_up in ("M83", "M083") or cmd_up.startswith(("M83 ", "M83\t")):
            modo_relativo_e = True
            offset_bytes += largo_bytes
            continue
        m_g92 = _RE_CMD_G92_ORCA.match(cmd)
        if m_g92:
            for eje_raw, val_s in _RE_MOV_ORCA.findall(m_g92.group(1)):
                eje = eje_raw.upper()
                try:
                    val_g92 = float(val_s)
                except ValueError:
                    continue
                if eje == "E":
                    e_prev = val_g92
                elif eje == "X":
                    if pos_x is not None:
                        g92_off_x = (pos_x + g92_off_x) - val_g92
                    pos_x = val_g92
                elif eje == "Y":
                    if pos_y is not None:
                        g92_off_y = (pos_y + g92_off_y) - val_g92
                    pos_y = val_g92
                elif eje == "Z":
                    g92_off_z = (z_actual + g92_off_z) - val_g92
                    z_actual = val_g92
            offset_bytes += largo_bytes
            continue

        mb = _RE_BOQUILLA_PLAN.match(cmd_up)
        if mb:
            t_val = float(mb.group(2))
            temp_boq_actual = t_val
            if capa_num > 0 and t_val > 0:
                temp_boq_por_capa[capa_num] = t_val
            offset_bytes += largo_bytes
            continue

        mc = _RE_CAMA.match(cmd_up)
        if mc:
            c_val = float(mc.group(2))
            temp_cama_actual = c_val
            if capa_num > 0 and c_val > 0:
                temp_cama_por_capa[capa_num] = c_val
            offset_bytes += largo_bytes
            continue

        m106 = _RE_M106_ORCA.match(cmd_up)
        if m106:
            args_fan = m106.group(1)
            mp = _RE_PARAM_P_ORCA.search(args_fan)
            # Sólo ventilador de capa (sin P o P0); ignorar auxiliares P1/P2/P3
            if mp is None or int(mp.group(1)) == 0:
                ms = _RE_PARAM_S_ORCA.search(args_fan)
                if ms is not None:
                    s_clamped = max(0.0, min(255.0, float(ms.group(1))))
                    fan_pct = round(s_clamped / 255.0 * 100.0, 1)
                    fan_actual_pct = fan_pct
                    if capa_num > 0:
                        fan_por_capa[capa_num] = fan_pct
                        prev_fx = fan_max_por_capa.get(capa_num)
                        if prev_fx is None or fan_pct > prev_fx:
                            fan_max_por_capa[capa_num] = fan_pct
            offset_bytes += largo_bytes
            continue

        m107 = _RE_M107_ORCA.match(cmd_up)
        if m107:
            args_fan = m107.group(1)
            mp = _RE_PARAM_P_ORCA.search(args_fan)
            if mp is None or int(mp.group(1)) == 0:
                fan_actual_pct = 0.0
                if capa_num > 0:
                    fan_por_capa[capa_num] = 0.0
                    fan_max_por_capa.setdefault(capa_num, 0.0)
            offset_bytes += largo_bytes
            continue

        mr = _RE_M73_R.match(cmd_up)
        if mr:
            rv = float(mr.group(1))
            if r_inicial_min is None and capa_num <= 2 and rv > 0:
                r_inicial_min = rv
            r_ultimo_min = rv
            if capa_num > 0 and capa_num not in r_por_capa:
                r_por_capa[capa_num] = rv
            offset_bytes += largo_bytes
            continue

        m_mov = _RE_CMD_MOV_ORCA.match(cmd)
        if m_mov:
            mov_code = m_mov.group(1)
            es_arco = mov_code in ("2", "3")
            es_horario = mov_code == "2"
            nx, ny, nz, de = pos_x, pos_y, z_actual, 0.0
            i_off: float | None = None
            j_off: float | None = None
            r_arco: float | None = None
            tiene_e = False
            for eje_raw, val_s in _RE_MOV_ORCA.findall(m_mov.group(2)):
                eje = eje_raw.upper()
                try:
                    v = float(val_s)
                except ValueError:
                    continue
                if eje == "X":
                    nx = v if absoluto_xyz else ((pos_x or 0.0) + v)
                elif eje == "Y":
                    ny = v if absoluto_xyz else ((pos_y or 0.0) + v)
                elif eje == "Z":
                    nz = v if absoluto_xyz else (z_actual + v)
                elif eje == "I":
                    i_off = v
                elif eje == "J":
                    j_off = v
                elif eje == "R":
                    r_arco = v
                elif eje == "F" and v > 0:
                    f_actual = v
                elif eje == "E":
                    tiene_e = True
                    if modo_relativo_e:
                        de = v
                    else:
                        de = v - e_prev
                        e_prev = v

            if es_arco:
                arcos_detectados += 1
                if i_off is None and j_off is None and r_arco is not None and pos_x is not None and pos_y is not None and nx is not None and ny is not None:
                    ij_res = resolver_ij_desde_r(pos_x, pos_y, nx, ny, r_arco, es_horario)
                    if ij_res is not None:
                        i_off, j_off = ij_res

            z_actual = nz
            if capa_num > 0 and capa_num not in z_por_capa and z_actual > 0:
                z_por_capa[capa_num] = z_actual

            if tiene_e and de > 0:
                if capa_num >= 1 and pos_x is not None and pos_y is not None and nx is not None and ny is not None:
                    px0 = pos_x + g92_off_x
                    py0 = pos_y + g92_off_y
                    px1 = nx + g92_off_x
                    py1 = ny + g92_off_y
                    pz_phys = z_por_capa.get(capa_num, z_actual + g92_off_z)
                    oi_act = obj_idx_actual
                    sx_min, sx_max, sy_min, sy_max, seg_len_real = _extremos_segmento_o_arco(
                        px0, py0, px1, py1, es_arco, i_off, j_off, es_horario
                    )
                    if seg_len_real > 1e-4:
                        movimientos_extrusion_count += 1
                    es_aux_huella = bool(tipo_linea_actual and any(tok in tipo_linea_actual.lower() for tok in _tipos_aux_huella))
                    if seg_len_real > 1e-4:
                        if not es_aux_huella:
                            bo = bounds_obj.get(oi_act)
                            if bo is None:
                                bounds_obj[oi_act] = [sx_min, sx_max, sy_min, sy_max, pz_phys, pz_phys]
                            else:
                                bo[0] = min(bo[0], sx_min)
                                bo[1] = max(bo[1], sx_max)
                                bo[2] = min(bo[2], sy_min)
                                bo[3] = max(bo[3], sy_max)
                                bo[4] = min(bo[4], pz_phys)
                                bo[5] = max(bo[5], pz_phys)
                        xr = x_rango_por_capa.get(capa_num)
                        if xr is None:
                            x_rango_por_capa[capa_num] = [sx_min, sx_max]
                        else:
                            xr[0] = min(xr[0], sx_min)
                            xr[1] = max(xr[1], sx_max)
                        if not es_aux_huella and pz_phys > 0:
                            z_c1_obj = z_primera_capa_por_obj.get(oi_act)
                            if z_c1_obj is None:
                                z_primera_capa_por_obj[oi_act] = pz_phys
                                z_c1_obj = pz_phys
                            if abs(pz_phys - z_c1_obj) <= 0.05:
                                c1_largo_extr_mm += seg_len_real
                                bo1 = c1_bounds_por_obj.get(oi_act)
                                if bo1 is None:
                                    c1_bounds_por_obj[oi_act] = [sx_min, sx_max, sy_min, sy_max]
                                else:
                                    bo1[0] = min(bo1[0], sx_min)
                                    bo1[1] = max(bo1[1], sx_max)
                                    bo1[2] = min(bo1[2], sy_min)
                                    bo1[3] = max(bo1[3], sy_max)
                                if c1_bounds is None:
                                    c1_bounds = [sx_min, sx_max, sy_min, sy_max]
                                else:
                                    c1_bounds[0] = min(c1_bounds[0], sx_min)
                                    c1_bounds[1] = max(c1_bounds[1], sx_max)
                                    c1_bounds[2] = min(c1_bounds[2], sy_min)
                                    c1_bounds[3] = max(c1_bounds[3], sy_max)
                                c1_tramos_vistos += 1
                                if len(c1_tramos_muestra) < 96:
                                    c1_tramos_muestra.append([round(px0, 1), round(py0, 1), round(px1, 1), round(py1, 1)])
                                elif c1_tramos_vistos % max(2, c1_tramos_vistos // 96) == 0:
                                    c1_tramos_muestra[c1_tramos_vistos % 96] = [round(px0, 1), round(py0, 1), round(px1, 1), round(py1, 1)]
                if f_actual and f_actual > 0 and pos_x is not None and pos_y is not None and nx is not None and ny is not None:
                    if es_arco and (i_off is not None or j_off is not None):
                        dist = longitud_arco_xy(pos_x, pos_y, nx, ny, i_off or 0.0, j_off or 0.0, es_horario)
                    else:
                        dist = math.hypot(nx - pos_x, ny - pos_y)
                    if dist >= 0.05:  # integrar micro-segmentos de curvas/arcos sin perder flujo real ni tiempo
                        vel_mm_s = f_actual / 60.0
                        dt_s = dist / vel_mm_s
                        if dt_s > 0.0002:
                            vol_mm3 = de * area_fil
                            flujo_mm3s = vol_mm3 / dt_s
                            # Filtrar picos imposibles de purga (>120 mm³/s)
                            if 0.1 <= flujo_mm3s <= 120.0 and capa_num >= 1:
                                capa_tiene_extrusion = True
                                if z_max_obj_actual is None or z_actual > z_max_obj_actual:
                                    z_max_obj_actual = z_actual
                                tiempo_extr_por_capa[capa_num] = tiempo_extr_por_capa.get(capa_num, 0.0) + dt_s
                                vol_extr_por_capa[capa_num] = vol_extr_por_capa.get(capa_num, 0.0) + vol_mm3
                                b_key = round(flujo_mm3s, 2)
                                bin_acc = hist_flujo_bins.get(b_key)
                                if bin_acc is None:
                                    hist_flujo_bins[b_key] = [dt_s, flujo_mm3s * dt_s]
                                else:
                                    bin_acc[0] += dt_s
                                    bin_acc[1] += flujo_mm3s * dt_s
                                prev_vel = vel_max_por_capa.get(capa_num, 0.0)
                                if vel_mm_s > prev_vel:
                                    vel_max_por_capa[capa_num] = vel_mm_s
                                h_list = herramientas_por_capa.setdefault(capa_num, [])
                                if herramienta_actual not in h_list:
                                    h_list.append(herramienta_actual)
                                # R03: incluir Capa 1 en el pico máximo global, por capa y por slot (no ocultar excesos en C1)
                                flujos_tramo_todos.append(flujo_mm3s)
                                if flujo_max_global is None or flujo_mm3s > flujo_max_global:
                                    flujo_max_global = flujo_mm3s
                                prev_max = flujo_pico_por_capa.get(capa_num, 0.0)
                                if flujo_mm3s > prev_max:
                                    flujo_pico_por_capa[capa_num] = flujo_mm3s
                                prev_slot = flujo_max_por_slot_obs.get(herramienta_actual, 0.0)
                                if flujo_mm3s > prev_slot:
                                    flujo_max_por_slot_obs[herramienta_actual] = flujo_mm3s
                                if capa_num >= 2:
                                    flujos_tramo.append(flujo_mm3s)

            pos_x, pos_y = nx, ny

        offset_bytes += largo_bytes

    if capa_num > 0:
        byte_fin_por_capa[capa_num] = offset_bytes

    formato_no_compatible = (capa_num == 0) or (movimientos_extrusion_count == 0)

    tiempo_extr_total_s = 0.0
    for c in range(1, capa_num + 1):
        t_extr = tiempo_extr_por_capa.get(c, 0.0)
        v_extr = vol_extr_por_capa.get(c, 0.0)
        if t_extr > 0.0:
            tiempo_extr_total_s += t_extr
        capas_plan.append({
            "capa": c,
            "obj_idx": obj_idx_por_capa.get(c, 1),
            "z_mm": round(z_por_capa.get(c, 0.0), 3),
            "boquilla_pedida_c": temp_boq_por_capa.get(c),
            "cama_pedida_c": temp_cama_por_capa.get(c),
            "flujo_pico_mm3s": round(flujo_pico_por_capa[c], 2) if c in flujo_pico_por_capa else None,
            "r_min": r_por_capa.get(c),
            "fan_pct": fan_por_capa.get(c),
            "fan_max_pct": fan_max_por_capa.get(c),
            "vel_max_mms": round(vel_max_por_capa[c], 2) if c in vel_max_por_capa else None,
            "flujo_medio_mm3s": round(v_extr / t_extr, 2) if t_extr > 0.0 else None,
            "tiempo_extrusion_s": round(t_extr, 2),
            "vol_extrusion_mm3": round(v_extr, 2),
            "tipos_linea": tipos_por_capa.get(c, []),
            "cambio_filamento": bool(cambio_fil_por_capa.get(c, False)),
            "slots_activos": herramientas_por_capa.get(c, []),
            "byte_inicio": byte_inicio_por_capa.get(c, 0),
            "byte_fin": byte_fin_por_capa.get(c, 0),
        })

    # Percentil 98 en el cuerpo (respaldo a todas las capas en piezas de 1 capa) y máximo real incluyendo Capa 1
    flujo_pico_p98 = None
    flujo_pico_max = round(flujo_max_global, 2) if flujo_max_global is not None else None
    muestra_p98 = flujos_tramo if flujos_tramo else flujos_tramo_todos
    if muestra_p98:
        flujos_ord = sorted(muestra_p98)
        idx98 = min(len(flujos_ord) - 1, int(len(flujos_ord) * 0.98))
        flujo_pico_p98 = round(flujos_ord[idx98], 2)

    flujo_histograma_s = [
        [round(acc[1] / acc[0], 3), round(acc[0], 4)]
        for _, acc in sorted(hist_flujo_bins.items())
        if acc[0] > 0.0
    ]

    flujo_por_slot_resumen: list[dict[str, Any]] = []
    materiales_lista = meta.get("materiales_lista") or []
    for s_idx, f_max_obs in sorted(flujo_max_por_slot_obs.items()):
        lim_s = flujos_por_slot[s_idx] if s_idx < len(flujos_por_slot) else None
        mat_s = materiales_lista[s_idx] if s_idx < len(materiales_lista) else None
        flujo_por_slot_resumen.append({
            "slot": s_idx + 1,
            "material": mat_s,
            "flujo_max_observado_mm3s": round(f_max_obs, 2),
            "limite_perfil_mm3s": round(float(lim_s), 2) if (lim_s is not None and lim_s > 0) else None,
            "excede_limite_heuristico": bool(lim_s is not None and lim_s > 0 and f_max_obs > float(lim_s) * 1.15),
        })

    # Duración planeada: preferir estimated printing time, luego M73 R inicial
    duracion_plan_s = meta.get("duracion_estimada_s")
    if duracion_plan_s is None and r_inicial_min is not None:
        duracion_plan_s = round(r_inicial_min * 60.0, 1)

    total_objetos = len(bounds_obj) if bounds_obj else (len(set(obj_idx_por_capa.values())) if obj_idx_por_capa else 0)

    # Silueta X-Z compacta (hasta 48 bandas ordenadas por Z para cualquier G-code)
    perfil_xz_crudo: list[list[float]] = []
    for c_k in sorted(x_rango_por_capa):
        zc = z_por_capa.get(c_k)
        if zc is not None and zc > 0:
            xr = x_rango_por_capa[c_k]
            perfil_xz_crudo.append([round(zc, 2), round(xr[0], 2), round(xr[1], 2), int(obj_idx_por_capa.get(c_k, 1))])
    if len(perfil_xz_crudo) > 48:
        paso_xz = max(1, len(perfil_xz_crudo) // 48)
        perfil_xz = perfil_xz_crudo[::paso_xz]
        if perfil_xz[-1] != perfil_xz_crudo[-1]:
            perfil_xz.append(perfil_xz_crudo[-1])
    else:
        perfil_xz = perfil_xz_crudo

    objetos_geom = [
        {
            "idx": oi,
            "id": nombre_obj_por_idx.get(oi, f"pieza_{oi}"),
            "x_min": round(bo[0], 2),
            "x_max": round(bo[1], 2),
            "y_min": round(bo[2], 2),
            "y_max": round(bo[3], 2),
            "z_min": round(bo[4], 2),
            "z_max": round(bo[5], 2),
        }
        for oi, bo in sorted(bounds_obj.items())
    ]
    huella_capa1 = None
    if c1_bounds is not None:
        ax_mm = round(max(0.0, c1_bounds[1] - c1_bounds[0]), 2)
        ay_mm = round(max(0.0, c1_bounds[3] - c1_bounds[2]), 2)
        huella_capa1 = {
            "x_min": round(c1_bounds[0], 2),
            "x_max": round(c1_bounds[1], 2),
            "y_min": round(c1_bounds[2], 2),
            "y_max": round(c1_bounds[3], 2),
            "ancho_x_mm": ax_mm,
            "ancho_y_mm": ay_mm,
            "largo_extrusion_mm": round(c1_largo_extr_mm, 1),
            "tramos": c1_tramos_muestra,
        }
    huella_por_objeto = [
        {
            "idx": oi,
            "id": nombre_obj_por_idx.get(oi, f"pieza_{oi}"),
            "ancho_x_mm": round(max(0.0, b1[1] - b1[0]), 2),
            "ancho_y_mm": round(max(0.0, b1[3] - b1[2]), 2),
            "z_max_mm": round(bounds_obj[oi][5], 2) if oi in bounds_obj else None,
        }
        for oi, b1 in sorted(c1_bounds_por_obj.items())
    ]
    geometria_gcode = {
        "disponible": bool(objetos_geom or perfil_xz),
        "objetos": objetos_geom,
        "perfil_xz": perfil_xz,
        "huella_capa1": huella_capa1,
        "huella_por_objeto": huella_por_objeto,
    }

    return {
        "meta": meta,
        "prueba_calibracion": prueba,
        "formato_no_compatible": formato_no_compatible,
        "total_capas_gcode": capa_num,
        "total_objetos_gcode": total_objetos,
        "arcos_detectados": arcos_detectados,
        "z_max_mm": round(max(z_por_capa.values()), 2) if z_por_capa else None,
        "duracion_planeada_s": duracion_plan_s,
        "tiempo_extrusion_total_s": round(tiempo_extr_total_s, 2),
        "flujo_histograma_s": flujo_histograma_s,
        "flujo_histograma_bin_mm3s": HIST_FLUJO_BIN_MM3S,
        "flujo_max_por_slot_observado": flujo_por_slot_resumen,
        "geometria_gcode": geometria_gcode,
        "boquilla_capa1_gcode_c": temp_boq_por_capa.get(1) or meta.get("boquilla_temp_capa1_c"),
        "boquilla_cuerpo_gcode_c": temp_boq_por_capa.get(2) or temp_boq_por_capa.get(3) or meta.get("boquilla_temp_c"),
        "flujo_pico_p98_mm3s": flujo_pico_p98,
        "flujo_pico_max_mm3s": flujo_pico_max,
        "capas_plan": capas_plan,
    }


def analizar_gcode_orca(ruta: str | Path) -> dict[str, Any]:
    """Analiza un G-code de OrcaSlicer en disco y devuelve metadatos, prueba detectada, traslados y plan físico."""
    p = Path(ruta)
    with p.open("rb") as fh_chk:
        cab = fh_chk.read(4096)
    es_gz = cab[:2] == b"\x1f\x8b" or p.name.lower().endswith(".gz")
    if p.name.lower().endswith(".bgcode") or (not es_gz and (cab[:4] == b"GCDE" or b"\x00" in cab)):
        sha16 = hashlib.sha256(cab).hexdigest()[:16]
        meta_bin = leer_metadatos_lineas([], nombre=p.name, tamano_bytes=p.stat().st_size, sha256_16=sha16)
        res_bin = _analizar_plan_desde_lineas([], meta_bin, {"reconocida": False}, largos_bytes=[])
        res_bin["formato_no_compatible"] = True
        res_bin["traslados"] = {
            "secuencia": None,
            "traslados_riesgosos": [],
            "peor_holgura_mm": None,
            "z_hop_adicional_mm": None,
            "estado": "NO_EVALUABLE",
        }
        return res_bin
    meta = leer_metadatos_gcode(ruta)
    prueba = orca_pruebas.reconocer_archivo(str(ruta))
    pares = iter_lineas_y_bytes_gcode(ruta, max_bytes=MAX_GCODE_UNCOMPRESSED_BYTES)
    lineas_gen: list[str] = []
    largos_gen: list[int] = []
    for txt, n_b in pares:
        lineas_gen.append(txt)
        largos_gen.append(n_b)
    res = _analizar_plan_desde_lineas(lineas_gen, meta, prueba, largos_bytes=largos_gen)
    sec_decl = meta.get("secuencia_impresion")
    if sec_decl == "by layer":
        res["traslados"] = {
            "secuencia": "by layer",
            "traslados_riesgosos": [],
            "peor_holgura_mm": None,
            "z_hop_adicional_mm": None,
            "estado": "SIN_RIESGO",
        }
    else:
        res["traslados"] = revisar_traslados_por_objeto(lineas_gen)
    return res


def analizar_gcode_orca_bytes(datos: bytes, nombre: str = "subido.gcode") -> dict[str, Any]:
    """Analiza un G-code o `.gcode.gz` directamente en memoria (sin escribir en disco) con tope de expansión."""
    crudo = (
        descomprimir_gzip_limitado(datos, MAX_GCODE_UNCOMPRESSED_BYTES, etiqueta="G-code")
        if (datos[:2] == b"\x1f\x8b" or nombre.lower().endswith(".gz"))
        else datos
    )
    if len(crudo) > MAX_GCODE_UNCOMPRESSED_BYTES:
        max_mb = MAX_GCODE_UNCOMPRESSED_BYTES / (1024 * 1024)
        raise ErrorTamanoArchivo(f"G-code supera el límite de {max_mb:.0f} MB.")
    sha16 = hashlib.sha256(crudo).hexdigest()[:16]
    es_binario = crudo[:4] == b"GCDE" or b"\x00" in crudo[:4096] or nombre.lower().endswith(".bgcode")
    if es_binario:
        meta_bin = leer_metadatos_lineas([], nombre=nombre, tamano_bytes=len(datos), sha256_16=sha16)
        res_bin = _analizar_plan_desde_lineas([], meta_bin, {"reconocida": False}, largos_bytes=[])
        res_bin["formato_no_compatible"] = True
        res_bin["traslados"] = {
            "secuencia": None,
            "traslados_riesgosos": [],
            "peor_holgura_mm": None,
            "z_hop_adicional_mm": None,
            "estado": "NO_EVALUABLE",
        }
        return res_bin
    raw_lines = crudo.splitlines(keepends=True)
    for rb in raw_lines:
        if len(rb) > MAX_LINEA_BYTES:
            raise ErrorTamanoArchivo(f"Línea de G-code supera el límite de {MAX_LINEA_BYTES // 1024} KiB.")
    lineas = [rb.decode("utf-8", errors="replace") for rb in raw_lines]
    largos = [len(rb) for rb in raw_lines]
    meta = leer_metadatos_lineas(lineas, nombre=nombre, tamano_bytes=len(datos), sha256_16=sha16)
    prueba = orca_pruebas.reconocer(lineas)
    res = _analizar_plan_desde_lineas(lineas, meta, prueba, largos_bytes=largos)
    sec_decl = meta.get("secuencia_impresion")
    if sec_decl == "by layer":
        res["traslados"] = {
            "secuencia": "by layer",
            "traslados_riesgosos": [],
            "peor_holgura_mm": None,
            "z_hop_adicional_mm": None,
            "estado": "SIN_RIESGO",
        }
    else:
        res["traslados"] = revisar_traslados_por_objeto(lineas)
    return res
