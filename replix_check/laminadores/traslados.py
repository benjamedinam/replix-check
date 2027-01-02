"""Detector puro de traslados bajos entre piezas en archivos G-code («by object»).

Recorre el archivo en una sola pasada, arma un mapa de alturas por celdas de 2 mm
con lo extruido y detecta si algún traslado entre piezas cruza a menos de 1.0 mm
sobre una pieza ya terminada (misma clase de choque reportada en OrcaSlicer #17990).

100 % biblioteca estándar, sólo lectura, sin red ni disco.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable
from typing import Any

from replix_check.laminadores.base import (
    es_marcador_cambio_capa,
    extraer_z_marcador,
    resolver_ij_desde_r,
)

_RE_CMD_MOV_TR = re.compile(r"^G0*([0-3])(?=\s|[XYZEFIJR]|$)(.*)$", re.IGNORECASE)
_RE_CMD_G92_TR = re.compile(r"^G0*92(?=\s|[XYZE]|$)(.*)$", re.IGNORECASE)
_RE_PARAM_TR = re.compile(r"([XYZEFIJR])(-?\d*\.?\d+)", re.IGNORECASE)

TAM_CELDA_MM: float = 2.0
MARGEN_BORDE_CELDA_MM: float = 0.25
RADIO_INTERFERENCIA_MM: float = 0.50
MAX_SEGMENTOS_MAPA: int = 250_000
UMBRAL_HOLGURA_MM: float = 1.0
UMBRAL_BAJADA_Z_PIEZA_MM: float = 0.15
VENTANA_CAMBIO_COLOR_LINEAS: int = 30
PASO_MUESTREO_TRASLADO_MM: float = 0.5
PASO_MUESTREO_EXTRUSION_MM: float = 1.5
RADIO_DESPEGUE_MM: float = 5.0
PASO_MAX_DESPEGUE_MM: float = 2.0

ESTADO_SIN_RIESGO = "SIN_RIESGO"
ESTADO_RIESGO = "RIESGO"
ESTADO_NO_EVALUABLE = "NO_EVALUABLE"

SECUENCIA_POR_OBJETO = "by object"
SECUENCIA_POR_CAPA = "by layer"


def _normalizar_secuencia(valor: str) -> str | None:
    v = valor.strip().lower()
    if v in ("by object", "by_object"):
        return SECUENCIA_POR_OBJETO
    if v in ("by layer", "by_layer"):
        return SECUENCIA_POR_CAPA
    return None


def _extraer_nombre_objeto_comentario(linea: str) -> str | None:
    baja = linea.lower()
    for prefijo in ("; start printing object", "; printing object"):
        if baja.startswith(prefijo):
            resto = linea[len(prefijo):].strip()
            if resto.startswith(":"):
                resto = resto[1:].strip()
            if resto.lower().startswith("id:"):
                resto = resto[3:].strip()
            return resto or None
    return None


def _extraer_nombre_exclude_object(codigo: str) -> str | None:
    for tok in codigo.split()[1:]:
        if tok.upper().startswith("NAME="):
            nombre = tok[5:].strip().strip('"').strip("'")
            return nombre or None
    return None


def _celdas_supercover(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    tam: float = TAM_CELDA_MM,
) -> list[tuple[int, int]]:
    """Devuelve todas las celdas de la rejilla tocadas por el segmento (supercover 2D exacto)."""
    ix0 = int(math.floor(x0 / tam))
    iy0 = int(math.floor(y0 / tam))
    ix1 = int(math.floor(x1 / tam))
    iy1 = int(math.floor(y1 / tam))
    if ix0 == ix1 and iy0 == iy1:
        return [(ix0, iy0)]

    celdas: list[tuple[int, int]] = [(ix0, iy0)]
    dx = x1 - x0
    dy = y1 - y0
    step_x = 1 if dx > 0 else (-1 if dx < 0 else 0)
    step_y = 1 if dy > 0 else (-1 if dy < 0 else 0)

    if step_x != 0:
        borde_x = (ix0 + (1 if step_x > 0 else 0)) * tam
        t_max_x = (borde_x - x0) / dx
        t_delta_x = abs(tam / dx)
    else:
        t_max_x = float("inf")
        t_delta_x = float("inf")

    if step_y != 0:
        borde_y = (iy0 + (1 if step_y > 0 else 0)) * tam
        t_max_y = (borde_y - y0) / dy
        t_delta_y = abs(tam / dy)
    else:
        t_max_y = float("inf")
        t_delta_y = float("inf")

    ix, iy = ix0, iy0
    max_iter = abs(ix1 - ix0) + abs(iy1 - iy0) + 4
    for _ in range(max_iter):
        if ix == ix1 and iy == iy1:
            break
        if abs(t_max_x - t_max_y) <= 1e-12:
            # Cruce exacto por esquina: incluir ambas celdas ortogonales adyacentes (supercover)
            if ix != ix1:
                celdas.append((ix + step_x, iy))
            if iy != iy1:
                celdas.append((ix, iy + step_y))
            if ix != ix1:
                ix += step_x
                t_max_x += t_delta_x
            if iy != iy1:
                iy += step_y
                t_max_y += t_delta_y
            celdas.append((ix, iy))
        elif t_max_x < t_max_y:
            if ix == ix1:
                iy += step_y
                t_max_y += t_delta_y
            else:
                ix += step_x
                t_max_x += t_delta_x
            celdas.append((ix, iy))
        else:
            if iy == iy1:
                ix += step_x
                t_max_x += t_delta_x
            else:
                iy += step_y
                t_max_y += t_delta_y
            celdas.append((ix, iy))
    if (ix1, iy1) != celdas[-1]:
        celdas.append((ix1, iy1))
    return celdas


def _registrar_segmento_en_mapa(
    segmentos: list[tuple[float, float, float, float, float, str]],
    indice_celdas: dict[tuple[int, int], list[int]],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    z: float,
    pieza_id: str,
) -> bool:
    """Registra un segmento 2D extruido en el índice espacial de celdas (supercover); False si alcanza el tope."""
    if len(segmentos) >= MAX_SEGMENTOS_MAPA:
        return False
    idx = len(segmentos)
    segmentos.append((x0, y0, x1, y1, z, pieza_id))
    celdas_vistas: set[tuple[int, int]] = set()
    for clave in _celdas_supercover(x0, y0, x1, y1, TAM_CELDA_MM):
        if clave not in celdas_vistas:
            celdas_vistas.add(clave)
            indice_celdas.setdefault(clave, []).append(idx)
    return True


def _dist_punto_a_seg_2d(
    px: float,
    py: float,
    sx0: float,
    sy0: float,
    sx1: float,
    sy1: float,
) -> tuple[float, float]:
    vx = sx1 - sx0
    vy = sy1 - sy0
    l2 = vx * vx + vy * vy
    if l2 <= 1e-12:
        return math.hypot(px - sx0, py - sy0), 0.0
    t = ((px - sx0) * vx + (py - sy0) * vy) / l2
    t = max(0.0, min(1.0, t))
    proj_x = sx0 + t * vx
    proj_y = sy0 + t * vy
    return math.hypot(px - proj_x, py - proj_y), t


def _intervalo_lineal_en_rango(
    coef: float,
    const: float,
    lo: float,
    hi: float,
) -> tuple[float, float] | None:
    """Devuelve el subintervalo de `t` en `[0, 1]` que cumple `lo <= coef*t + const <= hi`."""
    eps = 1e-12
    if abs(coef) <= eps:
        return (0.0, 1.0) if (lo - eps <= const <= hi + eps) else None
    t0 = (lo - const) / coef
    t1 = (hi - const) / coef
    if t0 > t1:
        t0, t1 = t1, t0
    a = max(0.0, t0)
    b = min(1.0, t1)
    return (a, b) if a <= b + eps else None


def _intervalo_en_circulo(
    ax0: float,
    ay0: float,
    vx: float,
    vy: float,
    cx: float,
    cy: float,
    r2: float,
) -> tuple[float, float] | None:
    """Devuelve el subintervalo de `t` en `[0, 1]` donde `||A(t) - C||^2 <= r2`."""
    dx = ax0 - cx
    dy = ay0 - cy
    a = vx * vx + vy * vy
    c = dx * dx + dy * dy - r2
    if a <= 1e-12:
        return (0.0, 1.0) if c <= 1e-12 else None
    b = 2.0 * (dx * vx + dy * vy)
    disc = b * b - 4.0 * a * c
    if disc < -1e-12:
        return None
    sq = math.sqrt(max(0.0, disc))
    inv = 0.5 / a
    t0 = max(0.0, (-b - sq) * inv)
    t1 = min(1.0, (-b + sq) * inv)
    return (t0, t1) if t0 <= t1 + 1e-12 else None


def _min_holgura_seg_a_seg(
    ax0: float,
    ay0: float,
    az0: float,
    ax1: float,
    ay1: float,
    az1: float,
    bx0: float,
    by0: float,
    bx1: float,
    by1: float,
    z_ext: float,
    radio: float,
) -> float | None:
    """Devuelve la peor holgura Z minimizada sobre TODO el intervalo XY donde A(t) entra a <= `radio` de B."""
    if max(ax0, ax1) + radio < min(bx0, bx1) or min(ax0, ax1) - radio > max(bx0, bx1):
        return None
    if max(ay0, ay1) + radio < min(by0, by1) or min(ay0, ay1) - radio > max(by0, by1):
        return None

    vx = ax1 - ax0
    vy = ay1 - ay0
    wx = bx1 - bx0
    wy = by1 - by0
    r2 = radio * radio

    t_min: float | None = None
    t_max: float | None = None

    def _acum(iv: tuple[float, float] | None) -> None:
        nonlocal t_min, t_max
        if iv is None:
            return
        a, b = max(0.0, iv[0]), min(1.0, iv[1])
        if a > b + 1e-12:
            return
        if t_min is None or a < t_min:
            t_min = a
        if t_max is None or b > t_max:
            t_max = b

    # 1) Tapas circulares en extremos B0 y B1
    _acum(_intervalo_en_circulo(ax0, ay0, vx, vy, bx0, by0, r2))
    _acum(_intervalo_en_circulo(ax0, ay0, vx, vy, bx1, by1, r2))

    # 2) Banda rectangular exacta a lo largo de B0 -> B1 (cápsula completa)
    l2 = wx * wx + wy * wy
    if l2 > 1e-12:
        l_b = math.sqrt(l2)
        dx0 = ax0 - bx0
        dy0 = ay0 - by0
        # Proyección longitudinal: 0 <= (A(t)-B0)·w <= |w|^2
        iv_long = _intervalo_lineal_en_rango(vx * wx + vy * wy, dx0 * wx + dy0 * wy, 0.0, l2)
        if iv_long is not None:
            # Distancia perpendicular: -radio*|w| <= (A(t)-B0) x w <= +radio*|w|
            banda = radio * l_b
            iv_perp = _intervalo_lineal_en_rango(vx * wy - vy * wx, dx0 * wy - dy0 * wx, -banda, banda)
            if iv_perp is not None:
                a = max(iv_long[0], iv_perp[0])
                b = min(iv_long[1], iv_perp[1])
                if a <= b + 1e-12:
                    _acum((a, b))

    if t_min is None or t_max is None:
        return None
    # z(t) es lineal en t -> su mínimo en [t_min, t_max] siempre ocurre en uno de los dos extremos
    z_a = az0 + (az1 - az0) * t_min
    z_b = az0 + (az1 - az0) * t_max
    return min(z_a, z_b) - z_ext


_resolver_ij_desde_r = resolver_ij_desde_r


def _registrar_arco_en_mapa(
    segmentos: list[tuple[float, float, float, float, float, str]],
    indice_celdas: dict[tuple[int, int], list[int]],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    i_off: float,
    j_off: float,
    horario: bool,
    z: float,
    pieza_id: str,
) -> bool:
    cx = x0 + i_off
    cy = y0 + j_off
    r = math.hypot(i_off, j_off)
    if r <= 1e-6:
        return _registrar_segmento_en_mapa(segmentos, indice_celdas, x0, y0, x1, y1, z, pieza_id)
    a0 = math.atan2(y0 - cy, x0 - cx)
    a1 = math.atan2(y1 - cy, x1 - cx)
    if horario:
        barrido = a0 - a1
        if barrido <= 1e-6:
            barrido += 2.0 * math.pi
        signo = -1.0
    else:
        barrido = a1 - a0
        if barrido <= 1e-6:
            barrido += 2.0 * math.pi
        signo = 1.0
    largo = r * barrido
    pasos = max(8, min(256, int(math.ceil(largo / (TAM_CELDA_MM * 0.5)))))
    px_prev, py_prev = x0, y0
    for k in range(1, pasos + 1):
        ang = a0 + signo * barrido * (k / pasos)
        px = cx + r * math.cos(ang)
        py = cy + r * math.sin(ang)
        if not _registrar_segmento_en_mapa(segmentos, indice_celdas, px_prev, py_prev, px, py, z, pieza_id):
            return False
        px_prev, py_prev = px, py
    return True


def _evaluar_traslados_entre_piezas(
    traslados_pendientes: list[
        tuple[int, int, float, float, float, float, float, float, float | None, bool, tuple[float, float, bool] | None]
    ],
    segmentos: list[tuple[float, float, float, float, float, str]],
    indice_celdas: dict[tuple[int, int], list[int]],
    pos_ultima_extrusion: tuple[float, float] | None,
    salida: list[dict[str, Any]],
    pieza_ignorar: str | None = None,
    permitir_penetracion_propia: bool = False,
) -> None:
    if not traslados_pendientes or not indice_celdas:
        return
    ux = pos_ultima_extrusion[0] if pos_ultima_extrusion is not None else None
    uy = pos_ultima_extrusion[1] if pos_ultima_extrusion is not None else None
    margen_busq = max(MARGEN_BORDE_CELDA_MM, RADIO_INTERFERENCIA_MM)

    for (linea, capa, x0, y0, z0, x1, y1, z1, vel_f, cambio_color, arco) in traslados_pendientes:
        dx = x1 - x0
        dy = y1 - y0
        dist_xy = math.hypot(dx, dy)
        es_descenso_vertical = arco is None and dist_xy <= 1e-6 and (z1 < z0 - 1e-6)
        if arco is None and dist_xy <= 1e-6 and not es_descenso_vertical:
            continue
        if (
            arco is None
            and ux is not None
            and uy is not None
            and z1 > z0
            and dist_xy <= PASO_MAX_DESPEGUE_MM
            and math.hypot(x1 - ux, y1 - uy) <= RADIO_DESPEGUE_MM
        ):
            continue

        dz = z1 - z0
        tramos_viaje: list[tuple[float, float, float, float, float, float]] = []
        if arco is not None:
            i_off, j_off, horario = arco
            cx = x0 + i_off
            cy = y0 + j_off
            r = math.hypot(i_off, j_off)
            if r > 1e-6:
                a0 = math.atan2(y0 - cy, x0 - cx)
                a1 = math.atan2(y1 - cy, x1 - cx)
                if horario:
                    barrido = a0 - a1
                    if barrido <= 1e-6:
                        barrido += 2.0 * math.pi
                    signo = -1.0
                else:
                    barrido = a1 - a0
                    if barrido <= 1e-6:
                        barrido += 2.0 * math.pi
                    signo = 1.0
                largo = r * barrido
                pasos = max(8, min(512, int(math.ceil(largo / PASO_MUESTREO_TRASLADO_MM))))
                inv = 1.0 / pasos
                px_prev, py_prev, pz_prev = x0, y0, z0
                for i in range(1, pasos + 1):
                    t = i * inv
                    ang = a0 + signo * barrido * t
                    px = cx + r * math.cos(ang)
                    py = cy + r * math.sin(ang)
                    pz = z0 + dz * t
                    tramos_viaje.append((px_prev, py_prev, pz_prev, px, py, pz))
                    px_prev, py_prev, pz_prev = px, py, pz
        if not tramos_viaje:
            if dist_xy <= 1e-6 and not es_descenso_vertical:
                continue
            tramos_viaje.append((x0, y0, z0, x1, y1, z1))

        peor_holgura: float | None = None
        pieza_peor: str | None = None
        z_pieza_peor: float | None = None

        for (ax0, ay0, az0, ax1, ay1, az1) in tramos_viaje:
            seg_dx = ax1 - ax0
            seg_dy = ay1 - ay0
            seg_len = math.hypot(seg_dx, seg_dy)
            n_pasos = max(1, int(math.ceil(seg_len / PASO_MUESTREO_TRASLADO_MM)))
            candidatos_idx: set[int] = set()
            inv_n = 1.0 / n_pasos
            for k in range(n_pasos + 1):
                tk = k * inv_n
                px = ax0 + seg_dx * tk
                py = ay0 + seg_dy * tk
                cx0 = int(math.floor((px - margen_busq) / TAM_CELDA_MM))
                cx1 = int(math.floor((px + margen_busq) / TAM_CELDA_MM))
                cy0 = int(math.floor((py - margen_busq) / TAM_CELDA_MM))
                cy1 = int(math.floor((py + margen_busq) / TAM_CELDA_MM))
                for cx_idx in (cx0,) if cx0 == cx1 else range(cx0, cx1 + 1):
                    for cy_idx in (cy0,) if cy0 == cy1 else range(cy0, cy1 + 1):
                        lista_idx = indice_celdas.get((cx_idx, cy_idx))
                        if lista_idx:
                            candidatos_idx.update(lista_idx)

            for s_idx in candidatos_idx:
                bx0, by0, bx1, by1, z_ext, pieza_celda = segmentos[s_idx]
                holgura = _min_holgura_seg_a_seg(
                    ax0, ay0, az0, ax1, ay1, az1,
                    bx0, by0, bx1, by1, z_ext,
                    RADIO_INTERFERENCIA_MM,
                )
                if holgura is None:
                    continue
                if pieza_ignorar is not None and pieza_celda == pieza_ignorar:
                    if not (permitir_penetracion_propia and holgura < -0.05):
                        continue
                if holgura < UMBRAL_HOLGURA_MM:
                    if peor_holgura is None or holgura < peor_holgura:
                        peor_holgura = holgura
                        pieza_peor = pieza_celda
                        z_pieza_peor = z_ext

        if peor_holgura is not None:
            salida.append({
                "linea": linea,
                "capa": capa,
                "holgura_mm": round(peor_holgura, 3),
                "velocidad_f": vel_f,
                "pieza_sobre": pieza_peor,
                "z_pieza_sobre": round(z_pieza_peor, 3) if z_pieza_peor is not None else None,
                "cambio_color": cambio_color,
                "x0": round(x0, 2),
                "y0": round(y0, 2),
                "z0": round(z0, 3),
                "x1": round(x1, 2),
                "y1": round(y1, 2),
                "z1": round(z1, 3),
            })


def revisar_traslados_por_objeto(lineas: Iterable[str]) -> dict[str, Any]:
    """Analiza un G-code secuencial («by object») con verificación geométrica segmento-a-segmento."""
    secuencia: str | None = None
    segmentos_extr: list[tuple[float, float, float, float, float, str]] = []
    indice_celdas: dict[tuple[int, int], list[int]] = {}
    cobertura_parcial = False
    traslados_riesgosos: list[dict[str, Any]] = []
    traslados_pendientes: list[
        tuple[int, int, float, float, float, float, float, float, float | None, bool, tuple[float, float, bool] | None]
    ] = []

    x_actual = y_actual = z_actual = e_actual = 0.0
    # R02: mantener desplazamiento físico de cama para que G92 no oculte interferencias reales
    offset_x = offset_y = offset_z = 0.0
    f_actual: float | None = None
    tiene_xy = False
    absoluto_xyz = True
    e_relativo = True

    vio_capas = False
    capa_actual = 0
    en_wipe = False

    usa_marcas_objeto = False
    indice_pieza_z = 1
    pieza_actual = "pieza_1"
    piezas_vistas: set[str] = set()
    orden_piezas: list[str] = []
    geom_por_pieza: dict[str, list[float]] = {}  # pieza -> [x_min, x_max, y_min, y_max, z_min, z_max]
    piezas_terminadas_secuencial: set[str] = set()
    z_max_por_pieza_viva: dict[str, float] = {}
    z_max_pieza_actual: float | None = None
    pieza_origen: str | None = None
    pos_ultima_extrusion: tuple[float, float] | None = None
    ultima_linea_cambio_color: int | None = None

    for num_linea, linea_raw in enumerate(lineas, start=1):
        linea = linea_raw.strip() if isinstance(linea_raw, str) else ""
        if not linea:
            continue

        if linea[0] == ";":
            if es_marcador_cambio_capa(linea):
                vio_capas = True
                capa_actual += 1
                continue
            if linea.startswith(";LAYER:"):
                partes_capa = linea[7:].strip().split(None, 1)
                if partes_capa:
                    try:
                        n_capa = int(partes_capa[0])
                        capa_actual = n_capa
                        if n_capa >= 1:
                            vio_capas = True
                    except ValueError:
                        pass
                continue
            z_capa = extraer_z_marcador(linea)
            if z_capa is not None:
                if (
                    not usa_marcas_objeto
                    and z_max_pieza_actual is not None
                    and (round(z_max_pieza_actual * 1000) - round(z_capa * 1000)) >= round(UMBRAL_BAJADA_Z_PIEZA_MM * 1000)
                ):
                    indice_pieza_z += 1
                    pieza_actual = f"pieza_{indice_pieza_z}"
                    z_max_pieza_actual = z_capa
                continue
            if linea.startswith(";WIPE_START"):
                en_wipe = True
                continue
            if linea.startswith(";WIPE_END"):
                en_wipe = False
                continue
            if "print_sequence" in linea:
                pos_eq = linea.find("=")
                if pos_eq < 0:
                    pos_eq = linea.find(":")
                if pos_eq >= 0:
                    sec = _normalizar_secuencia(linea[pos_eq + 1:])
                    if sec is not None:
                        secuencia = sec
                        if secuencia == SECUENCIA_POR_CAPA:
                            segmentos_extr.clear()
                            indice_celdas.clear()
                            traslados_pendientes.clear()
                            traslados_riesgosos.clear()
                continue
            if "printing object" in linea.lower():
                nombre_obj = _extraer_nombre_objeto_comentario(linea)
                if nombre_obj:
                    usa_marcas_objeto = True
                    pieza_actual = nombre_obj
                    z_max_pieza_actual = None
                continue
            continue

        if secuencia == SECUENCIA_POR_CAPA:
            continue

        pos_com = linea.find(";")
        codigo = linea[:pos_com].strip() if pos_com >= 0 else linea
        if not codigo or codigo[0] not in ("G", "g", "M", "m", "T", "t", "E", "e"):
            continue

        tokens = codigo.split()
        cmd = tokens[0].upper()

        if cmd == "EXCLUDE_OBJECT_START":
            nombre_obj = _extraer_nombre_exclude_object(codigo)
            if nombre_obj:
                usa_marcas_objeto = True
                pieza_actual = nombre_obj
                z_max_pieza_actual = None
            continue
        if cmd == "M6211" or (len(cmd) >= 2 and cmd[0] == "T" and cmd[1:].isdigit()):
            ultima_linea_cambio_color = num_linea
            continue
        if cmd in ("G90", "G090"):
            absoluto_xyz = True
            continue
        if cmd in ("G91", "G091"):
            absoluto_xyz = False
            continue
        if cmd in ("M82", "M082"):
            e_relativo = False
            continue
        if cmd in ("M83", "M083"):
            e_relativo = True
            continue
        m_g92 = _RE_CMD_G92_TR.match(codigo)
        if m_g92:
            for letra_raw, val_s in _RE_PARAM_TR.findall(m_g92.group(1)):
                letra = letra_raw.upper()
                try:
                    val = float(val_s)
                except ValueError:
                    continue
                if letra == "E":
                    e_actual = val
                elif letra == "X":
                    phys_x = x_actual + offset_x
                    offset_x = phys_x - val
                    x_actual = val
                elif letra == "Y":
                    phys_y = y_actual + offset_y
                    offset_y = phys_y - val
                    y_actual = val
                elif letra == "Z":
                    phys_z = z_actual + offset_z
                    offset_z = phys_z - val
                    z_actual = val
            continue
        m_mov = _RE_CMD_MOV_TR.match(codigo)
        if not m_mov:
            continue
        mov_code = m_mov.group(1)
        cmd = f"G{mov_code}"
        args_mov = m_mov.group(2)

        x_nuevo, y_nuevo, z_nuevo = x_actual, y_actual, z_actual
        i_off: float | None = None
        j_off: float | None = None
        r_arco: float | None = None
        e_valor: float | None = None
        cambio_xy = False

        for letra_raw, val_s in _RE_PARAM_TR.findall(args_mov):
            letra = letra_raw.upper()
            try:
                val = float(val_s)
            except ValueError:
                continue
            if letra == "X":
                x_nuevo = val if absoluto_xyz else (x_actual + val)
                cambio_xy = True
            elif letra == "Y":
                y_nuevo = val if absoluto_xyz else (y_actual + val)
                cambio_xy = True
            elif letra == "Z":
                z_nuevo = val if absoluto_xyz else (z_actual + val)
            elif letra == "I":
                i_off = val
            elif letra == "J":
                j_off = val
            elif letra == "R":
                r_arco = val
            elif letra == "E":
                e_valor = val
            elif letra == "F":
                f_actual = val

        px_act = x_actual + offset_x
        py_act = y_actual + offset_y
        pz_act = z_actual + offset_z
        px_nue = x_nuevo + offset_x
        py_nue = y_nuevo + offset_y
        pz_nue = z_nuevo + offset_z

        if cmd in ("G2", "G3") and i_off is None and j_off is None and r_arco is not None and tiene_xy:
            ij_res = resolver_ij_desde_r(px_act, py_act, px_nue, py_nue, r_arco, cmd == "G2")
            if ij_res is not None:
                i_off, j_off = ij_res

        es_extrusion = False
        if e_valor is not None:
            if e_relativo:
                if e_valor > 0.0:
                    es_extrusion = True
                e_actual += e_valor
            else:
                if e_valor > e_actual + 1e-9:
                    es_extrusion = True
                e_actual = e_valor

        if es_extrusion:
            es_arco = cmd in ("G2", "G3") and (i_off is not None or j_off is not None)
            if vio_capas and (cambio_xy or es_arco):
                umbral_um = round(UMBRAL_BAJADA_Z_PIEZA_MM * 1000)
                if (
                    not usa_marcas_objeto
                    and z_max_pieza_actual is not None
                    and (round(z_max_pieza_actual * 1000) - round(pz_nue * 1000)) >= umbral_um
                ):
                    indice_pieza_z += 1
                    pieza_actual = f"pieza_{indice_pieza_z}"
                    z_max_pieza_actual = pz_nue
                if pieza_origen is not None and pieza_actual != pieza_origen:
                    if (round(z_max_por_pieza_viva.get(pieza_origen, 0.0) * 1000) - round(pz_nue * 1000)) >= umbral_um:
                        piezas_terminadas_secuencial.add(pieza_origen)
                    _evaluar_traslados_entre_piezas(
                        traslados_pendientes, segmentos_extr, indice_celdas, pos_ultima_extrusion, traslados_riesgosos
                    )
                elif len(piezas_vistas) >= 2 and traslados_pendientes:
                    _evaluar_traslados_entre_piezas(
                        traslados_pendientes,
                        segmentos_extr,
                        indice_celdas,
                        pos_ultima_extrusion,
                        traslados_riesgosos,
                        pieza_ignorar=pieza_actual,
                    )
                traslados_pendientes.clear()
                x_ini = px_act if tiene_xy else px_nue
                y_ini = py_act if tiene_xy else py_nue
                if es_arco:
                    if not _registrar_arco_en_mapa(
                        segmentos_extr,
                        indice_celdas,
                        x_ini,
                        y_ini,
                        px_nue,
                        py_nue,
                        i_off or 0.0,
                        j_off or 0.0,
                        cmd == "G2",
                        pz_nue,
                        pieza_actual,
                    ):
                        cobertura_parcial = True
                else:
                    if not _registrar_segmento_en_mapa(
                        segmentos_extr, indice_celdas, x_ini, y_ini, px_nue, py_nue, pz_nue, pieza_actual
                    ):
                        cobertura_parcial = True
                if z_max_pieza_actual is None or pz_nue > z_max_pieza_actual:
                    z_max_pieza_actual = pz_nue
                if pz_nue > z_max_por_pieza_viva.get(pieza_actual, -1e9):
                    z_max_por_pieza_viva[pieza_actual] = pz_nue
                gx_min, gx_max = min(x_ini, px_nue), max(x_ini, px_nue)
                gy_min, gy_max = min(y_ini, py_nue), max(y_ini, py_nue)
                if es_arco and (i_off is not None or j_off is not None):
                    iv_a, jv_a = i_off or 0.0, j_off or 0.0
                    r_a = math.hypot(iv_a, jv_a)
                    if r_a > 1e-6:
                        cx_a, cy_a = x_ini + iv_a, y_ini + jv_a
                        if math.hypot(px_nue - x_ini, py_nue - y_ini) <= 1e-4:
                            gx_min, gx_max = cx_a - r_a, cx_a + r_a
                            gy_min, gy_max = cy_a - r_a, cy_a + r_a
                        else:
                            a0_a = math.atan2(y_ini - cy_a, x_ini - cx_a)
                            a1_a = math.atan2(py_nue - cy_a, px_nue - cx_a)
                            two_pi = 2.0 * math.pi
                            hor_a = cmd == "G2"
                            bar_a = ((a0_a - a1_a) if hor_a else (a1_a - a0_a)) % two_pi
                            if bar_a <= 1e-6:
                                bar_a = two_pi
                            for ang_a in (0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi):
                                d_a = ((a0_a - ang_a) if hor_a else (ang_a - a0_a)) % two_pi
                                if d_a <= bar_a + 1e-6:
                                    px_a = cx_a + r_a * math.cos(ang_a)
                                    py_a = cy_a + r_a * math.sin(ang_a)
                                    gx_min, gx_max = min(gx_min, px_a), max(gx_max, px_a)
                                    gy_min, gy_max = min(gy_min, py_a), max(gy_max, py_a)
                if pieza_actual not in geom_por_pieza:
                    orden_piezas.append(pieza_actual)
                    geom_por_pieza[pieza_actual] = [
                        gx_min, gx_max,
                        gy_min, gy_max,
                        pz_nue, pz_nue,
                    ]
                else:
                    gb = geom_por_pieza[pieza_actual]
                    gb[0] = min(gb[0], gx_min)
                    gb[1] = max(gb[1], gx_max)
                    gb[2] = min(gb[2], gy_min)
                    gb[3] = max(gb[3], gy_max)
                    gb[4] = min(gb[4], pz_nue)
                    gb[5] = max(gb[5], pz_nue)
                piezas_vistas.add(pieza_actual)
                pieza_origen = pieza_actual
                pos_ultima_extrusion = (px_nue, py_nue)
        else:
            es_arco_viaje = cmd in ("G2", "G3") and (i_off is not None or j_off is not None)
            es_bajada_z = pz_nue < (pz_act - 1e-6)
            if vio_capas and (cambio_xy or es_arco_viaje or es_bajada_z) and tiene_xy and not en_wipe and pieza_origen is not None:
                hubo_cambio_color = (
                    ultima_linea_cambio_color is not None
                    and (num_linea - ultima_linea_cambio_color) <= VENTANA_CAMBIO_COLOR_LINEAS
                )
                arco_info = (i_off or 0.0, j_off or 0.0, cmd == "G2") if es_arco_viaje else None
                traslados_pendientes.append((
                    num_linea, capa_actual, px_act, py_act, pz_act,
                    px_nue, py_nue, pz_nue, f_actual, hubo_cambio_color, arco_info,
                ))

        x_actual, y_actual, z_actual = x_nuevo, y_nuevo, z_nuevo
        if cambio_xy:
            tiene_xy = True

    if secuencia == SECUENCIA_POR_CAPA:
        return {"secuencia": SECUENCIA_POR_CAPA, "traslados_riesgosos": [], "peor_holgura_mm": None, "z_hop_adicional_mm": None, "estado": ESTADO_SIN_RIESGO}
    if not vio_capas:
        return {"secuencia": secuencia, "traslados_riesgosos": [], "peor_holgura_mm": None, "z_hop_adicional_mm": None, "estado": ESTADO_NO_EVALUABLE}
    if traslados_pendientes and piezas_vistas:
        _evaluar_traslados_entre_piezas(
            traslados_pendientes,
            segmentos_extr,
            indice_celdas,
            pos_ultima_extrusion,
            traslados_riesgosos,
            pieza_ignorar=pieza_actual,
            permitir_penetracion_propia=True,
        )
        traslados_pendientes.clear()
    geom_objetos = [
        {
            "id": pid,
            "idx": idx_p,
            "x_min": round(geom_por_pieza[pid][0], 2),
            "x_max": round(geom_por_pieza[pid][1], 2),
            "y_min": round(geom_por_pieza[pid][2], 2),
            "y_max": round(geom_por_pieza[pid][3], 2),
            "z_min": round(geom_por_pieza[pid][4], 2),
            "z_max": round(geom_por_pieza[pid][5], 2),
        }
        for idx_p, pid in enumerate(orden_piezas, start=1)
        if pid in geom_por_pieza
    ]
    if traslados_riesgosos and secuencia is None:
        # Sin print_sequence declarado (p. ej. PrusaSlicer por capa con ; printing object),
        # sólo conservar cruces contra piezas que realmente quedaron terminadas >= 1.0 mm arriba
        # al empezar otra pieza más abajo (evita falsos rojos holgura 0.00 en modo por capa).
        traslados_riesgosos = [
            tr for tr in traslados_riesgosos
            if tr.get("pieza_sobre") in piezas_terminadas_secuencial
        ]
    if traslados_riesgosos:
        traslados_riesgosos.sort(key=lambda t: (float(t.get("holgura_mm") or 0.0), int(t.get("linea") or 0)))
        peor = min(t["holgura_mm"] for t in traslados_riesgosos)
        z_hop_adic = round((abs(peor) + UMBRAL_HOLGURA_MM) if peor < 0.0 else (UMBRAL_HOLGURA_MM - peor), 2)
        return {
            "secuencia": secuencia,
            "traslados_riesgosos": traslados_riesgosos,
            "peor_holgura_mm": round(peor, 3),
            "z_hop_adicional_mm": z_hop_adic,
            "cobertura_parcial": cobertura_parcial,
            "geometria_objetos": geom_objetos,
            "estado": ESTADO_RIESGO,
        }
    return {
        "secuencia": secuencia,
        "traslados_riesgosos": [],
        "peor_holgura_mm": None,
        "z_hop_adicional_mm": None,
        "cobertura_parcial": cobertura_parcial,
        "geometria_objetos": geom_objetos,
        "estado": ESTADO_NO_EVALUABLE if (cobertura_parcial or secuencia is None) else ESTADO_SIN_RIESGO,
    }
