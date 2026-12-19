"""Lector puro de telemetría CSV / CSV.GZ (Replix Core y formatos compatibles).

Sólo lectura, biblioteca estándar de Python. No inventa lecturas faltantes:
si una columna no viene o está vacía, queda como None.
"""

from __future__ import annotations

from bisect import bisect_right
import csv
import gzip
import io
import math
import statistics
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

from replix_check.laminadores.base import (
    MAX_CSV_UNCOMPRESSED_BYTES,
    MAX_LINEA_BYTES,
    ErrorTamanoArchivo,
    descomprimir_gzip_limitado,
)

ESTADOS_IMPRESION = frozenset({"imprimiendo", "running", "printing"})
ESTADOS_CANCELADO = frozenset({
    "cancelled", "canceled", "aborted", "stopped", "error", "failed",
    "cancelado", "cancelada", "detenido", "detenida", "abortado", "abortada",
})
ESTADOS_COMPLETADO = frozenset({
    "complete", "completed", "finished", "done",
    "completado", "completada", "terminado", "terminada", "finalizado", "finalizada",
})
RAMPA_INICIAL_C = 10.0
TRANSICION_OBJETIVO_S = 20.0
HUECO_PAUSA_MAX_S = 15.0
MAX_CSV_FILAS = 250_000


def _a_float(valor: Any) -> float | None:
    if valor is None:
        return None
    s = str(valor).strip()
    if not s:
        return None
    try:
        v = float(s)
        return v if math.isfinite(v) else None
    except ValueError:
        return None


def _a_int(valor: Any) -> int | None:
    v = _a_float(valor)
    if v is None:
        return None
    return int(round(v))


def _parsear_ts(texto: str | None) -> float | None:
    if not texto:
        return None
    s = str(texto).strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _valor_columna(fila: dict[str, str], candidatas: tuple[str, ...]) -> str | None:
    for c in candidatas:
        if c in fila and fila[c] is not None and str(fila[c]).strip() != "":
            return fila[c]
    return None


