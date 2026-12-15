"""Pruebas unitarias de las 6 reglas (R1–R6) y cero datos inventados en Replix Check."""

from __future__ import annotations

import unittest

from replix_check.diagnostico_cuello import diagnosticar
from replix_check.laminadores.base import leer_metadatos_lineas, ocultar_ajustes_sensibles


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

    def test_abrasivo_multimaterial_identifica_solo_culpables_y_slots(self):
        for separador in (" + ", ",", ";"):
            with self.subTest(separador=separador):
                an = _analisis_base()
                an["meta"]["material_perfil"] = separador.join(["PLA", "ASA-CF", "PETG", "TPU"])
                res = diagnosticar(an, hardware={"boquilla_material": "latón"})
                self.assertEqual(res["contexto"]["materiales_abrasivos"], ["ASA-CF"])
                self.assertEqual(res["contexto"]["slots_abrasivos"], [{"slot": 2, "material": "ASA-CF"}])
                aviso = res["semaforo_prevuelo"]["avisos"][0]
                self.assertEqual(aviso["codigo"], "BOQUILLA_LATON_ABRASIVO")
                self.assertEqual(aviso["titulo"], "Boquilla de latón incompatible con ASA-CF")
                self.assertIn("ASA-CF (T2)", aviso["detalle"])
                self.assertNotIn("PLA", aviso["detalle"])

    def test_slots_reales_repetidos_e_inactivos(self):
        an = _analisis_base()
        an["meta"] = leer_metadatos_lineas([
            "; filament_type = PA-CF;PLA;PLA;PLA;PETG-GF",
            "; filament_settings_id = PA-CF;PLA;PLA Glow;PLA;PETG-GF",
            "; filament used [g] = 0,1,2,0,3",
        ])
        res = diagnosticar(an, hardware={"boquilla_material": "brass"})
        self.assertEqual(res["contexto"]["materiales_abrasivos"], ["PLA Glow", "PETG-GF"])
        self.assertEqual([s["slot"] for s in res["contexto"]["slots_abrasivos"]], [3, 5])
        an["meta"]["slots_usados"] = [1, 3]
        limpio = diagnosticar(an, hardware={"boquilla_material": "brass"})
        self.assertFalse(limpio["contexto"]["abrasivo_detectado"])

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

    def test_v02_hallazgos_medidos_ordenan_antes_de_faltantes_y_rango_exceso(self):
        an = _analisis_base()
        an["prueba_calibracion"] = {"reconocida": False, "tipo": None, "escalones": []}
        an["meta"]["material_perfil"] = "ASA"
        an["meta"]["camara_temp_c"] = None
        an["meta"]["flujo_max_perfil_mm3s"] = 15.0
        an["capas_plan"] = [
            {"capa": 1, "z_mm": 0.2, "flujo_pico_mm3s": 8.0},
            {"capa": 2, "z_mm": 0.4, "flujo_pico_mm3s": 12.5},
            {"capa": 3, "z_mm": 0.6, "flujo_pico_mm3s": 16.4},
            {"capa": 4, "z_mm": 0.8, "flujo_pico_mm3s": 21.2},
            {"capa": 5, "z_mm": 1.0, "flujo_pico_mm3s": 18.0},
            {"capa": 6, "z_mm": 1.2, "flujo_pico_mm3s": 15.5},
            {"capa": 7, "z_mm": 1.4, "flujo_pico_mm3s": 11.0},
        ]
        res = diagnosticar(an)
        avisos = res["semaforo_prevuelo"]["avisos"]
        codigos = [a["codigo"] for a in avisos]
        self.assertIn("PICO_FLUJO_CERCA_TECHO", codigos)
        self.assertIn("CAMARA_NO_DEFINIDA", codigos)
        # El hallazgo físico medido debe priorizarse siempre antes que el faltante opcional
        self.assertLess(codigos.index("PICO_FLUJO_CERCA_TECHO"), codigos.index("CAMARA_NO_DEFINIDA"))
        self.assertEqual(avisos[codigos.index("PICO_FLUJO_CERCA_TECHO")]["categoria"], "HALLAZGO")
        self.assertEqual(avisos[codigos.index("CAMARA_NO_DEFINIDA")]["categoria"], "FALTANTE")
        # Rango exacto de capas en exceso
        g = res["grafica_flujo_capas"]
        self.assertEqual(g["capas_exceso_inicio"], 3)
        self.assertEqual(g["capas_exceso_fin"], 6)
        self.assertEqual(g["capas_exceso_total"], 4)
        self.assertGreater(g["exceso_pct"], 40.0)
        # Plurales naturales (nunca 'aviso(s)')
        self.assertNotIn("aviso(s)", res["componentes"]["entorno"]["etiqueta"])

    def test_v02_solo_perfil_es_honesto_y_sin_boquilla_dice_sin_material(self):
        an = _analisis_base()
        an["prueba_calibracion"] = {"reconocida": False, "tipo": None, "escalones": []}
        an["meta"]["solo_perfil"] = True
        an["meta"]["material_perfil"] = "ASA"
        an["meta"]["camara_temp_c"] = None
        an["capas_plan"] = []
        an["total_capas_gcode"] = 0
        res = diagnosticar(an, hardware={"boquilla_material": ""})
        self.assertTrue(res["contexto"]["solo_perfil"])
        self.assertIn("Perfil activo", res["cuello_botella"]["titulo"])
        self.assertNotIn("se evaluó el G-code", res["cuello_botella"]["resumen"])
        self.assertEqual(res["componentes"]["boquilla"]["etiqueta"], "Sin material")
        self.assertEqual(res["componentes"]["entorno"]["etiqueta"], "1 aviso")

    def test_v02_r5_ritmo_mas_rapido_que_plan_es_transparente(self):
        an = _analisis_base(duracion_planeada_s=1200.0)
        tel = {
            "disponible": True,
            "session_id": "TEST_FAST_01",
            "duracion_activa_s": 800.0,  # plan/real = 150 % (> 120 %)
            "tuvo_pausa": False,
            "caida_termica_sostenida": False,
            "boquilla_cuerpo_min_c": 259.6,
            "boquilla_cuerpo_max_c": 260.4,
            "boquilla_desvio_p95_c": 0.4,
            "serie_capas": [],
        }
        res = diagnosticar(an, telemetria=tel)
        rit = res["componentes"]["ritmo"]
        self.assertEqual(rit["estado"], "OK")
        self.assertIn("150", rit["valor"])
        self.assertIn("plan/real", rit["detalle"])
        self.assertIn("más rápido", rit["detalle"])
        self.assertEqual(rit["etiqueta"], "Más rápido que plan")
        self.assertEqual(rit["valor"], "150 % del plan")
        self.assertIn("800 s reales vs. 1200 s planeados", rit["detalle"])

    def test_ritmo_rapido_en_fusion_no_se_satura_ni_confunde_con_pausa(self):
        an = _analisis_base(duracion_planeada_s=1445)
        tel = dict(disponible=True, duracion_activa_s=744, boquilla_cuerpo_min_c=259,
                   boquilla_cuerpo_max_c=261, boquilla_desvio_p95_c=1)
        res = diagnosticar(an, telemetria=tel, medicion={"altura_mm": 9.7})
        self.assertEqual(res["componentes"]["ritmo"]["valor"], "194 % del plan")
        resumen = res["cuello_botella"]["resumen"]
        self.assertIn("sin freno de ejes", resumen)
        self.assertIn("27.0 mm³/s", resumen)
        self.assertNotIn("120.0 %", resumen)
        tel["tuvo_pausa"] = True
        pausa = diagnosticar(an, telemetria=tel, medicion={"altura_mm": 9.7})
        self.assertEqual(pausa["componentes"]["ritmo"]["estado"], "NO_EVALUABLE")
        self.assertNotIn("sin freno de ejes", pausa["cuello_botella"]["resumen"])


if __name__ == "__main__":
    unittest.main()
