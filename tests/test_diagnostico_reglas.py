"""Pruebas unitarias de las 6 reglas (R1–R6) y cero datos inventados en Replix Check."""

from __future__ import annotations

import unittest

from replix_check.diagnostico_cuello import diagnosticar
from replix_check.laminadores.base import ocultar_ajustes_sensibles


def _analisis_base(**extra):
    base = {
        "meta": {
            "archivo": "prueba.gcode",
            "sha256_16": "0123456789abcdef",
            "laminador": {"nombre": "OrcaSlicer", "version": "2.5.1"},
            "boquilla_diametro_mm": 0.4,
            "altura_capa_mm": 0.2,
            "cama_temp_c": 95.0,
            "camara_temp_c": None,
            "flujo_max_perfil_mm3s": 19.0,
            "material_perfil": "ASA",
            "nombre_perfil_filamento": "PolyLite ASA",
            "nombre_perfil_proceso": "NORMAL",
            "modelo_impresora_gcode": "Elegoo CC2",
            "claves_ocultadas": [],
        },
        "prueba_calibracion": {
            "reconocida": True,
            "tipo": "FLUJO_MAXIMO",
            "regla": "flujo_maximo_espiral_v1",
            "escalones": [
                {"n": 1, "valor": 18.0, "z_hasta": 2.0, "capa_desde": 2, "capa_hasta": 10},
                {"n": 2, "valor": 22.0, "z_hasta": 6.0, "capa_desde": 11, "capa_hasta": 25},
                {"n": 3, "valor": 26.6, "z_hasta": 9.4, "capa_desde": 26, "capa_hasta": 35},
                {"n": 4, "valor": 27.0, "z_hasta": 10.0, "capa_desde": 36, "capa_hasta": 40},
            ],
        },
        "total_capas_gcode": 40,
        "z_max_mm": 10.0,
        "duracion_planeada_s": 400.0,
        "boquilla_capa1_gcode_c": 265.0,
        "boquilla_cuerpo_gcode_c": 260.0,
        "flujo_pico_p98_mm3s": 26.8,
        "capas_plan": [],
    }
    base.update(extra)
    return base


