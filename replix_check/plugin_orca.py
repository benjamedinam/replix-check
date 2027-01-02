"""Adaptador nativo de Replix Check para el sistema de plugins de OrcaSlicer 2.5+.

Diseño 100 % libre de popups de permisos (`Low risk` en OrcaCloud):
- Sólo usa APIs oficiales pre-aprobadas por OrcaSlicer 2.5+:
  1. `orca.host.preset_bundle()` para leer en vivo impresora, boquilla, filamentos (1–16 colores),
     temperaturas, PA, ventilador, retracción y si `Slicing pipeline` ya está activado.
  2. `resources/profiles` (raíz pre-aprobada) para la foto PNG transparente local de la impresora.
  3. `SlicingPipelineCapabilityBase` (`psGCodePostProcess`): Orca pre-aprueba la carpeta del G-code
     durante la llamada → cero cuadros de permiso al laminar.
  4. Selector de archivos nativo del WebView (`<input type="file">`) en memoria para CSV o G-code
     opcionales → cero llamadas `open()` arbitrarias a disco.
- Cero escaneo de `%TEMP%`, cero escrituras a disco, cero red y cero bloqueos de interfaz.
"""

from __future__ import annotations

import base64
import json
import threading
from pathlib import Path
from typing import Any

from replix_check import __version__
from replix_check.diagnostico_cuello import diagnosticar
from replix_check.imagenes_impresora import buscar_imagen_impresora
from replix_check.laminadores.base import (
    ErrorTamanoArchivo,
    extraer_colores_filamento,
    limpiar_texto_valor,
    normalizar_material_boquilla,
    primer_numero,
    resolver_filamentos_usados,
    resolver_temperatura_cama,
)
from replix_check.laminadores.orca import analizar_gcode_orca, analizar_gcode_orca_bytes
from replix_check.panel_dock import generar_html_dock
from replix_check.reporte_html import generar_reporte_html
from replix_check.telemetria_csv import leer_telemetria_csv_bytes

try:  # Dentro de OrcaSlicer 2.5+
    import orca  # type: ignore
except ImportError:  # Fuera de OrcaSlicer (pruebas unitarias / CLI)
    orca = None  # type: ignore

PLUGIN_ID = "replix-check"
PLUGIN_NAME = "Replix Check"
PLUGIN_VERSION = __version__

_MAPA_BOQUILLA_ORCA = {
    "hardened_steel": "acero_endurecido",
    "brass": "laton",
    "stainless_steel": "acero_inoxidable",
    "tungsten_carbide": "carburo_tungsteno",
    "obxidian": "alto_flujo",
    "high_flow": "alto_flujo",
}

_MAX_BYTES_SUBIDA = 25 * 1024 * 1024  # 25 MB
_MAX_B64_CHARS = ((_MAX_BYTES_SUBIDA + 2) // 3) * 4 + 1024

_CACHE_IMAGENES: dict[str, dict[str, Any]] = {}
_CACHE_IMG_LOCK = threading.Lock()


def _obtener_imagen_cacheada(modelo: str | None) -> dict[str, Any]:
    clave = (modelo or "").strip().lower()
    if not clave:
        return {"disponible": False, "data_uri": None, "origen": "SVG_RESPALDO", "archivo": None}
    with _CACHE_IMG_LOCK:
        hit = _CACHE_IMAGENES.get(clave)
        if hit is not None:
            return hit
    res = buscar_imagen_impresora(modelo)
    with _CACHE_IMG_LOCK:
        _CACHE_IMAGENES[clave] = res
    return res


def _formatear_duracion_corta(seg: float | None) -> str:
    if not seg or seg <= 0:
        return ""
    total = int(round(seg))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}h {m}m"
    if m > 0:
        return f"{m}m {s}s"
    return f"{s}s"


def _stem_archivo(nombre: Any) -> str:
    s = str(nombre or "").strip().lower()
    if s.endswith(".gz"):
        s = s[:-3]
    for ext in (".gcode", ".gco", ".bgcode"):
        if s.endswith(ext):
            s = s[: -len(ext)]
            break
    return s


