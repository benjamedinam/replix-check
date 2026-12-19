"""Resolución local de imagen de impresora (transparente PNG desde el laminador instalado).

Reglas:
- 100 % offline y legal: nunca descarga fotos de internet ni redistribuye imágenes con copyright.
- Busca primero una imagen declarada por el usuario (`--imagen-impresora`), luego la miniatura
  `*_cover.png` que OrcaSlicer (u otro laminador) ya trae instalada localmente en la PC del usuario.
- Si no encuentra ninguna, devuelve `None` para que el reporte use su vector SVG limpio.
"""

from __future__ import annotations

import base64
import os
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

_ALIAS_MODELOS = {
    "cc2": "elegoo centauri carbon 2",
    "elegoo cc2": "elegoo centauri carbon 2",
    "centauri carbon 2": "elegoo centauri carbon 2",
    "cc1": "elegoo centauri carbon",
    "elegoo cc1": "elegoo centauri carbon",
    "x1c": "bambu lab x1 carbon",
    "p1s": "bambu lab p1s",
    "a1": "bambu lab a1",
    "a1 mini": "bambu lab a1 mini",
}

_RUTAS_LAMINADORES_DEFECTO = (
    Path(r"C:\Program Files\OrcaSlicer\resources\profiles"),
    Path(r"C:\Program Files\ElegooSlicer\resources\profiles"),
    Path(r"C:\Program Files\Bambu Studio\resources\profiles"),
    Path("/Applications/OrcaSlicer.app/Contents/Resources/profiles"),
    Path("/usr/share/OrcaSlicer/resources/profiles"),
)

_MAX_BYTES_IMAGEN = 2 * 1024 * 1024  # 2 MB tope de seguridad para incrustar en HTML


def _norm_img(texto: str) -> str:
    s = unicodedata.normalize("NFKD", texto.strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def _expandir_modelo(nombre: str | None) -> str:
    if not nombre:
        return ""
    n = _norm_img(nombre)
    if n in _ALIAS_MODELOS:
        return _ALIAS_MODELOS[n]
    # Quitar sufijos tipo "0.4 nozzle"
    n_sin_boq = re.sub(r"\b0\.\d+\s*nozzle\b", "", n).strip()
    if n_sin_boq in _ALIAS_MODELOS:
        return _ALIAS_MODELOS[n_sin_boq]
    return n_sin_boq


def _codificar_data_uri(ruta: Path) -> str | None:
    try:
        if not ruta.exists() or not ruta.is_file():
            return None
        if ruta.stat().st_size > _MAX_BYTES_IMAGEN:
            return None
        ext = ruta.suffix.lower()
        mime = {
            ".png": "image/png",
            ".webp": "image/webp",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".svg": "image/svg+xml",
        }.get(ext)
        if not mime:
            return None
        b64 = base64.b64encode(ruta.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{b64}"
    except (OSError, PermissionError):
        return None


def _rutas_laminadores_actuales() -> tuple[Path, ...]:
    candidatas: list[Path] = []
    try:
        # Cuando corre dentro de OrcaSlicer embebido, `sys.executable` vive junto a `resources/profiles`
        exe = Path(sys.executable).resolve()
        for base in (exe.parent, exe.parent.parent, exe.parent.parent.parent):
            cand = base / "resources" / "profiles"
            if cand not in candidatas:
                candidatas.append(cand)
    except Exception:
        pass
    # Dentro del anfitrión OrcaSlicer embebido no escanear instalaciones de otros laminadores
    if "orca" in sys.modules:
        return tuple(candidatas)
    for r in _RUTAS_LAMINADORES_DEFECTO:
        if r not in candidatas:
            candidatas.append(r)
    return tuple(candidatas)


def buscar_imagen_impresora(
    modelo: str | None,
    ruta_manual: str | Path | None = None,
    rutas_busqueda: tuple[Path, ...] | None = None,
) -> dict[str, Any]:
    """Devuelve `{disponible, data_uri, origen, archivo}` sin depender de internet."""
    if ruta_manual:
        p = Path(ruta_manual)
        uri = _codificar_data_uri(p)
        if uri:
            return {
                "disponible": True,
                "data_uri": uri,
                "origen": "DECLARADO",
                "archivo": p.name,
            }

    objetivo = _expandir_modelo(modelo)
    if not objetivo:
        return {"disponible": False, "data_uri": None, "origen": "SVG_RESPALDO", "archivo": None}

    raices = rutas_busqueda if rutas_busqueda is not None else _rutas_laminadores_actuales()
    tokens_obj = set(objetivo.split())
    mejor_ruta: Path | None = None
    mejor_puntaje = 0

    for raiz in raices:
        try:
            if not raiz.exists():
                continue
            archivos = list(raiz.rglob("*_cover.png"))
        except (OSError, PermissionError):
            continue
        for png in archivos:
            stem = png.stem
            if stem.lower().endswith("_cover"):
                stem = stem[:-6]
            norm_stem = _norm_img(stem)
            if norm_stem == objetivo:
                mejor_ruta = png
                mejor_puntaje = 1000
                break
            tokens_cand = set(norm_stem.split())
            if not tokens_cand:
                continue
            comunes = len(tokens_obj & tokens_cand)
            if comunes == 0:
                continue
            # Premiar coincidencia exacta de tokens y penalizar tokens sobrantes
            extra = abs(len(tokens_cand) - len(tokens_obj))
            puntaje = comunes * 20 - extra * 5
            if objetivo in norm_stem or norm_stem in objetivo:
                puntaje += 15
            if puntaje > mejor_puntaje and comunes >= min(2, len(tokens_obj)):
                mejor_puntaje = puntaje
                mejor_ruta = png
        if mejor_puntaje >= 1000:
            break

    if mejor_ruta is not None:
        uri = _codificar_data_uri(mejor_ruta)
        if uri:
            return {
                "disponible": True,
                "data_uri": uri,
                "origen": "ORCASLICER_LOCAL",
                "archivo": mejor_ruta.name,
            }

    return {"disponible": False, "data_uri": None, "origen": "SVG_RESPALDO", "archivo": None}
