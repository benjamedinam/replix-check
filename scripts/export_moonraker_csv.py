#!/usr/bin/env python3
"""Minimal standalone Moonraker/Klipper telemetry logger for Replix Check.

Polls a local Moonraker instance over HTTP using only the Python standard library
and writes a CSV file compatible with Replix Check (`Options -> Attach print CSV`).

Live polling records the full print from start to finish (including
`virtual_sdcard.file_position` for byte-exact G-code layer alignment), without
being limited to Moonraker's default ~20 min `/server/temperature_store` buffer.
Note: network drops, starting late, or overlapping print sessions can still
leave gaps or mix samples if the logger is interrupted or not restarted per job.

This script is completely separate from the OrcaSlicer plugin (the plugin itself
has zero network calls and stays 100% offline).

Usage:
    python scripts/export_moonraker_csv.py --host 192.168.1.50 --output print_log.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CSV_HEADERS = (
    "Timestamp",
    "Status",
    "Nozzle_Real",
    "Nozzle_Target",
    "Bed_Real",
    "Bed_Target",
    "Chamber_Real",
    "Current_Layer",
    "Progress",
    "File_Position",
)


def _query_moonraker(base_url: str, chamber_sensor: str | None, timeout: float = 4.0) -> dict:
    objects = ["extruder", "heater_bed", "print_stats", "virtual_sdcard"]
    if chamber_sensor:
        objects.append(chamber_sensor)
    qs = "&".join(urllib.parse.quote(obj, safe="") for obj in objects)
    url = f"{base_url.rstrip('/')}/printer/objects/query?{qs}"
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return (data.get("result") or {}).get("status") or {}


def _extract_row(status: dict, chamber_sensor: str | None) -> list[str]:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    ext = status.get("extruder") or {}
    bed = status.get("heater_bed") or {}
    ps = status.get("print_stats") or {}
    vsd = status.get("virtual_sdcard") or {}
    info = ps.get("info") or {}
    ch = status.get(chamber_sensor) if chamber_sensor else {}
    if not isinstance(ch, dict):
        ch = {}

    state_raw = str(ps.get("state") or "").lower()
    state_map = {"printing": "RUNNING", "paused": "PAUSED", "complete": "COMPLETE", "cancelled": "CANCELLED"}
    st = state_map.get(state_raw, state_raw.upper() or "IDLE")

    prog = vsd.get("progress")
    prog_pct = f"{float(prog) * 100.0:.1f}" if prog is not None else ""
    layer = info.get("current_layer")
    ch_temp = ch.get("temperature")
    file_pos = vsd.get("file_position")
    file_pos_txt = ""
    if file_pos is not None and not isinstance(file_pos, bool):
        try:
            file_pos_txt = str(int(file_pos))
        except (TypeError, ValueError):
            file_pos_txt = ""

    def _f(val) -> str:
        return f"{float(val):.2f}" if val is not None else ""

    return [
        ts,
        st,
        _f(ext.get("temperature")),
        _f(ext.get("target")),
        _f(bed.get("temperature")),
        _f(bed.get("target")),
        _f(ch_temp),
        str(int(layer)) if layer is not None else "",
        prog_pct,
        file_pos_txt,
    ]


def _normalizar_base_url(host: str, port: int) -> str:
    h = host.strip()
    if h.startswith(("http://", "https://")):
        return h.rstrip("/")
    parsed = urllib.parse.urlsplit(f"http://{h}")
    return f"http://{h}".rstrip("/") if parsed.port is not None else f"http://{h}:{port}"


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Record Klipper/Moonraker print telemetry to a Replix Check CSV. "
            "Live polling saves the complete print (including File_Position for G-code layer alignment) "
            "instead of relying on Moonraker's default ~20 min /server/temperature_store buffer."
        ),
    )
    parser.add_argument("--host", required=True, help="Moonraker host or URL (e.g. 192.168.1.50 or http://voron.local:7125)")
    parser.add_argument("--port", type=int, default=7125, help="Moonraker port when --host has no scheme/port (default: 7125)")
    parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds (default: 2.0)")
    parser.add_argument("--chamber-sensor", default=None, help="Optional Klipper object name (e.g. 'temperature_sensor chamber')")
    parser.add_argument("--output", "-o", default="moonraker_telemetry.csv", help="Output CSV path")
    parser.add_argument("--stop-when-done", action="store_true", help="Exit automatically when print state leaves printing/paused")
    args = parser.parse_args()

    base_url = _normalizar_base_url(args.host, args.port)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Logging from {base_url} -> {out_path} every {args.interval}s (Ctrl+C to stop)")
    seen_active = False

    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_HEADERS)
        try:
            while True:
                try:
                    status = _query_moonraker(base_url, args.chamber_sensor)
                    row = _extract_row(status, args.chamber_sensor)
                    writer.writerow(row)
                    f.flush()
                    if row[1] in ("RUNNING", "PAUSED"):
                        seen_active = True
                    elif args.stop_when_done and seen_active and row[1] in ("COMPLETE", "CANCELLED", "STANDBY", "ERROR"):
                        print(f"Print finished with state {row[1]}. Saved {out_path}")
                        return 0
                except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                    print(f"Warning: query failed ({exc})", file=sys.stderr)
                time.sleep(max(0.5, args.interval))
        except KeyboardInterrupt:
            print(f"\nStopped. Saved {out_path}")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
