"""Interfaz de línea de comandos de Replix Check v0.1 (incluye puente `--orca`)."""

from __future__ import annotations

import argparse
import json
import sys
import webbrowser
from pathlib import Path

from replix_check import __version__
from replix_check.diagnostico_cuello import diagnosticar
from replix_check.imagenes_impresora import buscar_imagen_impresora
from replix_check.laminadores.orca import analizar_gcode_orca
from replix_check.reporte_html import generar_reporte_html
from replix_check.telemetria_csv import leer_telemetria_csv


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="replix-check",
        description="Replix Check: read-only G-code pre-flight, Max Flowrate caliper, and telemetry comparison for OrcaSlicer.",
    )
    p.add_argument("--version", action="version", version=f"replix-check {__version__}")
    p.add_argument("--gcode", help="Path to an OrcaSlicer .gcode or .gcode.gz file.")
    p.add_argument("--orca", action="store_true", help="OrcaSlicer post-processing mode (reads the last positional argument as .gcode, read-only).")
    p.add_argument("--csv", help="Optional path to a real printer telemetry .csv or .csv.gz file.")
    p.add_argument("--height-mm", "--altura-mm", dest="altura_mm", type=float, default=None, help="Caliper-measured failure height in mm for Max Flowrate prints.")
    p.add_argument("--clean-ceiling", "--tope-sano", dest="tope_sano", type=float, default=None, help="Known clean volumetric ceiling in mm³/s (alternative to --height-mm).")
    p.add_argument("--measured-flow", "--flujo-medido", dest="flujo_medido", type=float, default=None, help="Measured safe volumetric flow ceiling in mm³/s for operational margin calculation on any print.")
    p.add_argument("--profile-flow", "--flujo-perfil", dest="flujo_perfil", type=float, default=None, help="Normal profile max_volumetric_speed in mm³/s for reference.")
    p.add_argument("--printer", "--impresora", dest="impresora", default=None, help="Declared printer name (e.g. 'Elegoo Centauri Carbon 2').")
    p.add_argument("--nozzle-mm", "--boquilla-mm", dest="boquilla_mm", type=float, default=None, help="Declared nozzle diameter in mm (e.g. 0.4).")
    p.add_argument("--nozzle-material", "--boquilla-material", dest="boquilla_material", default=None, help="Declared nozzle material (brass | hardened_steel | high_flow).")
    p.add_argument("--material", default=None, help="Declared filament name (e.g. 'Polymaker PolyLite ASA').")
    p.add_argument("--temp-min", type=float, default=None, help="Filament manufacturer minimum nozzle temperature (°C).")
    p.add_argument("--temp-max", type=float, default=None, help="Filament manufacturer maximum nozzle temperature (°C).")
    p.add_argument("--colors", "--colores", dest="colores", default=None, help="Optional comma-separated hex filament colors (1 to 16).")
    p.add_argument("--printer-image", "--imagen-impresora", dest="imagen_impresora", default=None, help="Optional path to printer PNG/SVG.")
    p.add_argument("--theme", "--tema", dest="tema", default="macos27-dark", choices=("win11-dark", "win11-light", "macos27-dark", "macos27-light", "orca-dark", "orca-light"), help="Initial HTML report theme.")
    p.add_argument("--output", "--salida", dest="salida", default=None, help="Output HTML file path.")
    p.add_argument("--json", dest="salida_json", default=None, help="Optional path to save resultado.json.")
    p.add_argument("--open", "--abrir", dest="abrir", action="store_true", help="Open the HTML report in the default browser.")
    p.add_argument("posicion", nargs="*", help="G-code path when invoked from OrcaSlicer post-processing.")
    return p


def ejecutar(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    ruta_gcode = args.gcode or (args.posicion[-1] if args.posicion else None)
    if not ruta_gcode:
        parser.error("Debes pasar --gcode <archivo.gcode> (o usarlo con --orca desde OrcaSlicer).")

    p_gcode = Path(ruta_gcode)
    if not p_gcode.exists():
        print(f"Error: no existe el archivo G-code: {p_gcode}", file=sys.stderr)
        return 2

    analisis = analizar_gcode_orca(p_gcode)
    telemetria = leer_telemetria_csv(args.csv) if args.csv else None

    modelo_busqueda = args.impresora or (analisis.get("meta") or {}).get("modelo_impresora_gcode")
    imagen_imp = buscar_imagen_impresora(modelo_busqueda, ruta_manual=args.imagen_impresora)
    colores_cli = [c.strip() for c in args.colores.split(",") if c.strip()] if args.colores else None

    hardware = {
        "impresora": args.impresora,
        "imagen_impresora": imagen_imp,
        "colores_filamento": colores_cli,
        "boquilla_diametro_mm": args.boquilla_mm,
        "boquilla_material": args.boquilla_material,
        "material": args.material,
        "temp_min_c": args.temp_min,
        "temp_max_c": args.temp_max,
        "flujo_perfil_normal_mm3s": args.flujo_perfil,
    }
    medicion = {
        "altura_mm": args.altura_mm,
        "tope_sano_mm3s": args.tope_sano,
        "techo_medido_mm3s": args.flujo_medido,
    }

    resultado = diagnosticar(analisis, telemetria=telemetria, hardware=hardware, medicion=medicion)

    if args.salida_json:
        p_json = Path(args.salida_json)
        p_json.parent.mkdir(parents=True, exist_ok=True)
        p_json.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")

    p_html = Path(args.salida) if args.salida else p_gcode.with_name(f"replix_check_{p_gcode.stem.replace('.gcode', '')}.html")
    p_html.parent.mkdir(parents=True, exist_ok=True)
    html_str = generar_reporte_html(resultado, tema_inicial=args.tema)
    p_html.write_text(html_str, encoding="utf-8")

    print(f"Replix Check v{__version__} · {resultado['capa_evaluacion']}")
    print(f"  Archivo: {resultado['contexto']['archivo_gcode']} ({resultado['contexto']['sha256_16']})")
    print(f"  Diagnóstico: {resultado['cuello_botella']['titulo']}")
    if resultado["flujo"]["tope_sano_mm3s"] is not None:
        print(
            f"  Flujo -> Tope sano: {resultado['flujo']['tope_sano_mm3s']} mm³/s | "
            f"Calidad (70%): {resultado['flujo']['calidad_mm3s']} | "
            f"Velocidad (86%): {resultado['flujo']['velocidad_mm3s']}"
        )
    print(f"  Reporte HTML: {p_html}")

    if args.abrir or args.orca:
        webbrowser.open(p_html.resolve().as_uri())

    return 0


def main() -> None:
    raise SystemExit(ejecutar())


if __name__ == "__main__":
    main()
