"""Inspección asimétrica de cambios observables alrededor de una altura Z mm.

Módulo 100 % puro (sólo lectura, biblioteca estándar, sin red ni disco).
Cuando el operador marca una altura de falla `Z mm` (`MEDIDO`), revisa una
ventana asimétrica `[C-5 .. C+2]` porque el síntoma visible suele aparecer
ligeramente después de la causa, comparándola contra la línea base previa
`[C-11 .. C-6]`. Sólo reporta hechos observables y nunca afirma causalidad
no demostrada.
"""

from __future__ import annotations

import math
import statistics
from typing import Any

from replix_check.telemetria_csv import alinear_telemetria_con_capas

VENTANA_ATRAS_CAPAS = 5
VENTANA_ADELANTE_CAPAS = 2
BASE_ATRAS_CAPAS = 6

UMBRAL_SALTO_FLUJO_PCT = 20.0
UMBRAL_SALTO_FLUJO_MM3S = 2.0
TOL_NUMERICA = 1e-9
UMBRAL_CAMBIO_BOQUILLA_C = 3.0
UMBRAL_CAMBIO_CAMA_C = 5.0
UMBRAL_CAMBIO_FAN_PCT = 15.0
UMBRAL_SALTO_VEL_PCT = 25.0

TIPOS_LINEA_CRITICOS = ("Bridge", "Overhang wall", "Top surface", "Solid infill")
_TIPOS_CRITICOS_MAP = {t.lower(): t for t in TIPOS_LINEA_CRITICOS}