def _leer_telemetria_stream(f: TextIO, nombre: str) -> dict[str, Any]:
    filas_activas: list[dict[str, Any]] = []
    pausas: list[dict[str, Any]] = []
    total_filas = 0
    sesion_id: str | None = None
    machine_key: str | None = None
    tuvo_pausa = False
    estado_final_csv: str | None = None
    corte_pendiente = False

    lector = csv.DictReader(f)
    for fila in lector:
        total_filas += 1
        if total_filas > MAX_CSV_FILAS:
            raise ErrorTamanoArchivo(f"CSV supera el límite de {MAX_CSV_FILAS:,} filas.")
        if sesion_id is None:
            sesion_id = _valor_columna(fila, ("Session_Id", "session_id"))
        if machine_key is None:
            machine_key = _valor_columna(fila, ("Machine_Key", "machine_key"))

        estado_raw = (_valor_columna(fila, ("Status", "status")) or "").strip()
        estado_low = estado_raw.lower()
        file_pos_raw = _a_int(_valor_columna(fila, ("File_Position", "file_position")))
        file_pos = file_pos_raw if (file_pos_raw is not None and file_pos_raw >= 0) else None
        capa_fila = _a_int(_valor_columna(fila, ("Current_Layer", "current_layer", "Layer", "layer")))

        if "paus" in estado_low:
            tuvo_pausa = True
            corte_pendiente = True
            pausas.append({"capa": capa_fila, "file_pos": file_pos})
        if estado_low not in ESTADOS_IMPRESION:
            corte_pendiente = True
            if filas_activas:
                if estado_low in ESTADOS_CANCELADO:
                    estado_final_csv = "CANCELADO"
                elif estado_low in ESTADOS_COMPLETADO:
                    estado_final_csv = "COMPLETADO"
            continue
        estado_final_csv = None

        ts = _parsear_ts(_valor_columna(fila, ("Timestamp", "timestamp")))
        boq_real = _a_float(_valor_columna(fila, ("Nozzle_Real", "Nozzle_Temp", "nozzle_real", "nozzle_temp")))
        boq_obj = _a_float(_valor_columna(fila, ("Nozzle_Target", "nozzle_target")))
        cama_real = _a_float(_valor_columna(fila, ("Bed_Real", "Bed_Temp", "bed_real", "bed_temp")))
        cama_obj = _a_float(_valor_columna(fila, ("Bed_Target", "bed_target")))
        camara_real = _a_float(_valor_columna(fila, ("Chamber_Real", "Chamber_Temp", "chamber_real", "chamber_temp")))
        progreso = _a_float(_valor_columna(fila, ("Progress", "progress")))

        filas_activas.append({
            "ts": ts,
            "boq_real": boq_real,
            "boq_obj": boq_obj,
            "cama_real": cama_real,
            "cama_obj": cama_obj,
            "camara_real": camara_real,
            "capa": capa_fila,
            "progreso": progreso,
            "file_pos": file_pos,
            "corte_previo": corte_pendiente,
        })
        corte_pendiente = False

    if not filas_activas:
        return {
            "disponible": False,
            "archivo": nombre,
            "motivo": "Sin filas en estado Imprimiendo/RUNNING.",
            "total_filas": total_filas,
        }

    # A07: conservar siempre los cortes temporales (PAUSED / no-RUNNING) al filtrar filas intermedias
    def _filtrar_conservando_cortes(filas: list[dict[str, Any]], pred) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        corte_arrastrado = False
        for fila_it in filas:
            if fila_it.get("corte_previo"):
                corte_arrastrado = True
            if pred(fila_it):
                if corte_arrastrado and not fila_it.get("corte_previo"):
                    out.append({**fila_it, "corte_previo": True})
                else:
                    out.append(fila_it)
                corte_arrastrado = False
        return out

    # Filtrar filas con capa >= 1 para tramo de impresión real (excluye precalentamiento previo a capa 1)
    con_capa = _filtrar_conservando_cortes(filas_activas, lambda r: r["capa"] is not None and r["capa"] >= 1)
    tramo_impresion = con_capa if len(con_capa) >= 10 else filas_activas

    # Duración activa real: suma sólo intervalos consecutivos sin pausa explícita ni hueco > HUECO_PAUSA_MAX_S
    duracion_acc = 0.0
    tiene_intervalo_ts = False
    ts_prev_activo: float | None = None
    for r in tramo_impresion:
        ts_cur = r["ts"]
        if r.get("corte_previo"):
            ts_prev_activo = ts_cur
            continue
        if ts_cur is not None and ts_prev_activo is not None:
            dt_act = ts_cur - ts_prev_activo
            if 0.0 < dt_act <= HUECO_PAUSA_MAX_S:
                duracion_acc += dt_act
                tiene_intervalo_ts = True
        if ts_cur is not None:
            ts_prev_activo = ts_cur
    duracion_activa_s = round(duracion_acc, 1) if tiene_intervalo_ts else None

    # Estabilidad térmica en cuerpo (capa >= 2 si hay capas, excluyendo rampa inicial)
    tramo_cuerpo = _filtrar_conservando_cortes(tramo_impresion, lambda r: r["capa"] is None or r["capa"] >= 2)
    if not tramo_cuerpo:
        tramo_cuerpo = tramo_impresion

    errores_boq: list[float] = []
    temps_boq: list[float] = []
    objs_boq: list[float] = []
    errores_cama: list[float] = []
    camara_vals: list[float] = []

    # Detectar caída térmica sostenida (boq_real <= boq_obj - 3.0 durante >= 30 s continuos sin pausa ni datos faltantes)
    caida_inicio_ts: float | None = None
    caida_inicio_capa: int | None = None
    caida_max_duracion_s = 0.0
    caida_peor_delta_c = 0.0
    caida_detectada_capa: int | None = None
    caida_obj_activo: float | None = None

    # Detectar oscilación térmica en cuerpo (excluyendo 20 s tras cambio de objetivo, ej. 265 -> 260 °C en capa 2)
    oscilacion_boq_max_c = 0.0
    oscilacion_cama_max_c = 0.0
    ultimo_boq_obj: float | None = None
    ts_cambio_boq_obj: float | None = None
    # Sembrar objetivo previo y detectar si ya alcanzó temperatura antes del cuerpo (evita ocultar caídas graves > 10 °C)
    boq_en_rampa = True
    cama_en_rampa = True
    for r_prev in tramo_impresion:
        if r_prev["capa"] is not None and r_prev["capa"] < 2:
            if r_prev["boq_obj"] and r_prev["boq_obj"] > 0:
                ultimo_boq_obj = r_prev["boq_obj"]
                if r_prev["boq_real"] is not None and r_prev["boq_real"] >= (r_prev["boq_obj"] - RAMPA_INICIAL_C):
                    boq_en_rampa = False
            if r_prev["cama_obj"] and r_prev["cama_obj"] > 0 and r_prev["cama_real"] is not None:
                if r_prev["cama_real"] >= (r_prev["cama_obj"] - RAMPA_INICIAL_C):
                    cama_en_rampa = False
    errores_abs_estables: list[float] = []
    temps_boq_estables: list[float] = []
    ts_anterior: float | None = None
    # A08: medir duración térmica efectiva sólo sobre intervalos con lecturas válidas estables (no nulos)
    dur_term_acc = 0.0
    ts_prev_term_valido: float | None = None

    def _reiniciar_caida() -> None:
        nonlocal caida_inicio_ts, caida_inicio_capa, caida_obj_activo
        caida_inicio_ts = None
        caida_inicio_capa = None
        caida_obj_activo = None

    for r in tramo_cuerpo:
        ts_actual = r["ts"]
        if r.get("corte_previo"):
            _reiniciar_caida()
            ts_prev_term_valido = None
        if ts_actual is not None and ts_anterior is not None and (ts_actual - ts_anterior) > HUECO_PAUSA_MAX_S:
            _reiniciar_caida()
            ts_prev_term_valido = None
        if ts_actual is not None:
            ts_anterior = ts_actual
        else:
            # Sin marca de tiempo comparable no se puede acumular duración continua
            _reiniciar_caida()
            ts_prev_term_valido = None

        if r["camara_real"] is not None and r["camara_real"] > 0:
            camara_vals.append(r["camara_real"])

        br, bo = r["boq_real"], r["boq_obj"]
        cambio_obj = False
        if bo is not None and bo > 0:
            if ultimo_boq_obj is not None and abs(bo - ultimo_boq_obj) >= 0.5:
                ts_cambio_boq_obj = r["ts"]
                cambio_obj = True
                _reiniciar_caida()
            ultimo_boq_obj = bo

        en_transicion = (
            ts_cambio_boq_obj is not None
            and r["ts"] is not None
            and (r["ts"] - ts_cambio_boq_obj) < TRANSICION_OBJETIVO_S
        )

        if br is not None and bo is not None and bo > 0:
            if boq_en_rampa and br >= (bo - RAMPA_INICIAL_C):
                boq_en_rampa = False
            if not boq_en_rampa:
                delta = br - bo
                errores_boq.append(delta)
                temps_boq.append(br)
                objs_boq.append(bo)
                if not en_transicion:
                    errores_abs_estables.append(abs(delta))
                    temps_boq_estables.append(br)
                    if ts_actual is not None:
                        if ts_prev_term_valido is not None:
                            dt_tv = ts_actual - ts_prev_term_valido
                            if 0.0 < dt_tv <= HUECO_PAUSA_MAX_S:
                                dur_term_acc += dt_tv
                        ts_prev_term_valido = ts_actual
                    if abs(delta) > oscilacion_boq_max_c:
                        oscilacion_boq_max_c = abs(delta)
                else:
                    ts_prev_term_valido = None
                if not en_transicion and not cambio_obj and delta <= -3.0 and r["ts"] is not None:
                    if caida_obj_activo is not None and abs(bo - caida_obj_activo) >= 0.5:
                        _reiniciar_caida()
                    if caida_inicio_ts is None:
                        caida_inicio_ts = r["ts"]
                        caida_inicio_capa = r["capa"]
                        caida_obj_activo = bo
                    if delta < caida_peor_delta_c:
                        caida_peor_delta_c = delta
                    dur = r["ts"] - caida_inicio_ts
                    if dur > caida_max_duracion_s:
                        caida_max_duracion_s = dur
                    if dur >= 30.0 and caida_detectada_capa is None:
                        caida_detectada_capa = caida_inicio_capa
                else:
                    _reiniciar_caida()
        else:
            # Lectura ausente/nula rompe continuidad de la caída sostenida y cobertura térmica
            _reiniciar_caida()
            ts_prev_term_valido = None

        cr, co = r["cama_real"], r["cama_obj"]
        if cr is not None and co is not None and co > 0:
            if cama_en_rampa and cr >= (co - RAMPA_INICIAL_C):
                cama_en_rampa = False
            if not cama_en_rampa:
                dc = cr - co
                errores_cama.append(dc)
                if abs(dc) > oscilacion_cama_max_c:
                    oscilacion_cama_max_c = abs(dc)

    desvio_p95 = None
    if errores_abs_estables:
        ord_err = sorted(errores_abs_estables)
        desvio_p95 = round(ord_err[min(len(ord_err) - 1, int(len(ord_err) * 0.95))], 2)

    temps_ref = temps_boq_estables if temps_boq_estables else temps_boq

    # Resumen por capa (para gráfica y cruce con escalones de flujo) con deltas emparejados
    por_capa_acc: dict[int, dict[str, Any]] = {}
    for r in con_capa:
        c = r["capa"]
        if c is None:
            continue
        bucket = por_capa_acc.setdefault(c, {"boq": [], "obj": [], "caidas": [], "ts": []})
        if r["boq_real"] is not None:
            bucket["boq"].append(r["boq_real"])
        if r["boq_obj"] is not None and r["boq_obj"] > 0:
            bucket["obj"].append(r["boq_obj"])
            if r["boq_real"] is not None:
                bucket["caidas"].append(r["boq_real"] - r["boq_obj"])
        if r["ts"] is not None:
            bucket["ts"].append(r["ts"])

    serie_capas: list[dict[str, Any]] = []
    for c in sorted(por_capa_acc):
        b = por_capa_acc[c]
        if not b["boq"]:
            continue
        obj_med = round(statistics.median(b["obj"]), 1) if b["obj"] else None
        real_med = round(statistics.median(b["boq"]), 2)
        real_min = round(min(b["boq"]), 2)
        caida_max_c = round(min(b["caidas"]), 2) if b["caidas"] else None
        serie_capas.append({
            "capa": c,
            "boq_real_med_c": real_med,
            "boq_real_min_c": real_min,
            "boq_obj_c": obj_med,
            "caida_max_c": caida_max_c,
            "delta_c": round(real_med - obj_med, 2) if obj_med is not None else None,
        })

    progresos_validos = [r["progreso"] for r in tramo_impresion if r["progreso"] is not None]
    progreso_max_pct = round(max(progresos_validos), 1) if progresos_validos else None

    tiene_file_pos = any(r.get("file_pos") is not None for r in filas_activas)
    muestras = [
        {
            "capa": r["capa"],
            "file_pos": r["file_pos"],
            "boq_real": r["boq_real"],
            "boq_obj": r["boq_obj"],
            "camara_real": r["camara_real"],
        }
        for r in filas_activas
    ]

    return {
        "disponible": True,
        "archivo": nombre,
        "session_id": sesion_id,
        "machine_key": machine_key,
        "total_filas": total_filas,
        "filas_imprimiendo": len(filas_activas),
        "muestras_validas_boquilla": len(errores_abs_estables),
        "duracion_termica_valida_s": round(dur_term_acc, 1),
        "tuvo_pausa": tuvo_pausa,
        "estado_final_csv": estado_final_csv,
        "duracion_activa_s": duracion_activa_s,
        "capa_max_vista": max((r["capa"] for r in con_capa if r["capa"] is not None), default=None),
        "progreso_max_pct": progreso_max_pct,
        "boquilla_cuerpo_min_c": round(min(temps_ref), 1) if temps_ref else None,
        "boquilla_cuerpo_max_c": round(max(temps_ref), 1) if temps_ref else None,
        "boquilla_cuerpo_med_c": round(statistics.median(temps_ref), 1) if temps_ref else None,
        "boquilla_obj_med_c": round(statistics.median(objs_boq), 1) if objs_boq else None,
        "boquilla_desvio_max_c": round(oscilacion_boq_max_c, 2) if errores_abs_estables else None,
        "boquilla_desvio_p95_c": desvio_p95,
        "cama_desvio_max_c": round(oscilacion_cama_max_c, 2) if errores_cama else None,
        "camara_min_c": round(min(camara_vals), 1) if camara_vals else None,
        "camara_max_c": round(max(camara_vals), 1) if camara_vals else None,
        "camara_med_c": round(statistics.median(camara_vals), 1) if camara_vals else None,
        "caida_termica_sostenida": caida_max_duracion_s >= 30.0,
        "caida_max_duracion_s": round(caida_max_duracion_s, 1),
        "caida_peor_delta_c": round(caida_peor_delta_c, 2) if caida_peor_delta_c < 0 else 0.0,
        "caida_detectada_capa": caida_detectada_capa,
        "tiene_file_position": tiene_file_pos,
        "serie_capas": serie_capas,
        "muestras": muestras,
        "pausas": pausas,
    }


