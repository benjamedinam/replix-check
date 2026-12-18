"""Detector puro de traslados bajos entre piezas en archivos G-code («by object»).

Recorre el archivo en una sola pasada, arma un mapa de alturas por celdas de 2 mm
con lo extruido y detecta si algún traslado entre piezas cruza a menos de 1.0 mm
sobre una pieza ya terminada (misma clase de choque reportada en OrcaSlicer #17990).

100 % biblioteca estándar, sólo lectura, sin red ni disco.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

TAM_CELDA_MM: float = 2.0
MARGEN_BORDE_CELDA_MM: float = 0.25
UMBRAL_HOLGURA_MM: float = 1.0
UMBRAL_BAJADA_Z_PIEZA_MM: float = 1.0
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


def _registrar_extrusion_en_mapa(
    mapa_celdas: dict[tuple[int, int], tuple[float, str]],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    z: float,
    pieza_id: str,
) -> None:
    dx = x1 - x0
    dy = y1 - y0
    if abs(dx) <= TAM_CELDA_MM and abs(dy) <= TAM_CELDA_MM:
        c0 = (int(math.floor(x0 / TAM_CELDA_MM)), int(math.floor(y0 / TAM_CELDA_MM)))
        prev = mapa_celdas.get(c0)
        if prev is None or z > prev[0]:
            mapa_celdas[c0] = (z, pieza_id)
        c1 = (int(math.floor(x1 / TAM_CELDA_MM)), int(math.floor(y1 / TAM_CELDA_MM)))
        if c1 != c0:
            prev1 = mapa_celdas.get(c1)
            if prev1 is None or z > prev1[0]:
                mapa_celdas[c1] = (z, pieza_id)
        return

    pasos = int(max(abs(dx), abs(dy)) / PASO_MUESTREO_EXTRUSION_MM) + 1
    inv = 1.0 / pasos
    for i in range(pasos + 1):
        t = i * inv
        clave = (
            int(math.floor((x0 + dx * t) / TAM_CELDA_MM)),
            int(math.floor((y0 + dy * t) / TAM_CELDA_MM)),
        )
        prev = mapa_celdas.get(clave)
        if prev is None or z > prev[0]:
            mapa_celdas[clave] = (z, pieza_id)


def _resolver_ij_desde_r(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    r_val: float,
    horario: bool,
) -> tuple[float, float] | None:
    dx = x1 - x0
    dy = y1 - y0
    dist = math.hypot(dx, dy)
    if dist <= 1e-6 or abs(r_val) <= 1e-6:
        return None
    d2 = dist * 0.5
    r_abs = abs(r_val)
    if r_abs < d2 - 1e-4:
        return None
    h = math.sqrt(max(0.0, r_abs * r_abs - d2 * d2))
    mx = (x0 + x1) * 0.5
    my = (y0 + y1) * 0.5
    nx = -dy / dist
    ny = dx / dist
    # G2 (CW) con R>0 usa centro a la derecha (-1); G3 (CCW) con R>0 usa izquierda (+1); R<0 invierte al arco mayor
    lado_izq = (not horario) if r_val > 0 else horario
    signo = 1.0 if lado_izq else -1.0
    cx = mx + signo * h * nx
    cy = my + signo * h * ny
    return (cx - x0, cy - y0)


def _registrar_arco_en_mapa(
    mapa_celdas: dict[tuple[int, int], tuple[float, str]],
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    i_off: float,
    j_off: float,
    horario: bool,
    z: float,
    pieza_id: str,
) -> None:
    cx = x0 + i_off
    cy = y0 + j_off
    r = math.hypot(i_off, j_off)
    if r <= 1e-6:
        _registrar_extrusion_en_mapa(mapa_celdas, x0, y0, x1, y1, z, pieza_id)
        return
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
    pasos = max(4, min(256, int(math.ceil(largo / (TAM_CELDA_MM * 0.5)))))
    for k in range(pasos + 1):
        ang = a0 + signo * barrido * (k / pasos)
        px = cx + r * math.cos(ang)
        py = cy + r * math.sin(ang)
        clave = (int(math.floor(px / TAM_CELDA_MM)), int(math.floor(py / TAM_CELDA_MM)))
        prev = mapa_celdas.get(clave)
        if prev is None or z > prev[0]:
            mapa_celdas[clave] = (z, pieza_id)


def _evaluar_traslados_entre_piezas(
    traslados_pendientes: list[
        tuple[int, int, float, float, float, float, float, float, float | None, bool, tuple[float, float, bool] | None]
    ],
    mapa_celdas: dict[tuple[int, int], tuple[float, str]],
    pos_ultima_extrusion: tuple[float, float] | None,
    salida: list[dict[str, Any]],
    pieza_ignorar: str | None = None,
    permitir_penetracion_propia: bool = False,
) -> None:
    if not traslados_pendientes or not mapa_celdas:
        return
    ux = pos_ultima_extrusion[0] if pos_ultima_extrusion is not None else None
    uy = pos_ultima_extrusion[1] if pos_ultima_extrusion is not None else None

    for (linea, capa, x0, y0, z0, x1, y1, z1, vel_f, cambio_color, arco) in traslados_pendientes:
        dx = x1 - x0
        dy = y1 - y0
        dist_xy = math.hypot(dx, dy)
        if arco is None and dist_xy <= 1e-6:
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
        puntos: list[tuple[float, float, float]] = []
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
                pasos = max(4, min(512, int(math.ceil(largo / PASO_MUESTREO_TRASLADO_MM))))
                inv = 1.0 / pasos
                for i in range(pasos + 1):
                    t = i * inv
                    ang = a0 + signo * barrido * t
                    puntos.append((cx + r * math.cos(ang), cy + r * math.sin(ang), z0 + dz * t))
        if not puntos:
            if dist_xy <= 1e-6:
                continue
            pasos = max(1, int(math.ceil(dist_xy / PASO_MUESTREO_TRASLADO_MM)))
            inv = 1.0 / pasos
            for i in range(pasos + 1):
                t = i * inv
                puntos.append((x0 + dx * t, y0 + dy * t, z0 + dz * t))

        peor_holgura: float | None = None
        pieza_peor: str | None = None

        for (px, py, pz) in puntos:
            cx0 = int(math.floor((px - MARGEN_BORDE_CELDA_MM) / TAM_CELDA_MM))
            cx1 = int(math.floor((px + MARGEN_BORDE_CELDA_MM) / TAM_CELDA_MM))
            cy0 = int(math.floor((py - MARGEN_BORDE_CELDA_MM) / TAM_CELDA_MM))
            cy1 = int(math.floor((py + MARGEN_BORDE_CELDA_MM) / TAM_CELDA_MM))
            for cx_idx in (cx0,) if cx0 == cx1 else (cx0, cx1):
                for cy_idx in (cy0,) if cy0 == cy1 else (cy0, cy1):
                    celda = mapa_celdas.get((cx_idx, cy_idx))
                    if celda is None:
                        continue
                    z_celda, pieza_celda = celda
                    holgura = pz - z_celda
                    if pieza_ignorar is not None and pieza_celda == pieza_ignorar:
                        if not (permitir_penetracion_propia and holgura < -0.05):
                            continue
                    if holgura < UMBRAL_HOLGURA_MM:
                        if peor_holgura is None or holgura < peor_holgura:
                            peor_holgura = holgura
                            pieza_peor = pieza_celda

        if peor_holgura is not None:
            salida.append({
                "linea": linea,
                "capa": capa,
                "holgura_mm": round(peor_holgura, 3),
                "velocidad_f": vel_f,
                "pieza_sobre": pieza_peor,
                "cambio_color": cambio_color,
            })


def revisar_traslados_por_objeto(lineas: Iterable[str]) -> dict[str, Any]:
    """Analiza un G-code secuencial («by object») y detecta traslados bajos (< 1.0 mm) sobre piezas terminadas."""
    secuencia: str | None = None
    mapa_celdas: dict[tuple[int, int], tuple[float, str]] = {}
    traslados_riesgosos: list[dict[str, Any]] = []
    traslados_pendientes: list[
        tuple[int, int, float, float, float, float, float, float, float | None, bool, tuple[float, float, bool] | None]
    ] = []

    x_actual = y_actual = z_actual = e_actual = 0.0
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
    z_max_pieza_actual: float | None = None
    pieza_origen: str | None = None
    pos_ultima_extrusion: tuple[float, float] | None = None
    ultima_linea_cambio_color: int | None = None

    for num_linea, linea_raw in enumerate(lineas, start=1):
        linea = linea_raw.strip() if isinstance(linea_raw, str) else ""
        if not linea:
            continue

        if linea[0] == ";":
            if linea.startswith(";LAYER_CHANGE"):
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
            if linea.startswith(";Z:"):
                partes_z = linea[3:].strip().split(None, 1)
                if partes_z:
                    try:
                        z_capa = float(partes_z[0])
                        if (
                            not usa_marcas_objeto
                            and z_max_pieza_actual is not None
                            and (z_max_pieza_actual - z_capa) > UMBRAL_BAJADA_Z_PIEZA_MM
                        ):
                            indice_pieza_z += 1
                            pieza_actual = f"pieza_{indice_pieza_z}"
                            z_max_pieza_actual = z_capa
                    except ValueError:
                        pass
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
                            mapa_celdas.clear()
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
        if cmd == "G90":
            absoluto_xyz = True
            continue
        if cmd == "G91":
            absoluto_xyz = False
            continue
        if cmd == "M82":
            e_relativo = False
            continue
        if cmd == "M83":
            e_relativo = True
            continue
        if cmd == "G92":
            for tok in tokens[1:]:
                if len(tok) >= 2 and tok[0] in ("E", "e"):
                    try:
                        e_actual = float(tok[1:])
                    except ValueError:
                        pass
            continue
        if cmd not in ("G0", "G1", "G2", "G3"):
            continue

        x_nuevo, y_nuevo, z_nuevo = x_actual, y_actual, z_actual
        i_off: float | None = None
        j_off: float | None = None
        r_arco: float | None = None
        e_valor: float | None = None
        cambio_xy = False

        for tok in tokens[1:]:
            if len(tok) < 2:
                continue
            letra = tok[0]
            try:
                val = float(tok[1:])
            except ValueError:
                continue
            if letra in ("X", "x"):
                x_nuevo = val if absoluto_xyz else (x_actual + val)
                cambio_xy = True
            elif letra in ("Y", "y"):
                y_nuevo = val if absoluto_xyz else (y_actual + val)
                cambio_xy = True
            elif letra in ("Z", "z"):
                z_nuevo = val if absoluto_xyz else (z_actual + val)
            elif letra in ("I", "i"):
                i_off = val
            elif letra in ("J", "j"):
                j_off = val
            elif letra in ("R", "r"):
                r_arco = val
            elif letra in ("E", "e"):
                e_valor = val
            elif letra in ("F", "f"):
                f_actual = val

        if cmd in ("G2", "G3") and i_off is None and j_off is None and r_arco is not None and tiene_xy:
            ij_res = _resolver_ij_desde_r(x_actual, y_actual, x_nuevo, y_nuevo, r_arco, cmd == "G2")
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
                if (
                    not usa_marcas_objeto
                    and z_max_pieza_actual is not None
                    and (z_max_pieza_actual - z_nuevo) > UMBRAL_BAJADA_Z_PIEZA_MM
                ):
                    indice_pieza_z += 1
                    pieza_actual = f"pieza_{indice_pieza_z}"
                    z_max_pieza_actual = z_nuevo
                if pieza_origen is not None and pieza_actual != pieza_origen:
                    _evaluar_traslados_entre_piezas(
                        traslados_pendientes, mapa_celdas, pos_ultima_extrusion, traslados_riesgosos
                    )
                elif len(piezas_vistas) >= 2 and traslados_pendientes:
                    _evaluar_traslados_entre_piezas(
                        traslados_pendientes,
                        mapa_celdas,
                        pos_ultima_extrusion,
                        traslados_riesgosos,
                        pieza_ignorar=pieza_actual,
                    )
                traslados_pendientes.clear()
                x_ini = x_actual if tiene_xy else x_nuevo
                y_ini = y_actual if tiene_xy else y_nuevo
                if es_arco:
                    _registrar_arco_en_mapa(
                        mapa_celdas,
                        x_ini,
                        y_ini,
                        x_nuevo,
                        y_nuevo,
                        i_off or 0.0,
                        j_off or 0.0,
                        cmd == "G2",
                        z_nuevo,
                        pieza_actual,
                    )
                else:
                    _registrar_extrusion_en_mapa(mapa_celdas, x_ini, y_ini, x_nuevo, y_nuevo, z_nuevo, pieza_actual)
                if z_max_pieza_actual is None or z_nuevo > z_max_pieza_actual:
                    z_max_pieza_actual = z_nuevo
                piezas_vistas.add(pieza_actual)
                pieza_origen = pieza_actual
                pos_ultima_extrusion = (x_nuevo, y_nuevo)
        else:
            es_arco_viaje = cmd in ("G2", "G3") and (i_off is not None or j_off is not None)
            if vio_capas and (cambio_xy or es_arco_viaje) and tiene_xy and not en_wipe and pieza_origen is not None:
                hubo_cambio_color = (
                    ultima_linea_cambio_color is not None
                    and (num_linea - ultima_linea_cambio_color) <= VENTANA_CAMBIO_COLOR_LINEAS
                )
                arco_info = (i_off or 0.0, j_off or 0.0, cmd == "G2") if es_arco_viaje else None
                traslados_pendientes.append((
                    num_linea, capa_actual, x_actual, y_actual, z_actual,
                    x_nuevo, y_nuevo, z_nuevo, f_actual, hubo_cambio_color, arco_info,
                ))

        x_actual, y_actual, z_actual = x_nuevo, y_nuevo, z_nuevo
        if cambio_xy:
            tiene_xy = True

    if secuencia == SECUENCIA_POR_CAPA:
        return {"secuencia": SECUENCIA_POR_CAPA, "traslados_riesgosos": [], "peor_holgura_mm": None, "estado": ESTADO_SIN_RIESGO}
    if not vio_capas:
        return {"secuencia": secuencia, "traslados_riesgosos": [], "peor_holgura_mm": None, "estado": ESTADO_NO_EVALUABLE}
    if traslados_pendientes and piezas_vistas:
        _evaluar_traslados_entre_piezas(
            traslados_pendientes,
            mapa_celdas,
            pos_ultima_extrusion,
            traslados_riesgosos,
            pieza_ignorar=pieza_actual,
            permitir_penetracion_propia=True,
        )
        traslados_pendientes.clear()
    if traslados_riesgosos:
        peor = min(t["holgura_mm"] for t in traslados_riesgosos)
        return {"secuencia": secuencia, "traslados_riesgosos": traslados_riesgosos, "peor_holgura_mm": round(peor, 3), "estado": ESTADO_RIESGO}
    return {"secuencia": secuencia, "traslados_riesgosos": [], "peor_holgura_mm": None, "estado": ESTADO_SIN_RIESGO}
