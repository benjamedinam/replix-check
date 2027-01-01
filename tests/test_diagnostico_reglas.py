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
            "muestras_validas_boquilla": 40,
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

    def test_r1_8_flujo_en_techo_registra_capas_topadas_sin_falsa_alarma(self):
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
        self.assertNotIn("FLUJO_SOBRE_LIMITE_PERFIL", codigos)
        self.assertEqual(res["grafica_flujo_capas"]["capa_pico_max"], 2)
        self.assertEqual(res["grafica_flujo_capas"]["capas_topadas_total"], 1)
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
            {"capa": 3, "z_mm": 0.6, "flujo_pico_mm3s": 18.4},
            {"capa": 4, "z_mm": 0.8, "flujo_pico_mm3s": 21.2},
            {"capa": 5, "z_mm": 1.0, "flujo_pico_mm3s": 18.0},
            {"capa": 6, "z_mm": 1.2, "flujo_pico_mm3s": 15.5},
            {"capa": 7, "z_mm": 1.4, "flujo_pico_mm3s": 11.0},
        ]
        res = diagnosticar(an)
        avisos = res["semaforo_prevuelo"]["avisos"]
        codigos = [a["codigo"] for a in avisos]
        self.assertIn("FLUJO_SOBRE_LIMITE_PERFIL", codigos)
        self.assertIn("CAMARA_NO_DEFINIDA", codigos)
        # El hallazgo físico medido debe priorizarse siempre antes que el faltante opcional
        self.assertLess(codigos.index("FLUJO_SOBRE_LIMITE_PERFIL"), codigos.index("CAMARA_NO_DEFINIDA"))
        self.assertEqual(avisos[codigos.index("FLUJO_SOBRE_LIMITE_PERFIL")]["categoria"], "HALLAZGO")
        self.assertEqual(avisos[codigos.index("CAMARA_NO_DEFINIDA")]["categoria"], "FALTANTE")
        # Rango exacto de capas en exceso (> 15 % sobre el límite declarado)
        g = res["grafica_flujo_capas"]
        self.assertEqual(g["capas_exceso_inicio"], 3)
        self.assertEqual(g["capas_exceso_fin"], 5)
        self.assertEqual(g["capas_exceso_total"], 3)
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

    def test_v02_r5_ritmo_estimacion_alta_es_honesto(self):
        an = _analisis_base(duracion_planeada_s=1200.0)
        tel = {
            "disponible": True,
            "session_id": "TEST_FAST_01",
            "duracion_activa_s": 800.0,
            "capa_max_vista": 39,
            "tuvo_pausa": False,
            "caida_termica_sostenida": False,
            "boquilla_cuerpo_min_c": 259.6,
            "boquilla_cuerpo_max_c": 260.4,
            "boquilla_desvio_p95_c": 0.4,
            "serie_capas": [],
        }
        res = diagnosticar(an, telemetria=tel)
        rit = res["componentes"]["ritmo"]
        self.assertEqual(rit["estado"], "INFO")
        self.assertEqual(rit["etiqueta"], "Estimación alta")
        self.assertEqual(rit["valor"], "800 s vs 1200 s est.")
        self.assertIn("Última capa en CSV: 39/40", rit["detalle"])
        self.assertIn("aceleración/jerk", rit["detalle"])

    def test_ritmo_estimacion_alta_en_fusion_y_pausa(self):
        an = _analisis_base(duracion_planeada_s=1445)
        tel = dict(disponible=True, duracion_activa_s=744, muestras_validas_boquilla=40,
                   capa_max_vista=40, boquilla_cuerpo_min_c=259,
                   boquilla_cuerpo_max_c=261, boquilla_desvio_p95_c=1)
        res = diagnosticar(an, telemetria=tel, medicion={"altura_mm": 9.7})
        self.assertEqual(res["componentes"]["ritmo"]["valor"], "744 s vs 1445 s est.")
        resumen = res["cuello_botella"]["resumen"]
        self.assertIn("27.0 mm³/s", resumen)
        self.assertIn("patinamiento de extrusor", resumen)
        self.assertNotIn("120.0 %", resumen)
        tel["tuvo_pausa"] = True
        pausa = diagnosticar(an, telemetria=tel, medicion={"altura_mm": 9.7})
        self.assertEqual(pausa["componentes"]["ritmo"]["estado"], "NO_EVALUABLE")

    def test_v021_impresion_detenida_precarga_vernier(self):
        an = _analisis_base(duracion_planeada_s=1445)
        an["capas_plan"] = [{"capa": c, "z_mm": round(c * 0.25, 2)} for c in range(1, 41)]
        tel = dict(disponible=True, duracion_activa_s=620, capa_max_vista=24, boquilla_cuerpo_min_c=259,
                   boquilla_cuerpo_max_c=261, boquilla_desvio_p95_c=0.7)
        res = diagnosticar(an, telemetria=tel)
        self.assertEqual(res["componentes"]["ritmo"]["etiqueta"], "Detenida antes")
        self.assertEqual(res["componentes"]["ritmo"]["valor"], "Capa 24/40")
        self.assertEqual(res["flujo"]["altura_detenida_mm"], 6.0)
        # Cancelar/detener antes NO inventa una falla de zona de fusión sin confirmación del vernier
        self.assertIsNone(res["flujo"]["altura_vernier_mm"])
        self.assertIsNone(res["flujo"]["tope_sano_mm3s"])
        self.assertNotEqual(res["cuello_botella"]["tipo"], "ZONA_FUSION_BOQUILLA")

    def test_v021_pla_en_cama_caliente_y_pa_bowden_y_fan_voladizo(self):
        an = _analisis_base()
        an["meta"]["material_perfil"] = "ASA-CF + PLA"
        an["meta"]["cama_temp_c"] = 100.0
        an["meta"]["pa_habilitado"] = "1"
        an["meta"]["pa_valor"] = 0.25
        an["meta"]["retraccion_mm"] = 5.0  # Bowden: no debe disparar alerta PA directo
        an["meta"]["fan_min_pct"] = 15.0
        an["meta"]["fan_max_pct"] = 70.0  # ráfaga en voladizos: no debe disparar alerta constante
        res = diagnosticar(an)
        codigos = [a["codigo"] for a in res["semaforo_prevuelo"]["avisos"]]
        self.assertIn("PLA_CAMA_ALTA_MULTIMATERIAL", codigos)
        self.assertNotIn("PA_ALTO_POSIBLE_BOWDEN", codigos)
        self.assertNotIn("VENTILADOR_ALTO_TECNICO", codigos)

    def test_v021_traslado_bajo_por_objeto_y_nozzle_type_gcode(self):
        from replix_check.laminadores.orca import analizar_gcode_orca_bytes
        gcode = "\n".join([
            "; generated by OrcaSlicer 2.5.3",
            "; print_sequence = by object",
            "; nozzle_type = hardened_steel",
            "; nozzle_diameter = 0.4",
            "; filament_type = PLA",
            "G90",
            "M83",
            ";LAYER_CHANGE",
            ";Z:14.4",
            "; printing object pieza_A",
            "G1 X100 Y100 Z14.4 F3000",
            "G1 X140 Y100 E2.5 F1800",
            "G1 Z17.4 F1200",
            "T1",
            "G1 Z14.8 F30000",
            "G1 X120 Y100 F30000",
            "; printing object pieza_B",
            ";LAYER_CHANGE",
            ";Z:0.2",
            "G1 X120 Y100 Z0.2 F30000",
            "G1 X125 Y100 E0.5 F1200",
        ]).encode("utf-8")
        an = analizar_gcode_orca_bytes(gcode, nombre="seq_test.gcode")
        res = diagnosticar(an)
        self.assertEqual(res["contexto"]["boquilla_material"], "acero_endurecido")
        codigos = [a["codigo"] for a in res["semaforo_prevuelo"]["avisos"]]
        self.assertIn("TRASLADO_BAJO_POR_OBJETO", codigos)
        self.assertEqual(res["semaforo_prevuelo"]["color"], "ROJO")

    def test_v021_caida_grave_15c_y_desvio_max_real_y_estados_csv(self):
        from replix_check.telemetria_csv import leer_telemetria_csv_bytes

        # 1) Caída térmica grave de 15 °C durante 35 s tras calentar NO puede quedar oculta como "Firme"
        filas_drop = ["Timestamp,Status,Nozzle_Real,Nozzle_Target,Current_Layer,Progress"]
        for i in range(60):
            temp = 245.0 if 15 <= i <= 52 else 260.0
            filas_drop.append(f"2026-12-18T00:00:{i:02d}Z,RUNNING,{temp},260.0,10,99")
        tel_drop = leer_telemetria_csv_bytes(("\n".join(filas_drop)).encode("utf-8"))
        self.assertTrue(tel_drop["caida_termica_sostenida"])
        res_drop = diagnosticar(_analisis_base(), telemetria=tel_drop)
        self.assertEqual(res_drop["componentes"]["calentador"]["estado"], "ERROR")
        self.assertEqual(res_drop["cuello_botella"]["tipo"], "TERMICO_CALENTADOR")

        # 2) Pico de 4 °C en 2 de 50 lecturas debe reflejarse como desvío real (4.0 °C), no ocultarse en P95=0
        filas_spike = ["Timestamp,Status,Nozzle_Real,Nozzle_Target,Current_Layer,Progress"]
        for i in range(50):
            temp = 256.0 if i in (20, 21) else 260.0
            filas_spike.append(f"2026-12-18T00:00:{i:02d}Z,RUNNING,{temp},260.0,10,99")
        tel_spike = leer_telemetria_csv_bytes(("\n".join(filas_spike)).encode("utf-8"))
        self.assertEqual(tel_spike["boquilla_desvio_max_c"], 4.0)
        res_spike = diagnosticar(_analisis_base(), telemetria=tel_spike)
        self.assertEqual(res_spike["componentes"]["calentador"]["estado"], "AVISO")

        # 3) Estado explícito CANCELLED al 95 % es detenida; COMPLETE al 91 % NO es detenida
        filas_cancel = [
            "Timestamp,Status,Nozzle_Real,Nozzle_Target,Current_Layer,Progress",
            "2026-12-18T00:00:00Z,RUNNING,260,260,50,95",
            "2026-12-18T00:05:00Z,RUNNING,260,260,51,95",
            "2026-12-18T00:05:05Z,CANCELLED,260,0,51,95",
        ]
        tel_cancel = leer_telemetria_csv_bytes(("\n".join(filas_cancel)).encode("utf-8"))
        self.assertEqual(tel_cancel["estado_final_csv"], "CANCELADO")
        res_cancel = diagnosticar(_analisis_base(), telemetria=tel_cancel)
        self.assertEqual(res_cancel["componentes"]["ritmo"]["etiqueta"], "Detenida antes")

        filas_comp = [
            "Timestamp,Status,Nozzle_Real,Nozzle_Target,Current_Layer,Progress",
            "2026-12-18T00:00:00Z,RUNNING,260,260,48,90",
            "2026-12-18T00:10:00Z,RUNNING,260,260,50,91",
            "2026-12-18T00:10:05Z,COMPLETE,260,0,50,100",
        ]
        tel_comp = leer_telemetria_csv_bytes(("\n".join(filas_comp)).encode("utf-8"))
        self.assertEqual(tel_comp["estado_final_csv"], "COMPLETADO")
        res_comp = diagnosticar(_analisis_base(), telemetria=tel_comp)
        self.assertNotEqual(res_comp["componentes"]["ritmo"]["etiqueta"], "Detenida antes")

    def test_v021_traslados_arcos_retraccion_cruce_tardio_y_colision_negativa(self):
        from replix_check.laminadores.traslados import ESTADO_RIESGO, revisar_traslados_por_objeto

        # Comentarios ;LAYER: / ;Z: vacíos + extrusión en arco G2 + traslado simultáneo con retracción + cruce tras empezar pieza 2 + penetración negativa (-0.60 mm)
        lineas = [
            "G90", "M83",
            ";LAYER:", ";Z:",
            ";LAYER_CHANGE", ";Z:0.2",
            "G1 X20 Y40 Z0.2 F3000",
            "G2 X60 Y40 I20 J0 E2.0",  # arco extruyendo alrededor de (40, 40) con r=20
            ";LAYER_CHANGE", ";Z:15.0",
            "G1 X20 Y40 Z15.0 F3000",
            "G2 X60 Y40 I20 J0 E2.0",  # parte superior del arco en Z=15.0 (pasa por X=40, Y=60)
            "G1 Z18.0 F1200",
            "G1 X100 Y55 F18000",  # salto limpio hacia pieza 2
            ";LAYER_CHANGE", ";Z:0.2",
            "G1 X100 Y55 Z0.2 F3000",
            "G1 X110 Y55 E1.0",  # pieza 2 YA empezó a extruir
            ";LAYER_CHANGE", ";Z:14.4",
            "G1 Z14.4 F3000",
            "G1 X10 Y55 E-0.8 F30000",  # traslado simultáneo con retracción cruzando sobre arco (Z=15.0) a Z=14.4 -> -0.60 mm
            "G1 X15 Y55 E1.0",
            "; print_sequence = by object",
        ]
        tr = revisar_traslados_por_objeto(lineas)
        self.assertEqual(tr["estado"], ESTADO_RIESGO)
        self.assertAlmostEqual(tr["peor_holgura_mm"], -0.6, places=2)
        # Diagnóstico preserva signo negativo
        ana = _analisis_base()
        ana["traslados"] = tr
        res = diagnosticar(ana)
        av = next(a for a in res["semaforo_prevuelo"]["avisos"] if a["codigo"] == "TRASLADO_BAJO_POR_OBJETO")
        self.assertIn("-0.60 mm", av["titulo"])
        self.assertIn("posible interferencia (-0.60 mm)", av["detalle"])
        self.assertIn("Por capa", av["detalle"])
        self.assertIn("Proceso › Otros › Ajustes especiales", av["detalle"])

    def test_v021_colision_al_final_y_arcos_viaje_g2_g3_y_huecos_termicos_y_csv_aislado(self):
        from replix_check.laminadores.traslados import ESTADO_RIESGO, ESTADO_SIN_RIESGO, revisar_traslados_por_objeto
        from replix_check.plugin_orca import _EstadoCompartido
        from replix_check.telemetria_csv import leer_telemetria_csv_bytes

        # 1) Colisión al final del G-code seguida de apagado sin otra extrusión
        lineas_eof = [
            "G90", "M83",
            ";LAYER_CHANGE", ";Z:15.0",
            "; printing object pieza_1",
            "G1 X20 Y20 Z15.0 F3000",
            "G1 X60 Y20 E2.0",
            "G1 Z18.0 F1200",
            "G1 X100 Y20 F18000",
            ";LAYER_CHANGE", ";Z:0.2",
            "; printing object pieza_2",
            "G1 X100 Y20 Z0.2 F3000",
            "G1 X110 Y20 E1.0",
            "G1 Z14.4 F3000",
            "G1 X10 Y20 F30000",  # cruza sobre pieza_1 (Z=15.0) a Z=14.4 -> -0.60 mm antes de apagar
            "M104 S0",
            "M140 S0",
            "M84",
            "; print_sequence = by object",
        ]
        tr_eof = revisar_traslados_por_objeto(lineas_eof)
        self.assertEqual(tr_eof["estado"], ESTADO_RIESGO)
        self.assertAlmostEqual(tr_eof["peor_holgura_mm"], -0.6, places=2)

        # 2) Arco G2/G3 SIN extrusión:
        #    (a) arco que se curva SOBRE el obstáculo (la cuerda recta Y=40 no choca, pero el arco en Y=58 sí)
        lineas_arc_hit = [
            "G90", "M83",
            ";LAYER_CHANGE", ";Z:15.0",
            "; printing object pieza_1",
            "G1 X45 Y58 Z15.0 F3000",
            "G1 X55 Y58 E1.0",  # obstáculo en (50, 58) Z=15.0
            "G1 Z18.0 F1200",
            "G1 X30 Y40 F18000",
            ";LAYER_CHANGE", ";Z:14.5",
            "; printing object pieza_2",
            "G1 X30 Y40 Z14.5 F3000",
            "G1 X32 Y40 E0.5",
            "G2 X68 Y40 I18 J0 F18000",  # arco horario centrado en (50, 40) r=18 sube a (50, 58) a Z=14.5 -> -0.50 mm
            "G1 X72 Y40 E0.5",
            "; print_sequence = by object",
        ]
        self.assertEqual(revisar_traslados_por_objeto(lineas_arc_hit)["estado"], ESTADO_RIESGO)

        #    (b) arco G3 (antihorario) que rodea por abajo (Y=22) un obstáculo sobre la cuerda (Y=40) -> limpio
        lineas_arc_clear = [
            "G90", "M83",
            ";LAYER_CHANGE", ";Z:15.0",
            "; printing object pieza_1",
            "G1 X48 Y40 Z15.0 F3000",
            "G1 X52 Y40 E1.0",  # obstáculo en medio de la cuerda recta (50, 40)
            "G1 Z18.0 F1200",
            "G1 X30 Y40 F18000",
            ";LAYER_CHANGE", ";Z:14.5",
            "; printing object pieza_2",
            "G1 X30 Y40 Z14.5 F3000",
            "G1 X30 Y39 E0.2",
            "G3 X70 Y40 I20 J0 F18000",  # rodea por Y=20 evitando (50, 40)
            "G1 X72 Y40 E0.2",
            "; print_sequence = by object",
        ]
        self.assertEqual(revisar_traslados_por_objeto(lineas_arc_clear)["estado"], ESTADO_SIN_RIESGO)

        #    (c) frontera exacta de celda (Y=50.0 con ápice en 50.0) + arcos en formato R (G2/G3 R25)
        def _caso_arco(cmd_arco: str, obs_y: float) -> dict:
            return revisar_traslados_por_objeto([
                "G90", "M83",
                ";LAYER_CHANGE", ";Z:15.0",
                "; printing object A",
                f"G1 X45 Y{obs_y} Z15.0",
                f"G1 X55 Y{obs_y} E2.0",
                "G1 Z18.0",
                "G1 X28 Y40",
                ";LAYER_CHANGE", ";Z:14.4",
                "; printing object B",
                "G1 X28 Y40 Z14.4",
                "G1 X30 Y40 E0.5",
                cmd_arco,
                "M104 S0",
                "M84",
                "; print_sequence = by object",
            ])

        self.assertEqual(_caso_arco("G2 X70 Y40 I20 J-15", 50.0)["estado"], ESTADO_RIESGO)
        self.assertEqual(_caso_arco("G2 X70 Y40 I20 J-15", 40.0)["estado"], ESTADO_SIN_RIESGO)
        self.assertEqual(_caso_arco("G2 X70 Y40 R25", 50.0)["estado"], ESTADO_RIESGO)
        self.assertEqual(_caso_arco("G2 X70 Y40 R25", 40.0)["estado"], ESTADO_SIN_RIESGO)
        self.assertEqual(_caso_arco("G3 X70 Y40 R25", 30.0)["estado"], ESTADO_RIESGO)
        self.assertEqual(_caso_arco("G3 X70 Y40 R25", 40.0)["estado"], ESTADO_SIN_RIESGO)

        # 3) Hueco de pausa (59 s entre 2 lecturas frías) NO debe inventar caída sostenida
        csv_gap = "\n".join([
            "Timestamp,Status,Nozzle_Real,Nozzle_Target,Current_Layer,Progress",
            "2026-12-18T00:00:00Z,RUNNING,260,260,1,2",
            "2026-12-18T00:00:05Z,RUNNING,255,260,5,30",
            "2026-12-18T00:00:10Z,PAUSED,255,260,5,30",
            "2026-12-18T00:01:04Z,RUNNING,255,260,5,31",
            "2026-12-18T00:01:06Z,RUNNING,260,260,6,40",
        ]).encode("utf-8")
        tel_gap = leer_telemetria_csv_bytes(csv_gap)
        self.assertFalse(tel_gap["caida_termica_sostenida"])

        # 4) Log corto enteramente dentro de la ventana de transición (20 s tras cambio de objetivo) NO dice "Firme / 0.0 °C"
        csv_trans = "\n".join([
            "Timestamp,Status,Nozzle_Real,Nozzle_Target,Current_Layer,Progress",
            "2026-12-18T00:00:00Z,RUNNING,265,265,1,5",
            "2026-12-18T00:00:05Z,RUNNING,245,260,2,10",
            "2026-12-18T00:00:10Z,RUNNING,245,260,2,15",
            "2026-12-18T00:00:15Z,RUNNING,245,260,2,20",
        ]).encode("utf-8")
        tel_trans = leer_telemetria_csv_bytes(csv_trans)
        self.assertIsNone(tel_trans["boquilla_desvio_max_c"])
        res_trans = diagnosticar(_analisis_base(), telemetria=tel_trans)
        self.assertEqual(res_trans["componentes"]["calentador"]["estado"], "NO_EVALUABLE")
        self.assertEqual(res_trans["componentes"]["calentador"]["etiqueta"], "En transición")

        # 5) Aislamiento de CSV entre G-codes distintos en el plugin
        est = _EstadoCompartido()
        ana_a = _analisis_base()
        ana_a["meta"]["sha256_16"] = "aaaaaaaaaaaaaaaa"
        ana_b = _analisis_base()
        ana_b["meta"]["sha256_16"] = "bbbbbbbbbbbbbbbb"
        est.guardar_laminado(ana_a)
        est.guardar_csv(dict(disponible=True, archivo="fallo.csv", caida_termica_sostenida=True,
                             caida_peor_delta_c=-8.0, boquilla_cuerpo_min_c=252.0, boquilla_cuerpo_max_c=260.0))
        self.assertIsNotNone(est.ultima_telemetria)
        res_b, _, _ = est.guardar_laminado(ana_b)
        self.assertIsNone(est.ultima_telemetria)
        self.assertEqual(res_b["capa_evaluacion"], "CAPA_1_SOLO_GCODE")


if __name__ == "__main__":
    unittest.main()