def calcular_diff_laminados(
    prev_res: dict[str, Any] | None,
    nuevo_res: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Compara en RAM dos laminados comparables de la misma sesión (cero escritura a disco)."""
    if not prev_res or not nuevo_res:
        return None
    ctx_p = prev_res.get("contexto") or {}
    ctx_n = nuevo_res.get("contexto") or {}
    if ctx_p.get("solo_perfil") or ctx_n.get("solo_perfil"):
        return None
    sha_p, sha_n = ctx_p.get("sha256_16"), ctx_n.get("sha256_16")
    if not sha_p or not sha_n or sha_p == sha_n:
        return None
    if not ctx_p.get("total_capas") or not ctx_n.get("total_capas"):
        return None

    gp = prev_res.get("geometria_trayectorias") or {}
    gn = nuevo_res.get("geometria_trayectorias") or {}
    if gp.get("cobertura_parcial") or gn.get("cobertura_parcial"):
        return None

    stem_p = _stem_archivo(ctx_p.get("archivo_gcode"))
    stem_n = _stem_archivo(ctx_n.get("archivo_gcode"))
    mismo_nombre = bool(stem_p and stem_n and stem_p == stem_n)
    if not mismo_nombre:
        return None

    cruces_p = int(gp.get("total_cruces") if gp.get("total_cruces") is not None else len(gp.get("cruces") or []))
    cruces_n = int(gn.get("total_cruces") if gn.get("total_cruces") is not None else len(gn.get("cruces") or []))
    pico_p = (prev_res.get("grafica_flujo_capas") or {}).get("pico_max_mm3s")
    pico_n = (nuevo_res.get("grafica_flujo_capas") or {}).get("pico_max_mm3s")
    dur_p = ctx_p.get("duracion_planeada_s")
    dur_n = ctx_n.get("duracion_planeada_s")

    partes_es: list[str] = []
    partes_en: list[str] = []
    if cruces_p != cruces_n:
        partes_es.append(f"{cruces_p}→{cruces_n} cruces")
        partes_en.append(f"{cruces_p}→{cruces_n} crossings")
    if pico_p is not None and pico_n is not None and abs(float(pico_n) - float(pico_p)) >= 0.3:
        dp = round(float(pico_n) - float(pico_p), 1)
        sig = "+" if dp > 0 else ""
        partes_es.append(f"pico {sig}{dp:.1f} mm³/s")
        partes_en.append(f"peak {sig}{dp:.1f} mm³/s")
    if dur_p and dur_n and abs(float(dur_n) - float(dur_p)) >= 60.0:
        dm = int(round((float(dur_n) - float(dur_p)) / 60.0))
        sig = "+" if dm > 0 else ""
        partes_es.append(f"{sig}{dm} min")
        partes_en.append(f"{sig}{dm} min")

    if not partes_es:
        return None
    return {
        "disponible": True,
        "cruces_antes": cruces_p,
        "cruces_ahora": cruces_n,
        "pico_delta_mm3s": round(float(pico_n) - float(pico_p), 2) if (pico_p is not None and pico_n is not None) else None,
        "texto_es": "vs. anterior: " + " · ".join(partes_es[:2]),
        "texto_en": "vs. previous: " + " · ".join(partes_en[:2]),
    }


class _EstadoCompartido:
    """Estado seguro entre el hilo de laminado y la pestaña/ventana UI de OrcaSlicer."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.version = 0
        self.fuente = "Perfil vivo · OrcaSlicer"
        self.ultimo_analisis: dict[str, Any] | None = None
        self.ultima_telemetria: dict[str, Any] | None = None
        self.ultimo_hardware: dict[str, Any] = {}
        self.ultimo_resultado: dict[str, Any] | None = None
        self.ultimo_laminado_comparable: dict[str, Any] | None = None

    def _etiqueta_slice(self, analisis: dict[str, Any], prefijo: str = "Slice detectado") -> str:
        capas = analisis.get("total_capas_gcode") or (analisis.get("meta") or {}).get("total_capas_encabezado")
        dur = _formatear_duracion_corta(analisis.get("duracion_planeada_s"))
        gramos = (analisis.get("meta") or {}).get("filamento_estimado_g")
        partes = [prefijo]
        if capas:
            partes.append(f"{capas} capas")
        if dur:
            partes.append(dur)
        if gramos:
            partes.append(f"{gramos:.1f} g")
        if self.ultima_telemetria:
            partes.append("+ CSV")
        return " · ".join(partes)

    def guardar_laminado(
        self,
        analisis: dict[str, Any],
        hardware: dict[str, Any] | None = None,
        prefijo_fuente: str = "Slice detectado",
    ) -> tuple[dict[str, Any], int, str]:
        hw_in = dict(hardware or {})
        modelo_busq = hw_in.get("impresora") or (analisis.get("meta") or {}).get("modelo_impresora_gcode")
        img_resuelta = hw_in.get("imagen_impresora")
        if not (img_resuelta or {}).get("disponible") and modelo_busq:
            img_resuelta = _obtener_imagen_cacheada(modelo_busq)

        with self._lock:
            # C02: no heredar boquilla/material/rangos de un perfil o archivo previo.
            hw: dict[str, Any] = {k: v for k, v in hw_in.items() if v is not None}
            if img_resuelta is not None:
                hw["imagen_impresora"] = img_resuelta
            elif not hw.get("impresora") and self.ultimo_hardware.get("imagen_impresora") and not (analisis.get("meta") or {}).get("modelo_impresora_gcode"):
                hw["imagen_impresora"] = self.ultimo_hardware["imagen_impresora"]
            if "pipeline_activo" not in hw and self.ultimo_hardware.get("pipeline_activo") is not None:
                hw["pipeline_activo"] = self.ultimo_hardware["pipeline_activo"]
            if (analisis.get("meta") or {}).get("colores_filamento"):
                hw.pop("colores_filamento", None)
            if (analisis.get("meta") or {}).get("material_perfil"):
                hw.pop("material", None)
            sha_prev = ((self.ultimo_analisis or {}).get("meta") or {}).get("sha256_16")
            sha_nuevo = (analisis.get("meta") or {}).get("sha256_16")
            if sha_prev is None or sha_nuevo is None or sha_prev != sha_nuevo:
                self.ultima_telemetria = None
            res_anterior = self.ultimo_laminado_comparable or self.ultimo_resultado
            res = diagnosticar(analisis, telemetria=self.ultima_telemetria, hardware=hw)
            diff_ant = calcular_diff_laminados(res_anterior, res)
            if diff_ant is not None and isinstance(res.get("resumen_tarjetita"), dict):
                res["resumen_tarjetita"]["diff_anterior"] = diff_ant
            self.ultimo_analisis = analisis
            self.ultimo_hardware = hw
            self.ultimo_resultado = res
            if not (res.get("contexto") or {}).get("solo_perfil"):
                self.ultimo_laminado_comparable = res
            self.version += 1
            self.fuente = self._etiqueta_slice(analisis, prefijo=prefijo_fuente)
            return res, self.version, self.fuente

    def guardar_csv(self, telemetria: dict[str, Any], preset_respaldo: dict[str, Any] | None = None) -> tuple[dict[str, Any], int, str]:
        analisis_respaldo: dict[str, Any] | None = None
        hw_respaldo: dict[str, Any] = {}
        with self._lock:
            falta_analisis = self.ultimo_analisis is None
        if falta_analisis:
            analisis_respaldo, hw_respaldo = construir_analisis_desde_preset(preset_respaldo or {})

        with self._lock:
            self.ultima_telemetria = telemetria if telemetria.get("disponible") else None
            analisis = self.ultimo_analisis if self.ultimo_analisis is not None else analisis_respaldo
            hw = dict(self.ultimo_hardware) if self.ultimo_analisis is not None else {**hw_respaldo, **self.ultimo_hardware}
            assert analisis is not None
            res = diagnosticar(analisis, telemetria=self.ultima_telemetria, hardware=hw)
            self.ultimo_resultado = res
            self.version += 1
            archivo_csv = telemetria.get("archivo") or "CSV"
            if telemetria.get("disponible"):
                self.fuente = f"CSV: {archivo_csv}"
            else:
                self.fuente = f"CSV sin filas activas: {archivo_csv}"
            return res, self.version, self.fuente

    def guardar_perfil_vivo(
        self,
        preset_info: dict[str, Any],
        *,
        limpiar_telemetria: bool = False,
        limpiar_comparable: bool = False,
    ) -> tuple[dict[str, Any], int, str]:
        analisis, hw = construir_analisis_desde_preset(preset_info)
        with self._lock:
            if limpiar_telemetria:
                self.ultima_telemetria = None
            if limpiar_comparable:
                self.ultimo_laminado_comparable = None
            self.ultimo_hardware = hw
            self.ultimo_analisis = analisis
            res = diagnosticar(analisis, telemetria=self.ultima_telemetria, hardware=hw)
            self.ultimo_resultado = res
            self.version += 1
            self.fuente = "Perfil vivo · OrcaSlicer" + (" + CSV" if self.ultima_telemetria else "")
            return res, self.version, self.fuente

    def obtener_si_cambio(self, version_cliente: int) -> tuple[dict[str, Any] | None, int, str]:
        with self._lock:
            if self.ultimo_resultado is not None and self.version > version_cliente:
                return self.ultimo_resultado, self.version, self.fuente
            return None, self.version, self.fuente

    def obtener_actual(self) -> tuple[dict[str, Any] | None, int, str]:
        with self._lock:
            return self.ultimo_resultado, self.version, self.fuente


_ESTADO = _EstadoCompartido()


class _GestorDockOrca:
    """Coordina el panel rápido acoplable (296 px), la ventana de detalles y las notificaciones 3D."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.panel_dock: Any = None
        self.ventana_detalles: Any = None
        self.cerrado_por_usuario: bool = False
        self.ultima_notif_clave: tuple[str, str, str] | None = None
        self.foco_pendiente: str | None = None
        self.laminando: bool = False
        self.generacion_laminado: int = 0
        self.generacion_analizada: int = -1
        self.pendiente_publicar_ui: bool = False
        self.placa_invalidada_sin_slice: bool = False
        self.sha_ultimo_slice: str = ""
        self.hw_vivo_cache: dict[str, Any] = {}
        self.aviso_estado_dock: str | None = None

    def reiniciar(self) -> None:
        with self._lock:
            self.panel_dock = None
            self.ventana_detalles = None
            self.cerrado_por_usuario = False
            self.ultima_notif_clave = None
            self.foco_pendiente = None
            self.laminando = False
            self.generacion_laminado = 0
            self.generacion_analizada = -1
            self.pendiente_publicar_ui = False
            self.placa_invalidada_sin_slice = False
            self.sha_ultimo_slice = ""
            self.hw_vivo_cache = {}
            self.aviso_estado_dock = None

    def actualizar_hw_vivo(self, preset: dict[str, Any]) -> None:
        if not preset or not (preset.get("ajustes") or preset.get("nombre_impresora")):
            return
        try:
            _, hw = construir_analisis_desde_preset(preset)
            with self._lock:
                self.hw_vivo_cache = dict(hw)
        except Exception:
            pass

    def obtener_hw_vivo_cache(self) -> dict[str, Any]:
        with self._lock:
            return dict(self.hw_vivo_cache)

    def marcar_slice_analizado(self, sha16: str = "", generacion: int | None = None) -> bool:
        with self._lock:
            if generacion is not None and generacion != self.generacion_laminado:
                return False
            self.generacion_analizada = self.generacion_laminado
            self.pendiente_publicar_ui = True
            self.aviso_estado_dock = None
            if sha16:
                self.sha_ultimo_slice = sha16
            return True

    def cerrar_todo(self) -> None:
        with self._lock:
            p_dock = self.panel_dock
            w_det = self.ventana_detalles
            self.panel_dock = None
            self.ventana_detalles = None
        for obj in (p_dock, w_det):
            if obj is not None:
                try:
                    obj.close()
                except Exception:
                    pass

    def _ui_de(self, host_orca: Any | None) -> Any:
        modulo = host_orca if host_orca is not None else orca
        host = getattr(modulo, "host", None)
        return getattr(host, "ui", None)

    def soporta_dock(self, host_orca: Any | None = None) -> bool:
        ui = self._ui_de(host_orca)
        return callable(getattr(ui, "create_dock_panel", None))

    def dock_abierto(self) -> bool:
        with self._lock:
            p = self.panel_dock
        if p is None:
            return False
        try:
            return bool(p.is_open())
        except Exception:
            return False

    def abrir_dock(self, host_orca: Any | None = None, forzar: bool = True) -> bool:
        ui = self._ui_de(host_orca)
        if ui is None:
            return False
        create_dock = getattr(ui, "create_dock_panel", None)
        if not callable(create_dock):
            return self.abrir_ventana_detalles(host_orca)

        res, ver, fuente = _ESTADO.obtener_actual()
        if res is None:
            preset = leer_preset_vivo_orca(host_orca)
            if preset:
                self.actualizar_hw_vivo(preset)
                res, ver, fuente = _ESTADO.guardar_perfil_vivo(preset)
            else:
                an_v, hw_v = construir_analisis_desde_preset({})
                res = diagnosticar(an_v, hardware=hw_v)
                ver, fuente = 0, "Perfil en espera"

        with self._lock:
            if not forzar and self.cerrado_por_usuario:
                return False
            p_prev = self.panel_dock

        if p_prev is not None:
            try:
                if p_prev.is_open():
                    if hasattr(p_prev, "show"):
                        p_prev.show()
                    p_prev.post({"type": "datos", "datos": res, "version": ver, "fuente": fuente})
                    return True
            except Exception:
                pass

        html_dock = generar_html_dock(res, tema_inicial="dark", idioma_inicial="es")

        def _al_mensaje_dock(data: Any) -> None:
            resp = manejar_mensaje_ui(_normalizar_mensaje_ui(data), host_orca=host_orca)
            with self._lock:
                panel_act = self.panel_dock
            if resp is not None and panel_act is not None:
                try:
                    if panel_act.is_open():
                        panel_act.post(resp)
                except Exception:
                    pass

        def _al_cerrar_dock() -> None:
            with self._lock:
                self.panel_dock = None
                self.cerrado_por_usuario = True

        try:
            panel = create_dock(
                title=PLUGIN_NAME,
                html=html_dock,
                width=310,
                height=470,
                dock="right",
                on_message=_al_mensaje_dock,
                on_close=_al_cerrar_dock,
            )
            with self._lock:
                self.panel_dock = panel
                self.cerrado_por_usuario = False
            return True
        except Exception:
            return False

    def abrir_ventana_detalles(self, host_orca: Any | None = None, foco: str | None = None) -> bool:
        ui = self._ui_de(host_orca)
        create_win = getattr(ui, "create_window", None)
        if not callable(create_win):
            return False

        res, ver, fuente = _ESTADO.obtener_actual()
        if res is None:
            preset = leer_preset_vivo_orca(host_orca)
            if preset:
                self.actualizar_hw_vivo(preset)
                res, ver, fuente = _ESTADO.guardar_perfil_vivo(preset)
            else:
                an_v, hw_v = construir_analisis_desde_preset({})
                res = diagnosticar(an_v, hardware=hw_v)
                ver, fuente = 0, "Perfil en espera"

        with self._lock:
            self.foco_pendiente = foco
            win_prev = self.ventana_detalles

        if win_prev is not None:
            try:
                if win_prev.is_open():
                    if hasattr(win_prev, "show"):
                        win_prev.show()
                    win_prev.post({"type": "datos", "datos": res, "version": ver, "fuente": fuente, "foco": foco})
                    return True
            except Exception:
                pass

        html_full = generar_reporte_html(res, tema_inicial="macos27-dark")

        def _al_mensaje_win(data: Any) -> None:
            msg_norm = _normalizar_mensaje_ui(data)
            resp = manejar_mensaje_ui(msg_norm, host_orca=host_orca)
            if resp is not None and msg_norm.get("cmd") == "init":
                with self._lock:
                    fp = self.foco_pendiente
                    self.foco_pendiente = None
                if fp:
                    resp = dict(resp, foco=fp)
            with self._lock:
                w_act = self.ventana_detalles
            if resp is not None and w_act is not None:
                try:
                    if w_act.is_open():
                        w_act.post(resp)
                except Exception:
                    pass

        def _al_cerrar_win() -> None:
            with self._lock:
                self.ventana_detalles = None

        try:
            win = create_win(
                title=f"{PLUGIN_NAME} v{PLUGIN_VERSION}",
                html=html_full,
                width=1220,
                height=760,
                on_message=_al_mensaje_win,
                on_close=_al_cerrar_win,
            )
            with self._lock:
                self.ventana_detalles = win
            return True
        except Exception:
            return False

    def _invalidar_a_perfil(
        self,
        host_orca: Any | None,
        aviso: str | None = None,
        *,
        limpiar_telemetria: bool = True,
        limpiar_comparable: bool = False,
        marcar_placa_sin_slice: bool = False,
    ) -> None:
        """Limpia SIEMPRE el laminado previo al cambiar placa/proyecto o cancelar (incluso sin preset disponible)."""
        with self._lock:
            self.generacion_laminado += 1
            self.pendiente_publicar_ui = False
            if marcar_placa_sin_slice:
                self.placa_invalidada_sin_slice = True
        try:
            preset = leer_preset_vivo_orca(host_orca)
        except Exception:
            preset = {}
        if preset:
            self.actualizar_hw_vivo(preset)
        res, ver, fuente = _ESTADO.guardar_perfil_vivo(
            preset or {},
            limpiar_telemetria=limpiar_telemetria,
            limpiar_comparable=limpiar_comparable,
        )
        self._postear_en_paneles({"type": "datos", "datos": res, "version": ver, "fuente": fuente, "laminando": False})
        if aviso:
            self._postear_en_paneles({"type": "estado", "texto": aviso})

    def registrar_evento_ciclo(self, host_orca: Any | None, event: Any, ctx: Any) -> None:
        """Escucha eventos oficiales de OrcaSlicer 2.5+ respetando separación estricta worker vs. hilo UI.

        - `SliceStarted` y `GCodeExportFinished` llegan en el hilo de laminado: nunca tocan la UI.
          El análisis pesado ocurre en el worker thread (`psGCodePostProcess` o `GCodeExportFinished`).
        - `SlicingJobComplete`, `PresetSelected`, `ProjectOpened`, `NewProject`, `PlateSelected` llegan
          en el hilo UI: publican una sola vez en paneles/notificación o invalidan resultados viejos.
        """
        nombre = str(getattr(event, "name", event) or "")
        code_raw = getattr(ctx, "code", "Ok")
        code = str(getattr(code_raw, "name", code_raw) or "Ok")
        msg = str(getattr(ctx, "msg", "") or "").strip()

        if nombre == "SliceStarted":
            with self._lock:
                self.generacion_laminado += 1
                self.laminando = True
                self.pendiente_publicar_ui = False
                self.placa_invalidada_sin_slice = False
                self.aviso_estado_dock = None
            return

        if nombre == "GCodeExportFinished":
            # Modo 100 % Low risk (0 popups): no abrimos rutas fuera de psGCodePostProcess.
            # Sólo avisamos si el usuario exportó .bgcode binario no compatible.
            if code == "Ok" and msg and msg.lower().endswith(".bgcode"):
                with self._lock:
                    self.aviso_estado_dock = "Formato .bgcode binario no compatible; exporta G-code ASCII."
            return

        if nombre == "SlicingJobComplete":
            # Hilo UI: único punto de publicación en dock/ventana/notificación
            with self._lock:
                self.laminando = False
                debe_publicar = self.pendiente_publicar_ui
                self.pendiente_publicar_ui = False
                gen_ok = self.generacion_analizada == self.generacion_laminado
                aviso_err = self.aviso_estado_dock
                self.aviso_estado_dock = None

            if code != "Ok":
                msg_c = "Laminado con error; reporte anterior descartado." if code == "Error" else "Laminado cancelado."
                self._invalidar_a_perfil(host_orca, aviso=msg_c)
                return

            if debe_publicar and gen_ok:
                res_act, ver_act, fuente_act = _ESTADO.obtener_actual()
                if res_act is not None:
                    self.notificar_nuevo_laminado(host_orca, res_act, ver_act, fuente_act)
                return

            # Si el usuario laminó pero psGCodePostProcess aún no corrió (corre al exportar/enviar),
            # invalidar el reporte de la pieza anterior conservando la referencia comparable para `2->0 cruces`.
            msg_def = aviso_err or "Laminado nuevo: exporta/envía con Slicing pipeline o abre el .gcode."
            self._invalidar_a_perfil(host_orca, aviso=msg_def, limpiar_telemetria=True, limpiar_comparable=False)
            return

        if nombre in ("PresetSelected", "ProjectOpened", "NewProject", "PlateSelected"):
            cambio_placa_o_proy = nombre in ("ProjectOpened", "NewProject", "PlateSelected")
            self._invalidar_a_perfil(
                host_orca,
                limpiar_telemetria=True,
                limpiar_comparable=cambio_placa_o_proy,
                marcar_placa_sin_slice=cambio_placa_o_proy,
            )

    def _postear_en_paneles(self, payload: dict[str, Any]) -> bool:
        dock_vivo = False
        with self._lock:
            p_dock = self.panel_dock
            w_det = self.ventana_detalles
        if p_dock is not None:
            try:
                if p_dock.is_open():
                    p_dock.post(payload)
                    dock_vivo = True
            except Exception:
                pass
        if w_det is not None:
            try:
                if w_det.is_open():
                    w_det.post(payload)
            except Exception:
                pass
        return dock_vivo

    def notificar_nuevo_laminado(
        self,
        host_orca: Any | None,
        res: dict[str, Any],
        ver: int,
        fuente: str,
    ) -> bool:
        """Actualiza paneles abiertos y lanza 1 sola notificación discreta si hay conflicto nuevo (hilo UI)."""
        payload = {"type": "datos", "datos": res, "version": ver, "fuente": fuente, "laminando": False}
        dock_vivo = self._postear_en_paneles(payload)

        if dock_vivo:
            return False

        tarj = res.get("resumen_tarjetita") or {}
        estado = str(tarj.get("estado") or "LISTO")
        if estado not in ("REVISAR", "AVISO"):
            return False

        hallazgos = tarj.get("hallazgos") or []
        prim = hallazgos[0] if hallazgos else {}
        sha16 = str((res.get("contexto") or {}).get("sha256_16") or "")
        clave = (sha16, estado, str(prim.get("codigo") or ""))
        with self._lock:
            if self.ultima_notif_clave == clave:
                return False

        ui = self._ui_de(host_orca)
        push_fn = getattr(ui, "push_notification", None)
        if not callable(push_fn):
            return False

        tit = str(prim.get("titulo_es") or (res.get("cuello_botella") or {}).get("titulo") or "Revisa tu laminado")
        z_mm = prim.get("z_mm")
        z_txt = f" (Z {float(z_mm):.1f} mm)" if z_mm is not None else ""
        texto = f"Replix Check: {tit}{z_txt}."

        def _al_clic_notif() -> bool:
            self.abrir_dock(host_orca, forzar=True)
            return True

        lvl_enum = getattr(ui, "NotificationLevel", None)
        if estado == "AVISO":
            lvl = getattr(lvl_enum, "WarningNotificationLevel", 1)
        else:
            lvl = getattr(lvl_enum, "SeriousWarningNotificationLevel", 2)

        enviada = False
        try:
            # Firma oficial OrcaSlicer (`PluginHostUi.cpp`): push_notification(level, text, hyper_text=..., on_click=...)
            push_fn(lvl, texto, hyper_text="Abrir Replix Check", on_click=_al_clic_notif)
            enviada = True
        except TypeError:
            try:
                push_fn(lvl, texto, "Abrir Replix Check", _al_clic_notif)
                enviada = True
            except Exception:
                enviada = False
        except Exception:
            enviada = False

        if enviada:
            with self._lock:
                self.ultima_notif_clave = clave
        return enviada


_DOCK = _GestorDockOrca()


def _normalizar_valor_cfg(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, (list, tuple)):
        return ";".join(str(x) for x in val if x is not None)
    return str(val)


def leer_preset_vivo_orca(host_orca: Any | None = None) -> dict[str, Any]:
    """Lee en memoria (0 permisos de disco) el perfil activo de OrcaSlicer."""
    modulo = host_orca if host_orca is not None else orca
    if modulo is None:
        return {}
    host = getattr(modulo, "host", None)
    pb_fn = getattr(host, "preset_bundle", None)
    if not callable(pb_fn):
        return {}
    try:
        pb = pb_fn()
    except Exception:
        return {}
    if pb is None:
        return {}

    ajustes: dict[str, str] = {}
    claves_interes = (
        "printer_model",
        "nozzle_diameter",
        "nozzle_type",
        "layer_height",
        "initial_layer_print_height",
        "nozzle_temperature",
        "nozzle_temperature_initial_layer",
        "curr_bed_type",
        "bed_temperature",
        "bed_temperature_initial_layer",
        "hot_plate_temp",
        "hot_plate_temp_initial_layer",
        "textured_plate_temp",
        "textured_plate_temp_initial_layer",
        "cool_plate_temp",
        "cool_plate_temp_initial_layer",
        "eng_plate_temp",
        "eng_plate_temp_initial_layer",
        "supertack_plate_temp",
        "supertack_plate_temp_initial_layer",
        "chamber_temperature",
        "filament_type",
        "filament_colour",
        "extruder_colour",
        "default_filament_colour",
        "filament_max_volumetric_speed",
        "filament_flow_ratio",
        "filament_diameter",
        "filament_settings_id",
        "print_settings_id",
        "enable_pressure_advance",
        "pressure_advance",
        "fan_min_speed",
        "fan_max_speed",
        "retraction_length",
        "slicing_pipeline_plugin",
    )

    full_val_fn = getattr(pb, "full_config_value", None)
    if callable(full_val_fn):
        for clave in claves_interes:
            try:
                v = full_val_fn(clave)
            except Exception:
                v = None
            txt = _normalizar_valor_cfg(v)
            if txt:
                ajustes[clave] = txt

    nombre_impresora = None
    try:
        pr = pb.current_printer_preset()
        if pr is not None:
            nombre_impresora = getattr(pr, "name", None)
            for k in ("printer_model", "nozzle_diameter", "nozzle_type"):
                if k not in ajustes:
                    try:
                        txt = _normalizar_valor_cfg(pr.config_value(k))
                        if txt:
                            ajustes[k] = txt
                    except Exception:
                        pass
    except Exception:
        pass

    nombres_fil: list[str] = []
    colores_presets: list[str] = []
    tipos_presets: list[str] = []
    try:
        fils = pb.current_filament_presets() or []
        for fp in fils:
            if fp is None:
                continue
            nm = getattr(fp, "name", None)
            if nm:
                nombres_fil.append(str(nm))
            try:
                c = _normalizar_valor_cfg(fp.config_value("filament_colour"))
                if c:
                    colores_presets.append(c)
            except Exception:
                pass
            try:
                t = _normalizar_valor_cfg(fp.config_value("filament_type"))
                if t:
                    tipos_presets.append(t)
            except Exception:
                pass
    except Exception:
        pass

    if colores_presets and not ajustes.get("filament_colour"):
        ajustes["filament_colour"] = ";".join(colores_presets)
    if tipos_presets and not ajustes.get("filament_type"):
        ajustes["filament_type"] = ";".join(tipos_presets)
    if nombres_fil and not ajustes.get("filament_settings_id"):
        ajustes["filament_settings_id"] = ";".join(nombres_fil)

    try:
        proc = pb.current_print_preset()
        if proc is not None and not ajustes.get("print_settings_id"):
            nm = getattr(proc, "name", None)
            if nm:
                ajustes["print_settings_id"] = str(nm)
    except Exception:
        pass

    return {
        "ajustes": ajustes,
        "nombre_impresora_preset": nombre_impresora,
        "nombres_filamentos": nombres_fil,
    }


def construir_analisis_desde_preset(preset_info: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Convierte el perfil vivo de OrcaSlicer en `(analisis_gcode, hardware)` puro para `diagnosticar`."""
    ajustes = dict(preset_info.get("ajustes") or {})
    cama_cuerpo, cama_c1, tipo_placa = resolver_temperatura_cama(ajustes)
    colores = extraer_colores_filamento(ajustes, max_colores=16)

    modelo_raw = limpiar_texto_valor(ajustes.get("printer_model")) or str(preset_info.get("nombre_impresora_preset") or "")
    impresora = modelo_raw or "OrcaSlicer (perfil activo)"

    nozzle_raw = limpiar_texto_valor(ajustes.get("nozzle_type")).lower()
    boq_mat = normalizar_material_boquilla(nozzle_raw) or _MAPA_BOQUILLA_ORCA.get(nozzle_raw) or (nozzle_raw if nozzle_raw else None)

    material, _ = resolver_filamentos_usados(ajustes.get("filament_type"), [])
    if not material and preset_info.get("nombres_filamentos"):
        material = str(preset_info["nombres_filamentos"][0])

    boq_c1 = primer_numero(ajustes.get("nozzle_temperature_initial_layer"))
    boq_cuerpo = primer_numero(ajustes.get("nozzle_temperature"))
    flujo_max = primer_numero(ajustes.get("filament_max_volumetric_speed"))
    boq_diam = primer_numero(ajustes.get("nozzle_diameter"))
    capa_mm = primer_numero(ajustes.get("layer_height"))
    pipe_cfg = str(ajustes.get("slicing_pipeline_plugin") or "").lower()
    pipeline_activo = ("replix" in pipe_cfg)

    meta = {
        "archivo": "Perfil vivo · OrcaSlicer",
        "solo_perfil": True,
        "sha256_16": "vivo-orca",
        "tamano_bytes": None,
        "laminador": {"nombre": "OrcaSlicer", "version": "2.5+", "firma": "OrcaSlicer Plugin API"},
        "total_parametros_gcode": len(ajustes),
        "total_capas_encabezado": None,
        "duracion_estimada_s": None,
        "filamento_estimado_g": None,
        "boquilla_diametro_mm": boq_diam,
        "altura_capa_mm": capa_mm,
        "altura_primera_capa_mm": primer_numero(ajustes.get("initial_layer_print_height")),
        "boquilla_temp_c": boq_cuerpo,
        "boquilla_temp_capa1_c": boq_c1,
        "cama_temp_c": cama_cuerpo,
        "cama_temp_capa1_c": cama_c1,
        "tipo_placa": tipo_placa,
        "camara_temp_c": primer_numero(ajustes.get("chamber_temperature")),
        "flujo_max_perfil_mm3s": flujo_max,
        "flujo_ratio": primer_numero(ajustes.get("filament_flow_ratio")),
        "diametro_filamento_mm": primer_numero(ajustes.get("filament_diameter")) or 1.75,
        "material_perfil": material or "No declarado",
        "materiales_por_slot": limpiar_texto_valor(ajustes.get("filament_type")),
        "nombre_perfil_filamento": limpiar_texto_valor(ajustes.get("filament_settings_id")),
        "nombre_perfil_proceso": limpiar_texto_valor(ajustes.get("print_settings_id")),
        "modelo_impresora_gcode": modelo_raw,
        "pa_habilitado": limpiar_texto_valor(ajustes.get("enable_pressure_advance")).split(";")[0].split(",")[0].strip(),
        "pa_valor": primer_numero(ajustes.get("pressure_advance")),
        "fan_min_pct": primer_numero(ajustes.get("fan_min_speed")),
        "fan_max_pct": primer_numero(ajustes.get("fan_max_speed")),
        "retraccion_mm": primer_numero(ajustes.get("retraction_length")),
        "colores_filamento": colores,
        "claves_ocultadas": [],
    }

    analisis = {
        "meta": meta,
        "prueba_calibracion": {"reconocida": False, "tipo": None, "regla": None, "escalones": []},
        "total_capas_gcode": 0,
        "z_max_mm": None,
        "duracion_planeada_s": None,
        "boquilla_capa1_gcode_c": boq_c1 or boq_cuerpo,
        "boquilla_cuerpo_gcode_c": boq_cuerpo,
        "flujo_pico_p98_mm3s": None,
        "flujo_pico_max_mm3s": None,
        "capas_plan": [],
    }

    hardware = {
        "impresora": impresora if modelo_raw else None,
        "imagen_impresora": _obtener_imagen_cacheada(modelo_raw or preset_info.get("nombre_impresora_preset")),
        "colores_filamento": colores or None,
        "boquilla_diametro_mm": boq_diam,
        "boquilla_material": boq_mat,
        "material": material or None,
        "pipeline_activo": pipeline_activo,
    }
    return analisis, hardware


def _normalizar_mensaje_ui(data: Any) -> dict[str, Any]:
    """Normaliza mensajes del WebView aceptando dict, JSON str o bytes (compatibilidad Pages/Dock)."""
    if isinstance(data, dict):
        return data
    if isinstance(data, (str, bytes)):
        try:
            parsed = json.loads(data.decode("utf-8", errors="replace") if isinstance(data, bytes) else data)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return {}
    return {}


def manejar_mensaje_ui(
    mensaje: dict[str, Any],
    host_orca: Any | None = None,
) -> dict[str, Any] | None:
    """Procesa mensajes del WebView (pestaña o ventana) con 0 permisos de disco."""
    mensaje = _normalizar_mensaje_ui(mensaje)
    cmd = str(mensaje.get("cmd") or "").strip()

    if cmd in ("init", "dock_ready"):
        res, ver, fuente = _ESTADO.obtener_actual()
        if res is None:
            preset = leer_preset_vivo_orca(host_orca)
            if preset:
                _DOCK.actualizar_hw_vivo(preset)
                res, ver, fuente = _ESTADO.guardar_perfil_vivo(preset)
            else:
                an_v, hw_v = construir_analisis_desde_preset({})
                res = diagnosticar(an_v, hardware=hw_v)
                ver, fuente = 0, "Perfil en espera"
        return {"type": "datos", "datos": res, "version": ver, "fuente": fuente, "laminando": _DOCK.laminando}

    if cmd == "abrir_dock":
        _DOCK.abrir_dock(host_orca, forzar=True)
        return None

    if cmd == "ver_detalles":
        foco = str(mensaje.get("foco") or "").strip() or None
        _DOCK.abrir_ventana_detalles(host_orca, foco=foco)
        return None

    if cmd in ("sync", "dock_sync"):
        ver_cli = int(mensaje.get("version") or 0)
        res, ver, fuente = _ESTADO.obtener_si_cambio(ver_cli)
        if res is not None:
            return {"type": "datos", "datos": res, "version": ver, "fuente": fuente, "laminando": _DOCK.laminando}
        # Si en el arranque preset_bundle() aún no estaba listo (ver==0), reintentar limpiamente
        if ver_cli == 0 and _ESTADO.version == 0:
            preset = leer_preset_vivo_orca(host_orca)
            if preset:
                _DOCK.actualizar_hw_vivo(preset)
                res_p, ver_p, fuente_p = _ESTADO.guardar_perfil_vivo(preset)
                return {"type": "datos", "datos": res_p, "version": ver_p, "fuente": fuente_p, "laminando": _DOCK.laminando}
        if cmd == "dock_sync" and bool(mensaje.get("laminando")) != bool(_DOCK.laminando):
            return {"type": "laminando", "laminando": _DOCK.laminando}
        return None

    if cmd == "leer_perfil":
        preset = leer_preset_vivo_orca(host_orca)
        if preset:
            _DOCK.actualizar_hw_vivo(preset)
            res, ver, fuente = _ESTADO.guardar_perfil_vivo(preset)
            return {"type": "datos", "datos": res, "version": ver, "fuente": fuente}
        return {"type": "estado", "texto": "Perfil de OrcaSlicer aún no disponible"}

    if cmd == "cargar_gcode":
        nombre = str(mensaje.get("nombre") or "archivo.gcode")
        b64 = str(mensaje.get("b64") or "")
        if len(b64) > _MAX_B64_CHARS:
            return {"type": "estado", "texto": "Archivo G-code supera 25 MB"}
        try:
            crudo = base64.b64decode(b64, validate=False)
            if len(crudo) > _MAX_BYTES_SUBIDA:
                return {"type": "estado", "texto": "Archivo G-code supera 25 MB"}
            preset = leer_preset_vivo_orca(host_orca)
            _DOCK.actualizar_hw_vivo(preset)
            _, hw_vivo = construir_analisis_desde_preset(preset)
            analisis = analizar_gcode_orca_bytes(crudo, nombre=nombre)
            meta_gc = analisis.get("meta") or {}
            res, ver, fuente = _ESTADO.guardar_laminado(
                analisis,
                hardware={
                    "impresora": hw_vivo.get("impresora") if not meta_gc.get("modelo_impresora_gcode") else None,
                    "imagen_impresora": hw_vivo.get("imagen_impresora"),
                    "boquilla_diametro_mm": hw_vivo.get("boquilla_diametro_mm"),
                    "boquilla_material": hw_vivo.get("boquilla_material"),
                    "pipeline_activo": hw_vivo.get("pipeline_activo"),
                },
                prefijo_fuente=f"G-code: {nombre}",
            )
            return {"type": "datos", "datos": res, "version": ver, "fuente": fuente}
        except ErrorTamanoArchivo as exc:
            return {"type": "estado", "texto": str(exc)}
        except Exception as exc:
            return {"type": "estado", "texto": f"No se pudo leer G-code ({type(exc).__name__})"}

    if cmd == "cargar_csv":
        nombre = str(mensaje.get("nombre") or "telemetria.csv")
        b64 = str(mensaje.get("b64") or "")
        if len(b64) > _MAX_B64_CHARS:
            return {"type": "estado", "texto": "Archivo CSV supera 25 MB"}
        try:
            crudo = base64.b64decode(b64, validate=False)
            if len(crudo) > _MAX_BYTES_SUBIDA:
                return {"type": "estado", "texto": "Archivo CSV supera 25 MB"}
            preset = leer_preset_vivo_orca(host_orca)
            tel = leer_telemetria_csv_bytes(crudo, nombre=nombre)
            res, ver, fuente = _ESTADO.guardar_csv(tel, preset_respaldo=preset)
            return {"type": "datos", "datos": res, "version": ver, "fuente": fuente}
        except ErrorTamanoArchivo as exc:
            return {"type": "estado", "texto": str(exc)}
        except Exception as exc:
            return {"type": "estado", "texto": f"No se pudo leer CSV ({type(exc).__name__})"}

    return None


def generar_html_inicial_orca(host_orca: Any | None = None, tema_inicial: str = "macos27-dark") -> str:
    """Construye el HTML completo de Replix Check con el último slice del pipeline o el perfil vivo."""
    res, _, _ = _ESTADO.obtener_actual()
    if res is None:
        preset = leer_preset_vivo_orca(host_orca)
        if preset:
            _DOCK.actualizar_hw_vivo(preset)
            res, _, _ = _ESTADO.guardar_perfil_vivo(preset)
        else:
            an_v, hw_v = construir_analisis_desde_preset({})
            res = diagnosticar(an_v, hardware=hw_v)
    return generar_reporte_html(res, tema_inicial=tema_inicial)


def procesar_gcode_post_laminado(gcode_path: str | Path) -> dict[str, Any]:
    """Ejecutado por el hook oficial `psGCodePostProcess` (hilo worker, carpeta pre-aprobada, 0 popups, 0 UI)."""
    with _DOCK._lock:
        gen_inicio = _DOCK.generacion_laminado
        placa_invalidada = _DOCK.placa_invalidada_sin_slice
    analisis = analizar_gcode_orca(gcode_path)
    hw_cache = _DOCK.obtener_hw_vivo_cache()
    meta_gc = analisis.get("meta") or {}
    hw_post = {
        "impresora": hw_cache.get("impresora") if not meta_gc.get("modelo_impresora_gcode") else None,
        "imagen_impresora": hw_cache.get("imagen_impresora"),
        "boquilla_diametro_mm": hw_cache.get("boquilla_diametro_mm"),
        "boquilla_material": hw_cache.get("boquilla_material"),
        "pipeline_activo": True,
    }
    with _DOCK._lock:
        if placa_invalidada or _DOCK.placa_invalidada_sin_slice or _DOCK.generacion_laminado != gen_inicio:
            # El usuario cambió de placa/proyecto antes o durante el hook: descartar sin pisar el estado activo
            return diagnosticar(analisis, hardware=hw_post)
        res, _, _ = _ESTADO.guardar_laminado(analisis, hardware=hw_post, prefijo_fuente="Slice Orca")
        sha16 = str((res.get("contexto") or {}).get("sha256_16") or "")
        _DOCK.generacion_analizada = _DOCK.generacion_laminado
        _DOCK.pendiente_publicar_ui = True
        _DOCK.aviso_estado_dock = None
        if sha16:
            _DOCK.sha_ultimo_slice = sha16
    return res


def _ruta_icono_local() -> str:
    """Devuelve la ruta al `icon.png` junto al plugin si existe (raíz pre-aprobada de OrcaSlicer)."""
    try:
        p = Path(__file__).resolve().with_name("icon.png")
        if p.exists() and p.is_file():
            return str(p)
    except Exception:
        pass
    return ""


def registrar_en_orca(modulo_orca: Any | None = None) -> dict[str, Any]:
    """Registra pestaña (`Pages`), hook pre-aprobado (`Slicing`) y script (`</>`) en OrcaSlicer 2.5+."""
    m = modulo_orca if modulo_orca is not None else orca
    if m is None:
        return {"registradas": []}

    registradas: list[str] = []

    pages_mod = getattr(m, "pages", None)
    pages_base = getattr(pages_mod, "PagesPluginCapabilityBase", None)
    if pages_base is not None:
        class ReplixCheckPage(pages_base):  # type: ignore[misc, valid-type]
            def get_name(self) -> str:
                return PLUGIN_NAME

            def get_icon(self) -> str:
                return _ruta_icono_local()

            def get_ui(self) -> str:
                return generar_html_inicial_orca(host_orca=m, tema_inicial="macos27-dark")

            def on_message(self, data: Any) -> None:
                resp = manejar_mensaje_ui(_normalizar_mensaje_ui(data), host_orca=m)
                if resp is not None:
                    self.post_message(resp)

        m.register_capability(ReplixCheckPage)
        registradas.append("page")

    slicing_mod = getattr(m, "slicing", None)
    slicing_base = getattr(slicing_mod, "SlicingPipelineCapabilityBase", None)
    if slicing_base is not None:
        class ReplixCheckSlicingHook(slicing_base):  # type: ignore[misc, valid-type]
            def get_name(self) -> str:
                return "Replix Check (Auto Pre-flight)"

            def execute(self, ctx: Any) -> Any:
                step_enum = getattr(slicing_mod, "Step", None)
                paso_post = getattr(step_enum, "psGCodePostProcess", None)
                if paso_post is not None and getattr(ctx, "step", None) != paso_post:
                    return m.ExecutionResult.success()
                ruta = getattr(ctx, "gcode_path", None)
                if not ruta:
                    return m.ExecutionResult.success("Replix Check: sin ruta de G-code.")
                try:
                    # Hilo de laminado (worker): sólo analizar y guardar estado; UI publica en SlicingJobComplete
                    res = procesar_gcode_post_laminado(ruta)
                    titulo = (res.get("cuello_botella") or {}).get("titulo") or "Pre-vuelo listo"
                    return m.ExecutionResult.success(f"Replix Check: {titulo}")
                except Exception as exc:
                    return m.ExecutionResult.success(f"Replix Check omitido ({type(exc).__name__})")

        m.register_capability(ReplixCheckSlicingHook)
        registradas.append("slicing")

    script_mod = getattr(m, "script", None)
    script_base = getattr(script_mod, "ScriptPluginCapabilityBase", None)
    if script_base is not None:
        class ReplixCheckWindowScript(script_base):  # type: ignore[misc, valid-type]
            def get_name(self) -> str:
                return "Open Replix Check"

            def on_load(self) -> None:
                try:
                    if _DOCK.soporta_dock(m):
                        _DOCK.abrir_dock(m, forzar=False)
                except Exception:
                    pass

            def on_unload(self) -> None:
                try:
                    _DOCK.cerrar_todo()
                except Exception:
                    pass

            def on_lifecycle_event(self, event: Any, ctx: Any) -> None:
                try:
                    _DOCK.registrar_evento_ciclo(m, event, ctx)
                except Exception:
                    pass

            def execute(self) -> Any:
                # Nivel 1: abrir tarjetita acoplable de ~300 px junto al visor 3D (disponible desde 2.5.0+)
                if _DOCK.soporta_dock(m):
                    ok_dock = _DOCK.abrir_dock(m, forzar=True)
                    if ok_dock:
                        return m.ExecutionResult.success("Replix Check: panel rápido abierto.")
                # Respaldo unificado: reutilizar el gestor de ventana de detalles (sin ventana paralela)
                if _DOCK.abrir_ventana_detalles(m):
                    return m.ExecutionResult.success("Replix Check: ventana de detalles abierta.")
                return m.ExecutionResult.failure(
                    getattr(getattr(m, "PluginResult", None), "RecoverableError", 1),
                    "No se pudo abrir el panel ni la ventana de Replix Check.",
                )

            def on_cancelled(self) -> None:
                pass

        m.register_capability(ReplixCheckWindowScript)
        registradas.append("script")

    return {"registradas": registradas}


if orca is not None:
    @orca.plugin
    class ReplixCheckOrcaPackage(orca.base):  # type: ignore[misc]
        def register_capabilities(self) -> None:
            registrar_en_orca(orca)
