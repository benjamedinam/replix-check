"""Empaquetador de Replix Check en un solo archivo `.py` limpio para OrcaSlicer 2.5+.

Características clave para el Plugin Hub de OrcaCloud:
- Un solo `.py` 100 % legible (sin exec/eval/base64 de código ni ofuscación).
- Cero dependencias externas, cero llamadas de red, cero subprocesos (pensado para `Low risk`).
- Encabezado PEP 723 (`[tool.orcaslicer.plugin]`) compatible con Windows, macOS y Linux.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PKG = RAIZ / "replix_check"
SALIDA_DEFECTO = RAIZ / "dist" / "replix_check_orca.py"

MODULOS_EN_ORDEN = (
    "laminadores/base.py",
    "laminadores/orca_pruebas.py",
    "laminadores/traslados.py",
    "laminadores/orca.py",
    "telemetria_csv.py",
    "imagenes_impresora.py",
    "inspeccion_altura.py",
    "diagnostico_cuello.py",
    "casos_taller.py",
    "reporte_html.py",
    "panel_dock.py",
    "plugin_orca.py",
)

_RE_IMPORT_INTERNO = re.compile(r"^\s*from\s+replix_check\b")
_RE_FUTURE = re.compile(r"^\s*from\s+__future__\s+import\b")

IMPORTS_PERMITIDOS = frozenset({
    "__future__",
    "base64",
    "bisect",
    "collections",
    "csv",
    "datetime",
    "gzip",
    "hashlib",
    "io",
    "json",
    "math",
    "orca",
    "os",
    "pathlib",
    "queue",
    "re",
    "statistics",
    "sys",
    "threading",
    "typing",
    "unicodedata",
})


def _validar_ast_seguro(src: str) -> None:
    """Valida por AST imports permitidos, cero llamadas peligrosas, cero escritura y cero URLs externas."""
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                raiz = alias.name.split(".", 1)[0]
                if raiz not in IMPORTS_PERMITIDOS:
                    raise RuntimeError(f"Import no permitido en bundle: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".", 1)[0]
            if mod not in IMPORTS_PERMITIDOS:
                raise RuntimeError(f"ImportFrom no permitido en bundle: {node.module}")
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name) and fn.id in ("exec", "eval", "compile", "__import__"):
                raise RuntimeError(f"Llamada no permitida en bundle: {fn.id}()")
            if isinstance(fn, ast.Attribute) and fn.attr in ("write_text", "write_bytes", "unlink", "rmdir", "mkdir", "makedirs"):
                raise RuntimeError(f"Operación de escritura no permitida en bundle: .{fn.attr}()")
            if isinstance(fn, ast.Name) and fn.id == "open":
                # Permitir sólo lectura (`rb`, `rt`, `r` o por defecto)
                if len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                    mode = str(node.args[1].value)
                    if any(ch in mode for ch in ("w", "a", "x", "+")):
                        raise RuntimeError(f"Modo de escritura no permitido en open(): {mode}")
                for kw in node.keywords:
                    if kw.arg == "mode" and isinstance(kw.value, ast.Constant):
                        mode = str(kw.value.value)
                        if any(ch in mode for ch in ("w", "a", "x", "+")):
                            raise RuntimeError(f"Modo de escritura no permitido en open(): {mode}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            val_low = node.value.lower()
            if "http://" in val_low or "https://" in val_low:
                raise RuntimeError("URL externa http:// o https:// detectada en literal del bundle.")


def _verificar_sin_colisiones_globales(modulos_limpios: list[tuple[str, str]]) -> None:
    """Detecta colisiones accidentales de nombres de nivel superior entre módulos concatenados."""
    vistos: dict[str, str] = {}
    for rel, code in modulos_limpios:
        tree = ast.parse(code)
        for stmt in tree.body:
            nombres: list[str] = []
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nombres.append(stmt.name)
            elif isinstance(stmt, ast.Assign):
                for t in stmt.targets:
                    if isinstance(t, ast.Name):
                        nombres.append(t.id)
            elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                nombres.append(stmt.target.id)
            for nm in nombres:
                if nm in vistos:
                    raise RuntimeError(
                        f"Colisión de símbolo global '{nm}' entre {vistos[nm]} y {rel}"
                    )
                vistos[nm] = rel


def _limpiar_modulo(texto: str) -> str:
    """Quita docstrings repetidos de módulo, imports internos de `replix_check` y `from __future__`."""
    lineas = texto.splitlines()
    salida: list[str] = []
    saltando_multiline = False
    for linea in lineas:
        if saltando_multiline:
            if ")" in linea:
                saltando_multiline = False
            continue
        if _RE_FUTURE.match(linea):
            continue
        if _RE_IMPORT_INTERNO.match(linea):
            if "(" in linea and ")" not in linea:
                saltando_multiline = True
            continue
        salida.append(linea)
    return "\n".join(salida).strip()


def _leer_version() -> str:
    init_txt = (PKG / "__init__.py").read_text(encoding="utf-8")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', init_txt)
    return m.group(1) if m else "0.1.0"


def construir_plugin_unico(ruta_salida: Path = SALIDA_DEFECTO) -> Path:
    version = _leer_version()
    encabezado = f'''# /// script
# requires-python = ">=3.12"
# dependencies = []
#
# [tool.orcaslicer.plugin]
# id = "replix-check"
# name = "Replix Check"
# description = "Read-only G-code pre-flight (by-object low-clearance travel check, multi-material bed/fan/PA checks), Max Flowrate caliper, and optional printer CSV telemetry comparison inside OrcaSlicer."
# author = "3DREPLIX"
# version = "{version}"
# ///
# SPDX-License-Identifier: Apache-2.0
"""Replix Check v{version} — Plugin nativo todo-en-uno para OrcaSlicer 2.5+.

