"""Lector puro de telemetría CSV / CSV.GZ (Replix Core y formatos compatibles).

Sólo lectura, biblioteca estándar de Python. No inventa lecturas faltantes:
si una columna no viene o está vacía, queda como None.
"""

from __future__ import annotations

import csv
import gzip
import io
import math
import statistics
from datetime import datetime
from pathlib import Path
from typing import Any, TextIO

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
    total_filas = 0
    sesion_id: str | None = None
    machine_key: str | None = None
    tuvo_pausa = False
    estado_final_csv: str | None = None

    lector = csv.DictReader(f)
    for fila in lector:
        total_filas += 1
        if sesion_id is None:
            sesion_id = _valor_columna(fila, ("Session_Id", "session_id"))
        if machine_key is None:
            machine_key = _valor_columna(fila, ("Machine_Key", "machine_key"))

        estado_raw = (_valor_columna(fila, ("Status", "status")) or "").strip()
        estado_low = estado_raw.lower()
        if "paus" in estado_low:
            tuvo_pausa = True
        if estado_low not in ESTADOS_IMPRESION:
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
        capa = _a_int(_valor_columna(fila, ("Current_Layer", "current_layer", "Layer", "layer")))
        progreso = _a_float(_valor_columna(fila, ("Progress", "progress")))

        filas_activas.append({
            "ts": ts,
            "boq_real": boq_real,
            "boq_obj": boq_obj,
            "cama_real": cama_real,
            "cama_obj": cama_obj,
            "camara_real": camara_real,
            "capa": capa,
            "progreso": progreso,
        })

    if not filas_activas:
        return {
            "disponible": False,
            "archivo": nombre,
            "motivo": "Sin filas en estado Imprimiendo/RUNNING.",
            "total_filas": total_filas,
        }

    # Filtrar filas con capa >= 1 para tramo de impresión real (excluye precalentamiento previo a capa 1)
    con_capa = [r for r in filas_activas if r["capa"] is not None and r["capa"] >= 1]
    tramo_impresion = con_capa if len(con_capa) >= 10 else filas_activas

    ts_validos = [r["ts"] for r in tramo_impresion if r["ts"] is not None]
    duracion_activa_s = round(max(ts_validos) - min(ts_validos), 1) if len(ts_validos) >= 2 else None

    # Estabilidad térmica en cuerpo (capa >= 2 si hay capas, excluyendo rampa inicial)
    tramo_cuerpo = [r for r in tramo_impresion if (r["capa"] is None or r["capa"] >= 2)]
    if not tramo_cuerpo:
        tramo_cuerpo = tramo_impresion

    errores_boq: list[float] = []
    temps_boq: list[float] = []
    objs_boq: list[float] = []
    errores_cama: list[float] = []
    camara_vals: list[float] = []

    # Detectar caída térmica sostenida (boq_real <= boq_obj - 3.0 durante >= 30 s)
    caida_inicio_ts: float | None = None
    caida_inicio_capa: int | None = None
    caida_max_duracion_s = 0.0
    caida_peor_delta_c = 0.0
    caida_detectada_capa: int | None = None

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

    for r in tramo_cuerpo:
        ts_actual = r["ts"]
        if ts_actual is not None and ts_anterior is not None and (ts_actual - ts_anterior) > HUECO_PAUSA_MAX_S:
            caida_inicio_ts = None
            caida_inicio_capa = None
        if ts_actual is not None:
            ts_anterior = ts_actual

        if r["camara_real"] is not None and r["camara_real"] > 0:
            camara_vals.append(r["camara_real"])

        br, bo = r["boq_real"], r["boq_obj"]
        if bo is not None and bo > 0:
            if ultimo_boq_obj is not None and abs(bo - ultimo_boq_obj) >= 0.5:
                ts_cambio_boq_obj = r["ts"]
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
                    if abs(delta) > oscilacion_boq_max_c:
                        oscilacion_boq_max_c = abs(delta)
                if not en_transicion and delta <= -3.0:
                    if caida_inicio_ts is None and r["ts"] is not None:
                        caida_inicio_ts = r["ts"]
                        caida_inicio_capa = r["capa"]
                    if delta < caida_peor_delta_c:
                        caida_peor_delta_c = delta
                    if caida_inicio_ts is not None and r["ts"] is not None:
                        dur = r["ts"] - caida_inicio_ts
                        if dur > caida_max_duracion_s:
                            caida_max_duracion_s = dur
                        if dur >= 30.0 and caida_detectada_capa is None:
                            caida_detectada_capa = caida_inicio_capa
                else:
                    caida_inicio_ts = None
                    caida_inicio_capa = None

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

    # Resumen por capa (para gráfica y cruce con escalones de flujo)
    por_capa_acc: dict[int, dict[str, Any]] = {}
    for r in con_capa:
        c = r["capa"]
        if c is None:
            continue
        bucket = por_capa_acc.setdefault(c, {"boq": [], "obj": [], "ts": []})
        if r["boq_real"] is not None:
            bucket["boq"].append(r["boq_real"])
        if r["boq_obj"] is not None and r["boq_obj"] > 0:
            bucket["obj"].append(r["boq_obj"])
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
        serie_capas.append({
            "capa": c,
            "boq_real_med_c": real_med,
            "boq_real_min_c": real_min,
            "boq_obj_c": obj_med,
            "delta_c": round(real_med - obj_med, 2) if obj_med is not None else None,
        })

    progresos_validos = [r["progreso"] for r in tramo_impresion if r["progreso"] is not None]
    progreso_max_pct = round(max(progresos_validos), 1) if progresos_validos else None

    return {
        "disponible": True,
        "archivo": nombre,
        "session_id": sesion_id,
        "machine_key": machine_key,
        "total_filas": total_filas,
        "filas_imprimiendo": len(filas_activas),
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
        "serie_capas": serie_capas,
    }


def leer_telemetria_csv(ruta: str | Path) -> dict[str, Any]:
    """Lee un CSV/CSV.GZ de telemetría en disco y calcula métricas reales por capa y sesión."""
    p = Path(ruta)
    opener = gzip.open if str(p).lower().endswith(".gz") else open
    with opener(p, "rt", encoding="utf-8", errors="ignore", newline="") as f:
        return _leer_telemetria_stream(f, p.name)


def leer_telemetria_csv_bytes(datos: bytes, nombre: str = "telemetria.csv") -> dict[str, Any]:
    """Lee un CSV o `.csv.gz` de telemetría directamente en memoria (sin escribir en disco)."""
    crudo = gzip.decompress(datos) if (datos[:2] == b"\x1f\x8b" or nombre.lower().endswith(".gz")) else datos
    texto = crudo.decode("utf-8", errors="ignore")
    return _leer_telemetria_stream(io.StringIO(texto, newline=""), nombre)