def _ia_num_finito(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        n = float(val)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _ia_z_de_capa(mapa_z: dict[int, float], capa: int) -> float | None:
    z = mapa_z.get(capa)
    return round(z, 3) if z is not None else None


def _evaluar_objeto_altura(
    capas_obj: list[dict[str, Any]],
    alt: float,
    obj_sel: int,
    coincidencias_objetos: list[dict[str, Any]],
    *,
    telemetria: dict[str, Any] | None = None,
    traslados: dict[str, Any] | None = None,
    limite_perfil_mm3s: float | None = None,
    techo_medido_mm3s: float | None = None,
) -> dict[str, Any]:
    capas_ord = sorted(capas_obj, key=lambda c: int(c["capa"]))
    mapa_z: dict[int, float] = {}
    for c in capas_ord:
        num = int(c["capa"])
        zv = _ia_num_finito(c.get("z_mm"))
        if zv is not None:
            mapa_z[num] = zv

    con_z_pos = [c for c in capas_ord if (_ia_num_finito(c.get("z_mm")) or 0.0) > 0.0]
    candidatas = con_z_pos if con_z_pos else capas_ord
    obj_layer = min(
        candidatas,
        key=lambda c: (abs((_ia_num_finito(c.get("z_mm")) or 0.0) - alt), int(c["capa"])),
    )
    capa_objetivo = int(obj_layer["capa"])
    z_obj = _ia_num_finito(obj_layer.get("z_mm")) or 0.0

    min_capa_obj = int(capas_ord[0]["capa"])
    max_capa_obj = int(capas_ord[-1]["capa"])
    capa_desde = max(min_capa_obj, capa_objetivo - VENTANA_ATRAS_CAPAS)
    capa_hasta = min(max_capa_obj, capa_objetivo + VENTANA_ADELANTE_CAPAS)

    base_desde = max(min_capa_obj, capa_desde - BASE_ATRAS_CAPAS)
    base_hasta = capa_desde - 1

    capas_base = [c for c in capas_ord if base_desde <= int(c["capa"]) <= base_hasta]
    capas_ventana = [c for c in capas_ord if capa_desde <= int(c["capa"]) <= capa_hasta]

    cambios: list[dict[str, Any]] = []

    # 1. FLUJO_SALTO: subida >= 20 % y >= 2.0 mm³/s vs línea base, o rebasa techo medido
    flujos_base = [
        fv for c in capas_base
        if (fv := _ia_num_finito(c.get("flujo_pico_mm3s"))) is not None and fv > 0.0
    ]
    base_flujo = statistics.median(flujos_base) if flujos_base else None
    pico_capa: int | None = None
    pico_val: float | None = None
    for c in capas_ventana:
        fv = _ia_num_finito(c.get("flujo_pico_mm3s"))
        if fv is not None and (pico_val is None or fv > pico_val):
            pico_val = fv
            pico_capa = int(c["capa"])

    techo_med = _ia_num_finito(techo_medido_mm3s)
    lim_perf = _ia_num_finito(limite_perfil_mm3s)
    if pico_val is not None and pico_capa is not None:
        salto_base = False
        delta_fl = 0.0
        pct_fl = 0.0
        if base_flujo is not None and base_flujo > 0.0:
            delta_fl = pico_val - base_flujo
            pct_fl = (delta_fl / base_flujo) * 100.0
            salto_base = (delta_fl + TOL_NUMERICA) >= UMBRAL_SALTO_FLUJO_MM3S and (pct_fl + TOL_NUMERICA) >= UMBRAL_SALTO_FLUJO_PCT
        rebasa_medido = techo_med is not None and techo_med > 0.0 and pico_val > techo_med
        if salto_base or rebasa_medido:
            partes_det: list[str] = []
            if salto_base and base_flujo is not None:
                partes_det.append(
                    f"Sube de {base_flujo:.1f} a {pico_val:.1f} mm³/s (+{delta_fl:.1f} mm³/s, +{pct_fl:.0f} %) respecto a capas {base_desde}–{base_hasta}."
                )
            if rebasa_medido and techo_med is not None:
                partes_det.append(f"Rebasa tu techo medido ({techo_med:.1f} mm³/s).")
            if lim_perf is not None and lim_perf > 0.0 and pico_val > lim_perf * 1.15:
                partes_det.append(f"También supera el límite del perfil ({lim_perf:.1f} mm³/s).")
            titulo_fl = (
                f"Flujo rebasa techo medido ({pico_val:.1f} mm³/s)"
                if rebasa_medido and not salto_base
                else f"Salto de flujo a {pico_val:.1f} mm³/s"
            )
            cambios.append({
                "tipo": "FLUJO_SALTO",
                "capa": pico_capa,
                "z_mm": _ia_z_de_capa(mapa_z, pico_capa),
                "titulo": titulo_fl,
                "detalle": " ".join(partes_det),
                "origen": "DERIVADO" if rebasa_medido else "G-CODE",
            })

    # 2. TEMP_CAMBIO: cambio de boquilla >= 3 °C o cama >= 5 °C en la ventana
    prev_boq = _ia_num_finito(capas_base[-1].get("boquilla_pedida_c")) if capas_base else None
    prev_cama = _ia_num_finito(capas_base[-1].get("cama_pedida_c")) if capas_base else None
    boq_reportado = False
    cama_reportado = False
    for c in capas_ventana:
        num = int(c["capa"])
        tb = _ia_num_finito(c.get("boquilla_pedida_c"))
        if tb is not None:
            if prev_boq is not None and not boq_reportado and abs(tb - prev_boq) >= UMBRAL_CAMBIO_BOQUILLA_C:
                cambios.append({
                    "tipo": "TEMP_CAMBIO",
                    "capa": num,
                    "z_mm": _ia_z_de_capa(mapa_z, num),
                    "titulo": f"Cambio de temperatura de boquilla ({prev_boq:.0f} → {tb:.0f} °C)",
                    "detalle": f"El G-code pide Δ {tb - prev_boq:+.0f} °C en la boquilla en capa {num}.",
                    "origen": "G-CODE",
                })
                boq_reportado = True
            prev_boq = tb
        tc = _ia_num_finito(c.get("cama_pedida_c"))
        if tc is not None:
            if prev_cama is not None and not cama_reportado and abs(tc - prev_cama) >= UMBRAL_CAMBIO_CAMA_C:
                cambios.append({
                    "tipo": "TEMP_CAMBIO",
                    "capa": num,
                    "z_mm": _ia_z_de_capa(mapa_z, num),
                    "titulo": f"Cambio de temperatura de cama ({prev_cama:.0f} → {tc:.0f} °C)",
                    "detalle": f"El G-code pide Δ {tc - prev_cama:+.0f} °C en la cama en capa {num}.",
                    "origen": "G-CODE",
                })
                cama_reportado = True
            prev_cama = tc

    # 3. VENTILADOR_CAMBIO: delta >= 15 % dentro del propio G-code del usuario
    prev_fan = _ia_num_finito(capas_base[-1].get("fan_pct")) if capas_base else None
    fan_reportado = False
    for c in capas_ventana:
        num = int(c["capa"])
        fn = _ia_num_finito(c.get("fan_pct"))
        fx = _ia_num_finito(c.get("fan_max_pct"))
        if fx is None:
            fx = fn
        if prev_fan is not None and not fan_reportado:
            cand_val = None
            if fx is not None and abs(fx - prev_fan) >= UMBRAL_CAMBIO_FAN_PCT:
                cand_val = fx
            elif fn is not None and abs(fn - prev_fan) >= UMBRAL_CAMBIO_FAN_PCT:
                cand_val = fn
            if cand_val is not None:
                cambios.append({
                    "tipo": "VENTILADOR_CAMBIO",
                    "capa": num,
                    "z_mm": _ia_z_de_capa(mapa_z, num),
                    "titulo": f"Cambio de ventilador de capa ({prev_fan:.0f} → {cand_val:.0f} %)",
                    "detalle": (
                        f"Delta de {cand_val - prev_fan:+.0f} % dentro del propio G-code (M106/M107, sin comparar entre ductos distintos)."
                    ),
                    "origen": "G-CODE",
                })
                fan_reportado = True
        elif not fan_reportado and fn is not None and fx is not None and abs(fx - fn) >= UMBRAL_CAMBIO_FAN_PCT:
            cambios.append({
                "tipo": "VENTILADOR_CAMBIO",
                "capa": num,
                "z_mm": _ia_z_de_capa(mapa_z, num),
                "titulo": f"Ráfaga de ventilador en capa {num} ({fn:.0f}–{fx:.0f} %)",
                "detalle": "Delta dentro de la misma capa en el propio G-code (M106/M107).",
                "origen": "G-CODE",
            })
            fan_reportado = True
        if fn is not None:
            prev_fan = fn

    # 4. VELOCIDAD_O_TIPO: salto vel_max_mms >= 25 % o aparición de tipo crítico ausente en base
    vels_base = [
        vv for c in capas_base
        if (vv := _ia_num_finito(c.get("vel_max_mms"))) is not None and vv > 0.0
    ]
    base_vel = statistics.median(vels_base) if vels_base else None
    vel_pico: float | None = None
    vel_capa: int | None = None
    for c in capas_ventana:
        vv = _ia_num_finito(c.get("vel_max_mms"))
        if vv is not None and (vel_pico is None or vv > vel_pico):
            vel_pico = vv
            vel_capa = int(c["capa"])

    tipos_base_norm: set[str] = set()
    for c in capas_base:
        for tp in c.get("tipos_linea") or []:
            tl = str(tp).strip().lower()
            if tl in _TIPOS_CRITICOS_MAP:
                tipos_base_norm.add(tl)

    tipos_nuevos: list[str] = []
    tipo_primera_capa: int | None = None
    vistos_nuevos: set[str] = set()
    for c in capas_ventana:
        num = int(c["capa"])
        for tp in c.get("tipos_linea") or []:
            tl = str(tp).strip().lower()
            if tl in _TIPOS_CRITICOS_MAP and tl not in tipos_base_norm and tl not in vistos_nuevos:
                vistos_nuevos.add(tl)
                tipos_nuevos.append(_TIPOS_CRITICOS_MAP[tl])
                if tipo_primera_capa is None:
                    tipo_primera_capa = num

    salto_vel = bool(
        base_vel is not None and base_vel > 0.0 and vel_pico is not None
        and ((vel_pico - base_vel) / base_vel) * 100.0 >= UMBRAL_SALTO_VEL_PCT
    )
    if salto_vel or tipos_nuevos:
        partes_vt: list[str] = []
        if salto_vel and base_vel is not None and vel_pico is not None:
            pct_v = ((vel_pico - base_vel) / base_vel) * 100.0
            partes_vt.append(f"Velocidad máx. de extrusión sube de {base_vel:.0f} a {vel_pico:.0f} mm/s (+{pct_v:.0f} %).")
        if tipos_nuevos:
            partes_vt.append(f"Aparecen tramos críticos ausentes en la base: {', '.join(tipos_nuevos)}.")
        c_vt = vel_capa if (salto_vel and vel_capa is not None) else (tipo_primera_capa or capa_objetivo)
        tit_vt = (
            "Salto de velocidad y tramos críticos"
            if (salto_vel and tipos_nuevos)
            else (f"Salto de velocidad ({vel_pico:.0f} mm/s)" if salto_vel and vel_pico is not None else f"Nuevo tramo crítico: {tipos_nuevos[0]}")
        )
        cambios.append({
            "tipo": "VELOCIDAD_O_TIPO",
            "capa": c_vt,
            "z_mm": _ia_z_de_capa(mapa_z, c_vt),
            "titulo": tit_vt,
            "detalle": " ".join(partes_vt),
            "origen": "G-CODE",
        })

    # 5. CAMBIO_FILAMENTO: T0..T15, M6211 o ; CHANGE_FILAMENT
    capas_cf = [int(c["capa"]) for c in capas_ventana if c.get("cambio_filamento")]
    if capas_cf:
        c0 = capas_cf[0]
        detalle_cf = (
            f"Ocurre un cambio de filamento en capa {c0}."
            if len(capas_cf) == 1
            else f"Ocurren {len(capas_cf)} cambios de filamento en capas {', '.join(str(x) for x in capas_cf)}."
        )
        cambios.append({
            "tipo": "CAMBIO_FILAMENTO",
            "capa": c0,
            "z_mm": _ia_z_de_capa(mapa_z, c0),
            "titulo": "Cambio de filamento en la ventana",
            "detalle": detalle_cf,
            "origen": "G-CODE",
        })

    # 6. TRASLADO_BAJO: traslado riesgoso «by object» dentro de la ventana
    riesgos_tr = [
        tr for tr in ((traslados or {}).get("traslados_riesgosos") or [])
        if tr.get("capa") is not None and capa_desde <= int(tr["capa"]) <= capa_hasta
    ]
    if riesgos_tr:
        peor_tr = min(riesgos_tr, key=lambda tr: float(tr.get("holgura_mm") or 0.0))
        c_tr = int(peor_tr["capa"])
        holg = _ia_num_finito(peor_tr.get("holgura_mm"))
        tras_cc = " tras cambio de filamento" if peor_tr.get("cambio_color") else ""
        if holg is not None and holg < 0.0:
            tit_tr = f"Posible interferencia entre objetos ({holg:.2f} mm)"
            det_tr = f"Posible interferencia ({holg:.2f} mm) contra pieza terminada{tras_cc} (línea {peor_tr.get('linea')})."
        elif holg is not None:
            tit_tr = f"Holgura baja entre objetos ({holg:.2f} mm)"
            det_tr = f"Traslado pasa a {holg:.2f} mm sobre pieza terminada{tras_cc} (línea {peor_tr.get('linea')})."
        else:
            tit_tr = "Posible interferencia entre objetos"
            det_tr = f"Traslado con holgura baja en capa {c_tr}{tras_cc}."
        cambios.append({
            "tipo": "TRASLADO_BAJO",
            "capa": c_tr,
            "z_mm": _ia_z_de_capa(mapa_z, c_tr),
            "titulo": tit_tr,
            "detalle": det_tr,
            "origen": "G-CODE",
        })

    # 7. TELEMETRIA_VENTANA: datos reales alineados por File_Position (o Current_Layer)
    alineacion_metodo: str | None = None
    if telemetria and telemetria.get("disponible"):
        alin = alinear_telemetria_con_capas(telemetria, capas_ord)
        alineacion_metodo = alin["metodo"]
        por_capa = alin["por_capa"]
        en_win = [(c, por_capa[c]) for c in range(capa_desde, capa_hasta + 1) if c in por_capa]
        if en_win:
            mins = [d["boq_real_min_c"] for _, d in en_win if d.get("boq_real_min_c") is not None]
            maxs = [d["boq_real_max_c"] for _, d in en_win if d.get("boq_real_max_c") is not None]
            caidas = [d["caida_max_c"] for _, d in en_win if d.get("caida_max_c") is not None]
            cams_min = [d["camara_min_c"] for _, d in en_win if d.get("camara_min_c") is not None]
            cams_max = [d["camara_max_c"] for _, d in en_win if d.get("camara_max_c") is not None]
            hubo_pausa = any(bool(d.get("pausa")) for _, d in en_win)

            partes_tel: list[str] = []
            if mins and maxs:
                partes_tel.append(f"Boquilla real {min(mins):.1f}–{max(maxs):.1f} °C.")
            if caidas and min(caidas) < -0.5:
                partes_tel.append(f"Mayor caída vs. objetivo: {min(caidas):.1f} °C.")
            if cams_min and cams_max:
                if abs(max(cams_max) - min(cams_min)) >= 0.5:
                    partes_tel.append(f"Cámara {min(cams_min):.1f}–{max(cams_max):.1f} °C.")
                else:
                    partes_tel.append(f"Cámara {min(cams_min):.1f} °C.")
            if hubo_pausa:
                partes_tel.append("Se registró pausa en esta ventana.")
            if partes_tel:
                etq_alin = (
                    "posición G-code y capa CSV (mixta)"
                    if alineacion_metodo == "MIXTA"
                    else ("posición G-code" if alineacion_metodo == "POSICION_GCODE" else "capa CSV")
                )
                partes_tel.append(f"(Alineado por {etq_alin}.)")
                c_tel = en_win[0][0]
                if caidas and min(caidas) < 0.0:
                    c_tel = min(en_win, key=lambda par: par[1].get("caida_max_c") or 0.0)[0]
                cambios.append({
                    "tipo": "TELEMETRIA_VENTANA",
                    "capa": c_tel,
                    "z_mm": _ia_z_de_capa(mapa_z, c_tel),
                    "titulo": "Telemetría real en la ventana" + (" (con pausa)" if hubo_pausa else ""),
                    "detalle": " ".join(partes_tel),
                    "origen": "MEDIDO",
                })

    _ORDEN_CAMBIOS = {
        "TRASLADO_BAJO": 0,
        "FLUJO_SALTO": 1,
        "TELEMETRIA_VENTANA": 2,
        "CAMBIO_FILAMENTO": 3,
        "TEMP_CAMBIO": 4,
        "VENTILADOR_CAMBIO": 5,
        "VELOCIDAD_O_TIPO": 6,
    }
    cambios.sort(key=lambda ch: _ORDEN_CAMBIOS.get(str(ch.get("tipo") or ""), 20))

    z_desde = _ia_z_de_capa(mapa_z, capa_desde)
    z_hasta = _ia_z_de_capa(mapa_z, capa_hasta)
    sin_cambios = len(cambios) == 0
    if sin_cambios:
        resumen = (
            f"El G-code no cambió de forma relevante entre las capas {capa_desde}–{capa_hasta} (Z ≈ {z_obj:.2f} mm). "
            "Revisa causa mecánica o de filamento: agarre del extrusor, atasco parcial o humedad."
        )
    else:
        etq_n = "1 cambio observable" if len(cambios) == 1 else f"{len(cambios)} cambios observables"
        resumen = f"{etq_n} cerca de Z = {alt:.1f} mm (capas {capa_desde}–{capa_hasta})."

    return {
        "disponible": True,
        "altura_mm": round(alt, 2),
        "altura_origen": "MEDIDO",
        "obj_idx": obj_sel,
        "coincidencias_objetos": coincidencias_objetos,
        "capa_objetivo": capa_objetivo,
        "z_objetivo_mm": round(z_obj, 3),
        "ventana": {
            "capa_desde": capa_desde,
            "capa_hasta": capa_hasta,
            "z_desde_mm": z_desde,
            "z_hasta_mm": z_hasta,
        },
        "base": {
            "capa_desde": base_desde,
            "capa_hasta": base_hasta,
        } if capas_base else None,
        "alineacion_telemetria": alineacion_metodo,
        "cambios": cambios,
        "sin_cambios_gcode": sin_cambios,
        "resumen": resumen,
    }


def inspeccionar_altura_falla(
    capas_plan: list[dict[str, Any]],
    altura_mm: float | None,
    *,
    telemetria: dict[str, Any] | None = None,
    traslados: dict[str, Any] | None = None,
    limite_perfil_mm3s: float | None = None,
    techo_medido_mm3s: float | None = None,
    obj_idx: int | None = None,
) -> dict[str, Any]:
    """Inspecciona cambios observables del G-code y telemetría cerca de `altura_mm` (separado por objeto)."""
    alt = _ia_num_finito(altura_mm)
    if alt is None or alt < 0.0 or not capas_plan:
        return {"disponible": False, "altura_mm": altura_mm, "cambios": []}

    capas_validas = [
        c for c in capas_plan
        if isinstance(c, dict) and _ia_num_finito(c.get("capa")) is not None
    ]
    if not capas_validas:
        return {"disponible": False, "altura_mm": altura_mm, "cambios": []}

    # M01: si ninguna capa tiene Z conocida (> 0), devolver NO_EVALUABLE
    con_z_pos_global = [c for c in capas_validas if (_ia_num_finito(c.get("z_mm")) or 0.0) > 0.0]
    if not con_z_pos_global:
        return {
            "disponible": False,
            "estado": "NO_EVALUABLE",
            "motivo": "Sin alturas Z válidas en el G-code.",
            "altura_mm": altura_mm,
            "cambios": [],
        }

    z_max_global = max(_ia_num_finito(c.get("z_mm")) or 0.0 for c in con_z_pos_global)
    if alt > z_max_global + 0.5:
        return {
            "disponible": False,
            "estado": "FUERA_DE_RANGO",
            "motivo": f"Altura {alt:.2f} mm fuera de rango (máx. {z_max_global:.2f} mm).",
            "altura_mm": round(alt, 2),
            "z_max_mm": round(z_max_global, 3),
            "cambios": [],
        }

    # A01: agrupar por objeto anónimo (`obj_idx`) para no mezclar piezas en `by object`
    grupos_obj: dict[int, list[dict[str, Any]]] = {}
    for c in sorted(capas_validas, key=lambda x: int(x["capa"])):
        oid = int(c.get("obj_idx") or 1)
        grupos_obj.setdefault(oid, []).append(c)

    coincidencias_objetos: list[dict[str, Any]] = []
    for oid in sorted(grupos_obj):
        c_list = [x for x in grupos_obj[oid] if (_ia_num_finito(x.get("z_mm")) or 0.0) > 0.0]
        if not c_list:
            continue
        z_vals = [_ia_num_finito(x.get("z_mm")) or 0.0 for x in c_list]
        z_min_o, z_max_o = min(z_vals), max(z_vals)
        if (z_min_o - 0.5) <= alt <= (z_max_o + 0.5):
            cand_o = min(
                c_list,
                key=lambda x: (abs((_ia_num_finito(x.get("z_mm")) or 0.0) - alt), int(x["capa"])),
            )
            coincidencias_objetos.append({
                "obj_idx": oid,
                "capa": int(cand_o["capa"]),
                "z_mm": round(_ia_num_finito(cand_o.get("z_mm")) or 0.0, 3),
                "z_min_mm": round(z_min_o, 3),
                "z_max_mm": round(z_max_o, 3),
            })

    if obj_idx is not None and int(obj_idx) in grupos_obj:
        return _evaluar_objeto_altura(
            grupos_obj[int(obj_idx)],
            alt,
            int(obj_idx),
            coincidencias_objetos,
            telemetria=telemetria,
            traslados=traslados,
            limite_perfil_mm3s=limite_perfil_mm3s,
            techo_medido_mm3s=techo_medido_mm3s,
        )

    if len(coincidencias_objetos) > 1:
        # Cuando varias piezas comparten la altura Z sin obj_idx explícito, priorizar la pieza con cambios observables
        evaluaciones = [
            _evaluar_objeto_altura(
                grupos_obj[item["obj_idx"]],
                alt,
                item["obj_idx"],
                coincidencias_objetos,
                telemetria=telemetria,
                traslados=traslados,
                limite_perfil_mm3s=limite_perfil_mm3s,
                techo_medido_mm3s=techo_medido_mm3s,
            )
            for item in coincidencias_objetos
        ]
        return max(
            evaluaciones,
            key=lambda r: (
                1 if any(ch.get("tipo") == "TRASLADO_BAJO" for ch in r["cambios"]) else 0,
                len(r["cambios"]),
                -int(r["obj_idx"]),
            ),
        )

    if coincidencias_objetos:
        obj_sel = coincidencias_objetos[0]["obj_idx"]
    else:
        # Ningún objeto cubre exactamente el rango [z_min-0.5, z_max+0.5]; elegir el más cercano dentro del límite global
        obj_sel = min(
            grupos_obj,
            key=lambda oid: min(abs((_ia_num_finito(x.get("z_mm")) or 0.0) - alt) for x in grupos_obj[oid]),
        )

    return _evaluar_objeto_altura(
        grupos_obj[obj_sel],
        alt,
        obj_sel,
        coincidencias_objetos,
        telemetria=telemetria,
        traslados=traslados,
        limite_perfil_mm3s=limite_perfil_mm3s,
        techo_medido_mm3s=techo_medido_mm3s,
    )