Generado automáticamente por `scripts/empaquetar_plugin_orca.py` desde los módulos puros
de `replix_check/`. 100 % biblioteca estándar, sólo lectura, sin red, sin exec/eval.
"""

from __future__ import annotations

__version__ = "{version}"
'''

    partes: list[str] = [encabezado]
    modulos_limpios: list[tuple[str, str]] = []
    for rel in MODULOS_EN_ORDEN:
        codigo = (PKG / rel).read_text(encoding="utf-8")
        limpio = _limpiar_modulo(codigo)
        # Quitar el docstring inicial del módulo si lo trae, para mantener limpio el bundle
        tree = ast.parse(limpio)
        if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(tree.body[0].value, ast.Constant) and isinstance(tree.body[0].value.value, str):
            end_ln = tree.body[0].end_lineno or 0
            limpio = "\n".join(limpio.splitlines()[end_ln:]).lstrip()

        modulos_limpios.append((rel, limpio))
        partes.append(f"\n# {'=' * 74}\n# MÓDULO: replix_check/{rel}\n# {'=' * 74}\n")
        partes.append(limpio)

        # Puentes explícitos para que `orca.py` siga llamando `orca_pruebas.reconocer(...)`
        if rel == "laminadores/orca_pruebas.py":
            partes.append(
                "\nclass orca_pruebas:\n"
                "    reconocer = staticmethod(reconocer)\n"
                "    reconocer_archivo = staticmethod(reconocer_archivo)\n"
            )

    _verificar_sin_colisiones_globales(modulos_limpios)
    final_src = "\n".join(partes) + "\n"

    # Validación estática estricta antes de escribir (también prohíbe tempfile.gettempdir que dispara is_write=true en Orca)
    _validar_ast_seguro(final_src)
    for prohibido in ("exec(", "eval(", "subprocess", "urllib", "socket.socket", "tempfile.gettempdir", "orcaslicer_model", "http://", "https://"):
        if prohibido in final_src:
            raise RuntimeError(f"Patrón no permitido en el plugin empaquetado: {prohibido}")

    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    ruta_salida.write_text(final_src, encoding="utf-8")
    return ruta_salida


if __name__ == "__main__":
    destino = construir_plugin_unico()
    print(f"Plugin OrcaSlicer generado: {destino} ({destino.stat().st_size:,} bytes)")
