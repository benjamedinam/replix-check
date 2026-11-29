"""Pruebas del generador HTML offline y sus 6 temas."""

from __future__ import annotations

import unittest

from replix_check.diagnostico_cuello import diagnosticar
from replix_check.reporte_html import TEMAS_VALIDOS, generar_reporte_html


class TestReporteHtml(unittest.TestCase):
    def _resultado_minimo(self):
        an = {
            "meta": {
                "archivo": "test</script><img src=x>.gcode",
                "sha256_16": "abcdef0123456789",
                "laminador": {"nombre": "OrcaSlicer", "version": "2.5.1"},
                "boquilla_diametro_mm": 0.4,
                "altura_capa_mm": 0.2,
                "material_perfil": "PLA",
                "claves_ocultadas": [],
            },
            "prueba_calibracion": {"reconocida": False, "tipo": None, "escalones": []},
            "total_capas_gcode": 10,
            "z_max_mm": 2.0,
            "duracion_planeada_s": 120.0,
            "boquilla_capa1_gcode_c": 210.0,
            "boquilla_cuerpo_gcode_c": 205.0,
            "flujo_pico_p98_mm3s": 14.0,
            "capas_plan": [],
        }
        return diagnosticar(an)

    def test_todos_los_6_temas_generan_html_offline_y_seguro(self):
        res = self._resultado_minimo()
        self.assertEqual(len(TEMAS_VALIDOS), 6)
        for tema in TEMAS_VALIDOS:
            html = generar_reporte_html(res, tema_inicial=tema)
            self.assertIn("<!DOCTYPE html>", html)
            # Cero CDN externos (100% offline)
            self.assertNotIn("https://", html)
            self.assertNotIn("http://", html)
            # Escapa </script> en nombres maliciosos
            self.assertNotIn("</script><img", html)
            # Contiene el layout Bento unificado y los selectores de los 6 temas
            self.assertIn('id="app-shell"', html)
            self.assertIn('id="b-macos27"', html)
            self.assertIn('id="b-win11"', html)
            self.assertIn('id="b-orca"', html)
            self.assertIn('id="b-light"', html)
            self.assertIn('id="b-dark"', html)
            # Soporte real EN / ES, guía interactiva, PDF, Comunidad y escape XSS
            self.assertIn("const I18N", html)
            self.assertIn("traducirTextoDinamico", html)
            self.assertIn("function escHtml(", html)
            self.assertIn("guide-panel", html)
            self.assertIn("community-panel", html)
            self.assertIn("print-sheet", html)
            self.assertIn("quick-chips", html)
            self.assertIn("pipe-tip", html)
            self.assertIn("@3dreplix", html)
            self.assertIn("benjamin@3dreplix.com", html)
            self.assertIn("3dreplix.com", html)
            self.assertIn("3DREPLIX®", html)
            self.assertIn("Replix Core", html)
            self.assertIn("Cuautitlán Izcalli", html)
            self.assertIn("brand-mark", html)
            self.assertIn("grafica_flujo_capas", html)
            # Sin botones de demo de colores (4c/16c) ni escaneo de %TEMP%
            self.assertNotIn("b-c-16", html)
            self.assertNotIn("detectar_slice", html)

    def test_colores_invalidos_se_filtran_en_diagnostico(self):
        res = self._resultado_minimo()
        an = {
            "meta": {
                "archivo": "x.gcode",
                "sha256_16": "1234567890abcdef",
                "laminador": {"nombre": "OrcaSlicer", "version": "2.5.2"},
                "claves_ocultadas": [],
            },
            "prueba_calibracion": {"reconocida": False, "tipo": None, "escalones": []},
            "total_capas_gcode": 2,
            "capas_plan": [],
        }
        res_xss = diagnosticar(
            an,
            hardware={
                "colores_filamento": ["#EC0000", '#000000" onclick="alert(1)', "#0f0"],
                "boquilla_material": '"><img src=x onerror=alert(1)>',
            },
        )
        # B2: sólo hex estrictos sobreviven en colores_filamento
        self.assertEqual(res_xss["contexto"]["colores_filamento"], ["#EC0000", "#00FF00"])
        self.assertIsNotNone(res)


if __name__ == "__main__":
    unittest.main()
