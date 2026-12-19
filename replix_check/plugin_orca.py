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
import queue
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
            res = diagnosticar(analisis, telemetria=self.ultima_telemetria, hardware=hw)
            self.ultimo_analisis = analisis
            self.ultimo_hardware = hw
            self.ultimo_resultado = res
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

    def guardar_perfil_vivo(self, preset_info: dict[str, Any]) -> tuple[dict[str, Any], int, str]:
        analisis, hw = construir_analisis_desde_preset(preset_info)
        with self._lock:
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


def manejar_mensaje_ui(
    mensaje: dict[str, Any],
    host_orca: Any | None = None,
) -> dict[str, Any] | None:
    """Procesa mensajes del WebView (pestaña o ventana) con 0 permisos de disco."""
    cmd = str((mensaje or {}).get("cmd") or "").strip()

    if cmd == "init":
        res, ver, fuente = _ESTADO.obtener_actual()
        if res is None:
            preset = leer_preset_vivo_orca(host_orca)
            res, ver, fuente = _ESTADO.guardar_perfil_vivo(preset)
        return {"type": "datos", "datos": res, "version": ver, "fuente": fuente}

    if cmd == "sync":
        ver_cli = int(mensaje.get("version") or 0)
        res, ver, fuente = _ESTADO.obtener_si_cambio(ver_cli)
        if res is not None:
            return {"type": "datos", "datos": res, "version": ver, "fuente": fuente}
        return None

    if cmd == "leer_perfil":
        preset = leer_preset_vivo_orca(host_orca)
        res, ver, fuente = _ESTADO.guardar_perfil_vivo(preset)
        return {"type": "datos", "datos": res, "version": ver, "fuente": fuente}

    if cmd == "cargar_gcode":
        nombre = str(mensaje.get("nombre") or "archivo.gcode")
        b64 = str(mensaje.get("b64") or "")
        if len(b64) > _MAX_B64_CHARS:
            return {"type": "estado", "texto": "Archivo G-code supera 25 MB"}
        try:
            crudo = base64.b64decode(b64, validate=False)
            if len(crudo) > _MAX_BYTES_SUBIDA:
                return {"type": "estado", "texto": "Archivo G-code supera 25 MB"}
            analisis = analizar_gcode_orca_bytes(crudo, nombre=nombre)
            preset = leer_preset_vivo_orca(host_orca)
            _, hw_vivo = construir_analisis_desde_preset(preset)
            meta_gc = analisis.get("meta") or {}
            # C02: pasar explícitamente hardware vivo junto al del G-code para detectar discrepancias sin ocultar bloqueos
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
            tel = leer_telemetria_csv_bytes(crudo, nombre=nombre)
            preset = leer_preset_vivo_orca(host_orca)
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
        res, _, _ = _ESTADO.guardar_perfil_vivo(preset)
    return generar_reporte_html(res, tema_inicial=tema_inicial)


def procesar_gcode_post_laminado(gcode_path: str | Path) -> dict[str, Any]:
    """Ejecutado por el hook oficial `psGCodePostProcess` (carpeta pre-aprobada, 0 popups, 0 UI)."""
    analisis = analizar_gcode_orca(gcode_path)
    res, _, _ = _ESTADO.guardar_laminado(analisis, hardware={"pipeline_activo": True}, prefijo_fuente="Slice Orca")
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
                resp = manejar_mensaje_ui(data if isinstance(data, dict) else {}, host_orca=m)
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
            window: Any = None
            _cola: queue.Queue[dict[str, Any]] | None = None
            _cancelado = False

            def get_name(self) -> str:
                return "Open Replix Check"

            def execute(self) -> Any:
                if self.window is not None and self.window.is_open():
                    return m.ExecutionResult.success("Replix Check ya está abierto.")
                cola: queue.Queue[dict[str, Any]] = queue.Queue()
                self._cola = cola
                self._cancelado = False
                try:
                    html = generar_html_inicial_orca(host_orca=m, tema_inicial="macos27-dark")
                    self.window = m.host.ui.create_window(
                        title=f"{PLUGIN_NAME} v{PLUGIN_VERSION}",
                        html=html,
                        width=1180,
                        height=760,
                        on_message=self._al_mensaje,
                        on_close=lambda: cola.put({"cmd": "_close"}),
                    )
                    while True:
                        ev = cola.get()
                        if self._cancelado or ev.get("cmd") == "_close":
                            return m.ExecutionResult.success("Replix Check cerrado.")
                except Exception as exc:
                    return m.ExecutionResult.failure(
                        getattr(getattr(m, "PluginResult", None), "RecoverableError", 1),
                        f"No se pudo abrir la ventana de Replix Check: {exc}",
                    )
                finally:
                    self._cola = None
                    self.window = None

            def on_cancelled(self) -> None:
                self._cancelado = True
                if self._cola is not None:
                    self._cola.put({"cmd": "_close"})

            def _al_mensaje(self, data: Any) -> None:
                resp = manejar_mensaje_ui(data if isinstance(data, dict) else {}, host_orca=m)
                win = self.window
                if resp is not None and win is not None and win.is_open():
                    win.post(resp)

        m.register_capability(ReplixCheckWindowScript)
        registradas.append("script")

    return {"registradas": registradas}


if orca is not None:
    @orca.plugin
    class ReplixCheckOrcaPackage(orca.base):  # type: ignore[misc]
        def register_capabilities(self) -> None:
            registrar_en_orca(orca)
