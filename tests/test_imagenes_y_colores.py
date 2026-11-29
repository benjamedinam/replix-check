"""Pruebas de extracción de colores (1 a 16) y resolución local de imagen de impresora."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from replix_check.diagnostico_cuello import diagnosticar
from replix_check.imagenes_impresora import buscar_imagen_impresora
from replix_check.laminadores.base import extraer_colores_filamento
from replix_check.laminadores.orca import analizar_gcode_orca
from replix_check.reporte_html import generar_reporte_html

_PAYLOADS_DIR = os.environ.get("REPLIX_CHECK_PAYLOADS_DIR", "")
GCODE_4_COLORES_CC2 = Path(_PAYLOADS_DIR) / "ec747431a5fcb97c_piecitas_sensor_cc2.gcode.gz" if _PAYLOADS_DIR else Path("__sin_fixture__")
ORCA_PERFILES = Path(r"C:\Program Files\OrcaSlicer\resources\profiles")


class TestImagenesYColores(unittest.TestCase):
    def test_extraer_colores_1_4_y_tope_16(self):
        self.assertEqual(extraer_colores_filamento({"filament_colour": "#000000"}), ["#000000"])
        self.assertEqual(
            extraer_colores_filamento({"filament_colour": "#000000;#000000;#ec0000;#f4e2c1;"}),
            ["#000000", "#000000", "#EC0000", "#F4E2C1"],
        )
        # Expande formato corto #ABC y limita a 16 colores
        veinte = ";".join(f"#{i:02x}88aa" for i in range(20))
        res16 = extraer_colores_filamento({"filament_colour": veinte})
        self.assertEqual(len(res16), 16)
        self.assertEqual(extraer_colores_filamento({"filament_colour": "#f0a"}), ["#FF00AA"])
        self.assertEqual(extraer_colores_filamento({}), [])

    def test_buscar_imagen_local_y_respaldo_svg(self):
        # Crea un directorio temporal simulando perfiles de OrcaSlicer con un PNG mínimo válido
        png_1x1 = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
            b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
            b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp) / "Elegoo"
            carpeta.mkdir(parents=True)
            cover = carpeta / "Elegoo Centauri Carbon 2_cover.png"
            cover.write_bytes(png_1x1)

            encontrado = buscar_imagen_impresora("Elegoo CC2", rutas_busqueda=(Path(tmp),))
            self.assertTrue(encontrado["disponible"])
            self.assertEqual(encontrado["origen"], "ORCASLICER_LOCAL")
            self.assertEqual(encontrado["archivo"], "Elegoo Centauri Carbon 2_cover.png")
            self.assertTrue(encontrado["data_uri"].startswith("data:image/png;base64,"))

            desconocida = buscar_imagen_impresora("Impresora Inventada XYZ", rutas_busqueda=(Path(tmp),))
            self.assertFalse(desconocida["disponible"])
            self.assertEqual(desconocida["origen"], "SVG_RESPALDO")

    @unittest.skipUnless(ORCA_PERFILES.exists(), "Requiere OrcaSlicer instalado localmente")
    def test_detecta_cover_real_cc2_en_orcaslicer_local(self):
        img = buscar_imagen_impresora("Elegoo CC2")
        self.assertTrue(img["disponible"])
        self.assertEqual(img["origen"], "ORCASLICER_LOCAL")
        self.assertIn("Centauri Carbon 2", img["archivo"])
        self.assertTrue(img["data_uri"].startswith("data:image/png;base64,"))

    @unittest.skipUnless(GCODE_4_COLORES_CC2.exists(), "Requiere G-code real de 4 colores de CC2")
    def test_gcode_real_4_colores_incrusta_colores_e_imagen_offline(self):
        an = analizar_gcode_orca(GCODE_4_COLORES_CC2)
        self.assertEqual(
            an["meta"]["colores_filamento"],
            ["#000000", "#000000", "#EC0000", "#F4E2C1"],
        )
        img = buscar_imagen_impresora(an["meta"].get("modelo_impresora_gcode") or "Elegoo CC2")
        res = diagnosticar(an, hardware={"imagen_impresora": img})
        self.assertEqual(res["contexto"]["colores_origen"], "G-CODE")
        self.assertEqual(len(res["contexto"]["colores_filamento"]), 4)
        html = generar_reporte_html(res, tema_inicial="macos27-dark")
        self.assertIn("#EC0000", html)
        self.assertIn("#F4E2C1", html)
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)
        if img["disponible"]:
            self.assertIn("data:image/png;base64,", html)


if __name__ == "__main__":
    unittest.main()