class TestReglasDiagnostico(unittest.TestCase):
    def test_r1_laton_con_fibra_da_rojo(self):
        an = _analisis_base()
        an["meta"]["material_perfil"] = "PA-CF"
        res = diagnosticar(an, hardware={"boquilla_material": "laton"})
        self.assertEqual(res["semaforo_prevuelo"]["color"], "ROJO")
        codigos = [a["codigo"] for a in res["semaforo_prevuelo"]["avisos"]]
        self.assertIn("BOQUILLA_LATON_ABRASIVO", codigos)

    def test_r1_capa1_fuera_de_rango_avisa(self):
        an = _analisis_base()
        res = diagnosticar(an, hardware={"temp_min_c": 230, "temp_max_c": 260})
        codigos = [a["codigo"] for a in res["semaforo_prevuelo"]["avisos"]]
        self.assertIn("BOQUILLA_CAPA1_FUERA_RANGO", codigos)
        self.assertEqual(res["ajustes_orca"]["nozzle_temperature_initial_layer_recomendada"], 260)

    def test_r2_techos_70_y_86_y_sin_telemetria_no_inventa(self):
        an = _analisis_base()
        res = diagnosticar(an, telemetria=None, medicion={"altura_mm": 9.7})
        self.assertEqual(res["capa_evaluacion"], "CAPA_1_SOLO_GCODE")
        self.assertEqual(res["flujo"]["tope_sano_mm3s"], 26.6)
        self.assertEqual(res["flujo"]["calidad_mm3s"], 18.6)
        self.assertEqual(res["flujo"]["velocidad_mm3s"], 22.9)
        self.assertEqual(res["flujo"]["estado_perfil"], "SOBRADO")
        self.assertEqual(res["componentes"]["calentador"]["estado"], "NO_EVALUABLE")
        self.assertEqual(res["componentes"]["ritmo"]["estado"], "NO_EVALUABLE")

    def test_r3_caida_termica_sostenida_es_cuello_termico(self):
        an = _analisis_base()
        tel = {
            "disponible": True,
            "duracion_activa_s": 402.0,
            "tuvo_pausa": False,
            "boquilla_cuerpo_min_c": 255.1,
            "boquilla_cuerpo_max_c": 260.2,
            "boquilla_obj_med_c": 260.0,
            "boquilla_desvio_max_c": 4.9,
            "caida_termica_sostenida": True,
            "caida_peor_delta_c": -4.9,
            "caida_detectada_capa": 15,
            "camara_med_c": 48.0,
            "serie_capas": [],
        }
        res = diagnosticar(an, telemetria=tel, hardware={"boquilla_material": "acero_endurecido"}, medicion={"altura_mm": 5.5})
        self.assertEqual(res["cuello_botella"]["tipo"], "TERMICO_CALENTADOR")
        self.assertEqual(res["cuello_botella"]["regla"], "R3")
        self.assertIn("R3", res["reglas_disparadas"])
        self.assertIn("acero endurecido", res["componentes"]["calentador"]["detalle"])

    def test_r4_calentador_firme_y_ritmo_ok_es_zona_fusion(self):
        an = _analisis_base()
        tel = {
            "disponible": True,
            "duracion_activa_s": 401.0,
            "tuvo_pausa": False,
            "boquilla_cuerpo_min_c": 259.2,
            "boquilla_cuerpo_max_c": 260.3,
            "boquilla_obj_med_c": 260.0,
            "boquilla_desvio_max_c": 0.8,
            "caida_termica_sostenida": False,
            "caida_peor_delta_c": 0.0,
            "camara_med_c": 36.0,
            "serie_capas": [],
        }
        res = diagnosticar(an, telemetria=tel, hardware={"boquilla_material": "acero_endurecido"}, medicion={"altura_mm": 9.7})
        self.assertEqual(res["cuello_botella"]["tipo"], "ZONA_FUSION_BOQUILLA")
        self.assertEqual(res["cuello_botella"]["regla"], "R4")
        self.assertEqual(res["componentes"]["calentador"]["estado"], "OK")
        self.assertEqual(res["componentes"]["ritmo"]["estado"], "OK")
        # R6 también detecta cámara fría en ASA (36 < 45 °C)
        self.assertIn("R6", res["reglas_disparadas"])

    def test_r5_ritmo_lento_detecta_cuello_cinematico(self):
        an = _analisis_base()
        an["prueba_calibracion"] = {"reconocida": False, "tipo": None, "escalones": []}
        tel = {
            "disponible": True,
            "duracion_activa_s": 460.0,  # 400 / 460 = 0.87 (< 0.95)
            "tuvo_pausa": False,
            "boquilla_cuerpo_min_c": 259.5,
            "boquilla_cuerpo_max_c": 260.3,
            "boquilla_obj_med_c": 260.0,
            "boquilla_desvio_max_c": 0.5,
            "caida_termica_sostenida": False,
            "camara_med_c": 50.0,
            "serie_capas": [],
        }
        res = diagnosticar(an, telemetria=tel)
        self.assertEqual(res["cuello_botella"]["tipo"], "RITMO_EJES")
        self.assertEqual(res["cuello_botella"]["regla"], "R5")

    def test_oculta_claves_sensibles(self):
        limpios, ocultadas = ocultar_ajustes_sensibles({
            "nozzle_temperature": "260",
            "printhost_apikey": "secreto123",
            "wifi_password": "clave",
        })
        self.assertEqual(limpios["nozzle_temperature"], "260")
        self.assertEqual(limpios["printhost_apikey"], "[oculto por Replix]")
        self.assertEqual(ocultadas, ["printhost_apikey", "wifi_password"])

    def test_r1_5_salto_termico_capa1_cuerpo(self):
        an = _analisis_base(boquilla_capa1_gcode_c=265.0, boquilla_cuerpo_gcode_c=245.0)
        res = diagnosticar(an)
        codigos = [a["codigo"] for a in res["semaforo_prevuelo"]["avisos"]]
        self.assertIn("SALTO_TERMICO_C1_C2", codigos)

    def test_r1_6_pa_alto_solo_cuando_esta_activo(self):
        an_on = _analisis_base()
        an_on["meta"]["pa_habilitado"] = "1"
        an_on["meta"]["pa_valor"] = 0.35
        res_on = diagnosticar(an_on)
        self.assertIn("PA_ALTO_POSIBLE_BOWDEN", [a["codigo"] for a in res_on["semaforo_prevuelo"]["avisos"]])

        an_off = _analisis_base()
        an_off["meta"]["pa_habilitado"] = "0"
        an_off["meta"]["pa_valor"] = 0.35
        res_off = diagnosticar(an_off)
        self.assertNotIn("PA_ALTO_POSIBLE_BOWDEN", [a["codigo"] for a in res_off["semaforo_prevuelo"]["avisos"]])

    def test_r1_7_ventilador_alto_en_asa_y_apagado_en_pla(self):
        an_asa = _analisis_base()
        an_asa["meta"]["material_perfil"] = "ASA"
        an_asa["meta"]["fan_max_pct"] = 70.0
        res_asa = diagnosticar(an_asa)
        self.assertIn("VENTILADOR_ALTO_TECNICO", [a["codigo"] for a in res_asa["semaforo_prevuelo"]["avisos"]])

        an_pla = _analisis_base()
        an_pla["meta"]["material_perfil"] = "PLA"
        an_pla["meta"]["nombre_perfil_filamento"] = "Generic PLA"
        an_pla["meta"]["fan_max_pct"] = 0.0
        res_pla = diagnosticar(an_pla)
        self.assertIn("VENTILADOR_APAGADO_PLA", [a["codigo"] for a in res_pla["semaforo_prevuelo"]["avisos"]])

    def test_r1_8_pico_flujo_cerca_techo_en_pieza_normal(self):
        an = _analisis_base()
        an["prueba_calibracion"] = {"reconocida": False, "tipo": None, "escalones": []}
        an["meta"]["flujo_max_perfil_mm3s"] = 23.0
        an["capas_plan"] = [
            {"capa": 1, "z_mm": 0.2, "flujo_pico_mm3s": 9.5},
            {"capa": 2, "z_mm": 0.4, "flujo_pico_mm3s": 21.8},
            {"capa": 3, "z_mm": 0.6, "flujo_pico_mm3s": 14.0},
        ]
        res = diagnosticar(an)
        codigos = [a["codigo"] for a in res["semaforo_prevuelo"]["avisos"]]
        self.assertIn("PICO_FLUJO_CERCA_TECHO", codigos)
        self.assertEqual(res["grafica_flujo_capas"]["capa_pico_max"], 2)
        self.assertAlmostEqual(res["grafica_flujo_capas"]["pico_max_mm3s"], 21.8, places=1)


if __name__ == "__main__":
    unittest.main()