def _capa_por_file_pos(
    fp: int | None,
    inicios: list[int],
    fines: list[int],
    capas_idx: list[int],
) -> int | None:
    if fp is None or not inicios:
        return None
    idx = bisect_right(inicios, fp) - 1
    if idx < 0:
        return None
    if inicios[idx] <= fp < fines[idx]:
        return capas_idx[idx]
    if idx == len(inicios) - 1 and fp == fines[idx]:
        return capas_idx[idx]
    return None


def alinear_telemetria_con_capas(
    telemetria: dict[str, Any] | None,
    capas_plan: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Alinea muestras por `file_position` con respaldo mixto por `Current_Layer` sin descartar filas válidas."""
    if not telemetria or not telemetria.get("disponible"):
        return {
            "metodo": "CAPA",
            "muestras_por_posicion": 0,
            "muestras_por_capa": 0,
            "muestras_descartadas": 0,
            "por_capa": {},
            "serie_capas": [],
        }

    muestras = telemetria.get("muestras") or []
    pausas = telemetria.get("pausas") or []

    rangos: list[tuple[int, int, int]] = []
    for cp in capas_plan or []:
        bi = cp.get("byte_inicio")
        bf = cp.get("byte_fin")
        c_num = cp.get("capa")
        if bi is not None and bf is not None and c_num is not None and int(bf) > int(bi):
            rangos.append((int(bi), int(bf), int(c_num)))
    rangos.sort(key=lambda r: r[0])

    inicios = [r[0] for r in rangos]
    fines = [r[1] for r in rangos]
    capas_idx = [r[2] for r in rangos]

    buckets: dict[int, dict[str, Any]] = {}
    muestras_por_posicion = 0
    muestras_por_capa = 0
    muestras_descartadas = 0

    def _bucket(c_num: int) -> dict[str, Any]:
        return buckets.setdefault(c_num, {"boq": [], "obj": [], "cam": [], "caidas": [], "pausa": False, "n": 0})

    if muestras:
        for m in muestras:
            c_pos = _capa_por_file_pos(m.get("file_pos"), inicios, fines, capas_idx) if rangos else None
            if c_pos is not None and int(c_pos) >= 1:
                c_asig = int(c_pos)
                muestras_por_posicion += 1
            else:
                c_raw = m.get("capa")
                if c_raw is not None and int(c_raw) >= 1:
                    c_asig = int(c_raw)
                    muestras_por_capa += 1
                else:
                    muestras_descartadas += 1
                    continue
            b = _bucket(c_asig)
            b["n"] += 1
            br = m.get("boq_real")
            bo = m.get("boq_obj")
            cam = m.get("camara_real")
            if br is not None:
                b["boq"].append(float(br))
            if bo is not None and float(bo) > 0:
                b["obj"].append(float(bo))
                if br is not None:
                    b["caidas"].append(float(br) - float(bo))
            if cam is not None and float(cam) > 0:
                b["cam"].append(float(cam))

        for p in pausas:
            c_pos = _capa_por_file_pos(p.get("file_pos"), inicios, fines, capas_idx) if rangos else None
            if c_pos is not None and int(c_pos) >= 1:
                c_p = int(c_pos)
            else:
                c_raw = p.get("capa")
                c_p = int(c_raw) if (c_raw is not None and int(c_raw) >= 1) else None
            if c_p is not None and c_p >= 1:
                _bucket(c_p)["pausa"] = True
    else:
        # Compatibilidad con telemetría sintética que sólo incluye `serie_capas`
        for pto in telemetria.get("serie_capas") or []:
            c_asig = pto.get("capa")
            if c_asig is None or int(c_asig) < 1:
                continue
            muestras_por_capa += 1
            b = _bucket(int(c_asig))
            b["n"] += 1
            med = pto.get("boq_real_med_c")
            mn = pto.get("boq_real_min_c")
            mx = pto.get("boq_real_max_c")
            obj = pto.get("boq_obj_c")
            caida_pto = pto.get("caida_max_c")
            if mn is not None:
                b["boq"].append(float(mn))
            if med is not None:
                b["boq"].append(float(med))
            if mx is not None:
                b["boq"].append(float(mx))
            if obj is not None and float(obj) > 0:
                b["obj"].append(float(obj))
            if caida_pto is not None:
                b["caidas"].append(float(caida_pto))
            elif obj is not None and float(obj) > 0:
                ref_min = mn if mn is not None else med
                if ref_min is not None:
                    b["caidas"].append(float(ref_min) - float(obj))

    por_capa: dict[int, dict[str, Any]] = {}
    serie_alineada: list[dict[str, Any]] = []
    for c_num in sorted(buckets):
        b = buckets[c_num]
        boq_med = round(statistics.median(b["boq"]), 2) if b["boq"] else None
        boq_min = round(min(b["boq"]), 2) if b["boq"] else None
        boq_max = round(max(b["boq"]), 2) if b["boq"] else None
        obj_med = round(statistics.median(b["obj"]), 1) if b["obj"] else None
        cam_med = round(statistics.median(b["cam"]), 1) if b["cam"] else None
        cam_min = round(min(b["cam"]), 1) if b["cam"] else None
        cam_max = round(max(b["cam"]), 1) if b["cam"] else None
        caida_min = round(min(b["caidas"]), 2) if b["caidas"] else None
        por_capa[c_num] = {
            "boq_real_med_c": boq_med,
            "boq_real_min_c": boq_min,
            "boq_real_max_c": boq_max,
            "boq_obj_c": obj_med,
            "caida_max_c": caida_min,
            "camara_med_c": cam_med,
            "camara_min_c": cam_min,
            "camara_max_c": cam_max,
            "pausa": bool(b["pausa"]),
            "n_muestras": int(b["n"]),
        }
        if boq_med is not None:
            serie_alineada.append({
                "capa": c_num,
                "boq_real_med_c": boq_med,
                "boq_real_min_c": boq_min,
                "boq_obj_c": obj_med,
                "caida_max_c": caida_min,
                "delta_c": round(boq_med - obj_med, 2) if obj_med is not None else None,
            })

    if muestras_por_posicion > 0 and muestras_por_capa > 0:
        metodo = "MIXTA"
    elif muestras_por_posicion > 0:
        metodo = "POSICION_GCODE"
    else:
        metodo = "CAPA"

    return {
        "metodo": metodo,
        "muestras_por_posicion": muestras_por_posicion,
        "muestras_por_capa": muestras_por_capa,
        "muestras_descartadas": muestras_descartadas,
        "por_capa": por_capa,
        "serie_capas": serie_alineada,
    }


def leer_telemetria_csv(ruta: str | Path) -> dict[str, Any]:
    """Lee un CSV/CSV.GZ de telemetría en disco con límite estricto de expansión."""
    p = Path(ruta)
    opener = gzip.open if str(p).lower().endswith(".gz") else open
    partes: list[bytes] = []
    total = 0
    with opener(p, "rb") as f:
        while True:
            pedir = min(65536, MAX_CSV_UNCOMPRESSED_BYTES - total + 1)
            bloque = f.read(pedir)
            if not bloque:
                break
            total += len(bloque)
            if total > MAX_CSV_UNCOMPRESSED_BYTES:
                max_mb = MAX_CSV_UNCOMPRESSED_BYTES / (1024 * 1024)
                raise ErrorTamanoArchivo(f"CSV descomprimido supera el límite de {max_mb:.0f} MB.")
            partes.append(bloque)
    texto = b"".join(partes).decode("utf-8", errors="replace")
    return _leer_telemetria_stream(io.StringIO(texto, newline=""), p.name)


def leer_telemetria_csv_bytes(datos: bytes, nombre: str = "telemetria.csv") -> dict[str, Any]:
    """Lee un CSV o `.csv.gz` de telemetría directamente en memoria (sin escribir en disco) con tope de expansión."""
    crudo = (
        descomprimir_gzip_limitado(datos, MAX_CSV_UNCOMPRESSED_BYTES, etiqueta="CSV")
        if (datos[:2] == b"\x1f\x8b" or nombre.lower().endswith(".gz"))
        else datos
    )
    if len(crudo) > MAX_CSV_UNCOMPRESSED_BYTES:
        max_mb = MAX_CSV_UNCOMPRESSED_BYTES / (1024 * 1024)
        raise ErrorTamanoArchivo(f"CSV supera el límite de {max_mb:.0f} MB.")
    texto = crudo.decode("utf-8", errors="replace")
    return _leer_telemetria_stream(io.StringIO(texto, newline=""), nombre)
