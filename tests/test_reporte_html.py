"""Pruebas del generador HTML offline y sus 6 temas."""

from __future__ import annotations

import json
import re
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

    def test_ritmo_v01_se_corrige_sin_mutar_origen_ni_alterar_un_120_real(self):
        res = self._resultado_minimo()
        rit = res["componentes"]["ritmo"]
        rit.update(valor="120.0 %", detalle="744 s reales contra 1445 s planeados.")
        res["cuello_botella"].update(tipo="ZONA_FUSION_BOQUILLA", resumen="Calentador firme y ritmo cumplido (120.0 %).")
        html = generar_reporte_html(res)
        datos = json.loads(html.split("let DATOS = ", 1)[1].split(";\n", 1)[0])
        self.assertEqual(datos["componentes"]["ritmo"]["valor"], "744 s vs 1445 s est.")
        self.assertEqual(datos["componentes"]["ritmo"]["etiqueta"], "Estimación alta")
        self.assertIn("sin caída térmica", datos["cuello_botella"]["resumen"])
        self.assertNotIn("120.0 %", html)
        self.assertEqual(rit["valor"], "120.0 %")
        rit["detalle"] = "100 s reales contra 120 s planeados."
        self.assertIn("120.0 %", generar_reporte_html(res))

    def test_comunidad_directa_y_por_opciones_sin_duplicar_en_header(self):
        html = generar_reporte_html(self._resultado_minimo())
        header = html.split("<header", 1)[1].split("</header>", 1)[0]
        self.assertEqual(re.findall(r'<button id="([^"]+)"', header), ["btn-gcode-orca", "b-pdf", "b-options"])
        pie = html.split('<footer class="flex spread app-footer">', 1)[1].split("</footer>", 1)[0]
        self.assertRegex(pie, r'<button [^>]*onclick="toggleComm\(\)"[^>]*aria-controls="community-panel"')
        self.assertIn("Replix Core", pie)
        self.assertIn("3DREPLIX®", pie)
        self.assertRegex(html, r'id="b-comm"[^>]*onclick="toggleComm\(\)"')
        for ident in ("community-panel", "guide-panel", "print-sheet", "quick-chips", "pipe-tip",
                      "orca-actions", "options-menu", "b-macos27", "b-win11", "b-orca", "b-light",
                      "b-dark", "b-lang-es", "b-lang-en"):
            self.assertEqual(html.split("<script>", 1)[0].count(f'id="{ident}"'), 1, ident)

    def test_vernier_accesible_y_accion_contextual_bilingue(self):
        html = generar_reporte_html(self._resultado_minimo())
        for texto in ("Tope sano", "Clean ceiling", "Límite perfil", "Profile limit", "del tope sano",
                      "Ver cómo cambiar boquilla", "How to fix nozzle", "Instala físicamente",
                      "Impresora → Extrusor → Tipo de boquilla → Acero endurecido", 'aria-controls="nozzle-tip"',
                      'for="vernier-sl"', 'setAttribute("aria-pressed"', 'id="fail-stripes"', 'url(#fail-stripes)',
                      'stroke-dasharray="1 5"', 'class="pl-lbl pl-fail"', 'mm³/s (${etqCopy})'):
            self.assertIn(texto, html)
        self.assertLess(html.index("if (bloqueo)"), html.index("else if (tieneVernier)"))
        self.assertIn('copyBtn.classList.toggle("hidden", esSoloPerfil', html)
        self.assertIn('accionFlujo && !bloqueo', html)

    def test_piso_tipografico_y_contraste_aa(self):
        html = generar_reporte_html(self._resultado_minimo())
        css = html.split("<style>", 1)[1].split("@media print", 1)[0]
        self.assertNotRegex(css, r"font-size:\s*(?:clamp\()?1[01](?:\.\d+)?px")
        self.assertIn("--axis: clamp(11.5px", css)
        self.assertIn("(max-width: 1150px)", css)
        self.assertIn(".foot-location { display: none; }", css)

        def luminancia(hexadecimal):
            rgb = [int(hexadecimal[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            lineal = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb]
            return sum(v * peso for v, peso in zip(lineal, (.2126, .7152, .0722)))

        for modo in (".light", ":not(.light)"):
            paleta = {}
            for skin in ("", ".skin-orca"):
                bloque = css.split(".app-shell" + skin + modo + " {", 1)[1].split("}", 1)[0]
                paleta.update(re.findall(r"--([\w-]+): #([0-9A-Fa-f]{6})", bloque))
                for tinta in ("quiet", "muted", "safe", "brand-blue"):
                    for fondo in ("page", "panel", "soft"):
                        a, b = sorted(map(luminancia, [paleta[tinta], paleta[fondo]]))
                        self.assertGreaterEqual((b + .05) / (a + .05), 4.5, (modo, skin, tinta, fondo))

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

    def test_v02_interfaz_minimalista_controles_y_cero_emojis_toolbar(self):
        res = self._resultado_minimo()
        html = generar_reporte_html(res, tema_inicial="macos27-dark")
        # Controles de la nueva interfaz minimalista v0.2
        for token in (
            'id="orca-actions"',
            'id="options-menu"',
            'id="list-findings"',
            'id="list-missing"',
            'id="vernier-strip"',
            'id="b-lang-en"',
            'id="b-lang-es"',
            'function renderPlotFlow(',
            'function renderPlotThermal(',
            'function renderPlotSteps(',
            'function renderEmptyStage(',
            'obj - 3.0',
            'obj + 3.0',
        ):
            self.assertIn(token, html)
        # Cero emojis crudos en el esqueleto HTML del header y main
        parte_html = html.split("<script>", 1)[0]
        for emoji in ("🔍", "📊", "🔥", "⚙️", "📄", "🎨", "📖", "🚀", "✅", "⚠️", "🔴", "🟡", "🟢"):
            self.assertNotIn(emoji, parte_html)
        # v0.2.1: objetivo editable, telemetría separada, holgura con signo y sin frases artificiales
        self.assertIn('id="pct-margin"', html)
        self.assertIn('id="sec-telemetry"', html)
        self.assertIn('match(/(-?[\\d.]+)\\s*mm/)', html)
        self.assertIn('mm interference', html)
        self.assertNotIn("Zero fabricated data", html)
        self.assertNotIn("Honest mechanical limit", html)
        self.assertNotIn("deterministic physics", html)

    def test_v03_altura_margen_demos_offline_y_cero_emojis(self):
        res = self._resultado_minimo()
        html = generar_reporte_html(res, tema_inicial="macos27-dark")
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)
        for token in (
            'id="height-num"',
            'id="height-clear"',
            'id="margin-triangle"',
            'id="sec-height-report"',
            'id="demo-bar"',
            'id="b-demo"',
            'const DEMOS_TALLER =',
            'function inspeccionarAlturaLocal(',
            'function margenActual(',
            'function abrirDemo(',
            'function salirDemo(',
            "¿Falló a una altura?",
            "Inspect height (mm)",
            "Convención editable",
            "Editable convention",
            "Ver recreación del taller",
            "Try workshop demo",
            "by_object_14_4",
            "asa_max_flow_csv",
        ):
            self.assertIn(token, html)
        # Cero emojis en esqueleto HTML estático
        parte_html = html.split("<script>", 1)[0]
        for emoji in ("🔍", "📊", "🔥", "⚙️", "📄", "🎨", "📖", "🚀", "✅", "⚠️", "🔴", "🟡", "🟢", "🧪", "💡"):
            self.assertNotIn(emoji, parte_html)

    def test_regresiones_visuales_en_y_separacion_etiquetas_html(self):
        res = self._resultado_minimo()
        html = generar_reporte_html(res, tema_inicial="macos27-light")
        self.assertIn("max-height: clamp(135px, 28vh, 235px); overflow-y: auto;", html)
        self.assertIn("const limLeft = pkXNum > 62;", html)
        self.assertIn("const limCercaY = lim > 0 && Math.abs(pkYNum - yLimPct) < 14;", html)
        self.assertIn("btn-more-findings", html)
        self.assertIn("selectInspectObj(", html)
        self.assertIn("sanitizarTextoComunidad(", html)
        self.assertNotIn("NOT_MEASURABLE", html)
        i18n_bloque = html.split("const I18N = {", 1)[1].split("const PORCENTAJE_TOPE", 1)[0]
        self.assertNotIn("NO_EVALUABLE", i18n_bloque)
        self.assertNotIn("NOT_MEASURABLE", i18n_bloque)
        self.assertIn("Enclosed CoreXY (demo)", html)
        self.assertIn("Attach a real CSV to measure heater stability.", html)
        self.assertNotIn("200);", html.split("function renderPlotThermal(", 1)[1].split("function renderPlotSteps(", 1)[0])
        self.assertIn('const txt = `filament_max_volumetric_speed = ${valFlujo}`;', html)


if __name__ == "__main__":
    unittest.main()
