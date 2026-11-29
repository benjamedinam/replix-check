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
        description="Replix Check v0.1 — Diagnóstico abierto de impresoras 3D basado en datos medidos (sólo lectura).",
    )
    p.add_argument("--version", action="version", version=f"replix-check {__version__}")
    p.add_argument("--gcode", help="Ruta al archivo .gcode o .gcode.gz de OrcaSlicer.")
    p.add_argument("--orca", action="store_true", help="Modo script de posprocesado de OrcaSlicer (toma el último argumento como .gcode, sólo lectura).")
    p.add_argument("--csv", help="Ruta opcional al CSV / CSV.GZ de telemetría real (Capa 2).")
    p.add_argument("--altura-mm", type=float, default=None, help="Altura en mm medida con vernier donde empezó la falla (pruebas de flujo máximo).")
    p.add_argument("--tope-sano", type=float, default=None, help="Tope sano en mm³/s si ya se conoce (alternativo a --altura-mm).")
    p.add_argument("--flujo-perfil", type=float, default=None, help="Flujo pico en mm³/s de tu perfil normal para comparar contra el tope.")
    p.add_argument("--impresora", default=None, help="Nombre declarado de la impresora (ej. 'Elegoo CC2').")
    p.add_argument("--boquilla-mm", type=float, default=None, help="Diámetro de boquilla declarado (ej. 0.4).")
    p.add_argument("--boquilla-material", default=None, help="Material de boquilla declarado (laton | acero_endurecido | alto_flujo).")
    p.add_argument("--material", default=None, help="Filamento declarado (ej. 'Polymaker PolyLite ASA').")
    p.add_argument("--temp-min", type=float, default=None, help="Temperatura mínima recomendada por fabricante (°C).")
    p.add_argument("--temp-max", type=float, default=None, help="Temperatura máxima recomendada por fabricante (°C).")
    p.add_argument("--colores", default=None, help="Colores hex opcionales separados por coma (1 a 16, ej. '#000000,#EC0000,#38BDF8').")
    p.add_argument("--imagen-impresora", default=None, help="Ruta opcional a PNG/SVG de la impresora (si no se da, busca en OrcaSlicer local).")
    p.add_argument("--tema", default="win11-dark", choices=("win11-dark", "win11-light", "macos27-dark", "macos27-light", "orca-dark", "orca-light"), help="Tema inicial del reporte HTML.")
    p.add_argument("--salida", default=None, help="Ruta del archivo HTML de salida.")
    p.add_argument("--json", dest="salida_json", default=None, help="Ruta opcional para guardar resultado.json.")
    p.add_argument("--abrir", action="store_true", help="Abrir el reporte HTML en el navegador al terminar.")
    p.add_argument("posicion", nargs="*", help="Ruta de G-code cuando OrcaSlicer invoca el script de posprocesado.")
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
