"""Pruebas de integración sobre los archivos reales del taller (sólo lectura)."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

from replix_check.diagnostico_cuello import diagnosticar
from replix_check.laminadores.orca import analizar_gcode_orca
from replix_check.telemetria_csv import leer_telemetria_csv

_FIX_DIR = os.environ.get("REPLIX_CHECK_FIXTURES_DIR", "")
_CSV_DIR = os.environ.get("REPLIX_CHECK_RAW_CSV_DIR", "")
GCODE_SP0001 = Path(_FIX_DIR) / "ad683fc15bb6a5a8_max_flow_v3.gcode.gz" if _FIX_DIR else Path("__sin_fixture__")
CSV_SP0001 = Path(_CSV_DIR) / "JOB_CC2_20261117_103303_max_flow_v3.csv.gz" if _CSV_DIR else Path("__sin_fixture__")
GCODE_RIN = Path(_FIX_DIR) / "ac079df599c8850b_pruebacorta_rin.gcode.gz" if _FIX_DIR else Path("__sin_fixture__")
CSV_GLOW = Path(_CSV_DIR) / "JOB_CC2_20261120_185522_max_flow.csv.gz" if _CSV_DIR else Path("__sin_fixture__")


class TestMuestrasReales(unittest.TestCase):
    @unittest.skipUnless(GCODE_SP0001.exists() and CSV_SP0001.exists(), "Requiere muestras reales locales")
    def test_sp0001_asa_260c_completo(self):
        an = analizar_gcode_orca(GCODE_SP0001)
        tel = leer_telemetria_csv(CSV_SP0001)
        res = diagnosticar(
            an,
            telemetria=tel,
            hardware={
                "impresora": "Elegoo CC2",
                "boquilla_material": "acero_endurecido",
                "material": "Polymaker PolyLite ASA (SP-0001)",
                "temp_min_c": 230,
                "temp_max_c": 260,
                "flujo_perfil_normal_mm3s": 19.0,
            },
            medicion={"altura_mm": 9.7},
        )
        self.assertTrue(res["prueba"]["reconocida"])
        self.assertEqual(res["prueba"]["tipo"], "FLUJO_MAXIMO")
        self.assertAlmostEqual(res["flujo"]["tope_sano_mm3s"], 26.62, places=2)
        self.assertEqual(res["flujo"]["calidad_mm3s"], 18.6)
        self.assertEqual(res["flujo"]["velocidad_mm3s"], 22.9)
        self.assertEqual(res["componentes"]["calentador"]["estado"], "OK")
        self.assertEqual(res["cuello_botella"]["tipo"], "ZONA_FUSION_BOQUILLA")
        codigos = [a["codigo"] for a in res["semaforo_prevuelo"]["avisos"]]
        self.assertIn("BOQUILLA_CAPA1_FUERA_RANGO", codigos)
        self.assertTrue(res["grafica_termica"]["disponible"])
        self.assertGreater(len(res["grafica_termica"]["puntos"]), 20)

    @unittest.skipUnless(GCODE_RIN.exists(), "Requiere muestra real de pieza normal")
    def test_pieza_normal_rin_no_falsa_prueba(self):
        an = analizar_gcode_orca(GCODE_RIN)
        res = diagnosticar(an, hardware={"boquilla_material": "acero_endurecido"})
        self.assertFalse(res["prueba"]["reconocida"])
        self.assertEqual(res["capa_evaluacion"], "CAPA_1_SOLO_GCODE")
        self.assertEqual(res["cuello_botella"]["tipo"], "SOLO_PREVUELO")
        self.assertIsNotNone(res["flujo"]["flujo_pico_p98_gcode_mm3s"])

    @unittest.skipUnless(CSV_GLOW.exists(), "Requiere CSV real PLA Glow")
    def test_lectura_csv_pla_glow_real(self):
        tel = leer_telemetria_csv(CSV_GLOW)
        self.assertTrue(tel["disponible"])
        self.assertGreater(tel["filas_imprimiendo"], 50)
        self.assertIsNotNone(tel["boquilla_cuerpo_med_c"])


if __name__ == "__main__":
    unittest.main()
