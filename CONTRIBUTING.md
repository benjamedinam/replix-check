# Contributing to Replix Check

Thanks for helping make deterministic, honest 3D print diagnostics available to everyone!

## Three Rules That Never Change

1. **Strictly read-only:** Replix Check never modifies G-code, never sends commands to a printer, and never makes outbound network calls (`Low risk` in OrcaSlicer).
2. **Zero fabricated data:** Every metric must declare its origin (`G-CODE`, `MEDIDO`, `DECLARADO`, `DERIVADO`, or `NO_EVALUABLE`). Never invent default optimistic values or claim mechanical certification.
3. **Pure Python standard library (`dependencies = []`):** Keeps the single-file OrcaSlicer plugin lightweight, auditable, and instant to install across Windows, macOS, and Linux (Python 3.10+ CLI, Python 3.12+ inside OrcaSlicer).

## High-Impact Areas for PRs

- **New slicer header adapters** (`replix_check/laminadores/`): PrusaSlicer, Bambu Studio, JusPrin, Cura.
- **New deterministic physical pre-flight rules** in `replix_check/diagnostico_cuello.py` backed by clear physics and unit tests.
- **CSV telemetry parsers** for additional Klipper / Moonraker / OctoPrint log formats.
- **Translations & UI accessibility** in `replix_check/reporte_html.py` (keeping strict `escHtml()` escaping and zero `http://`/`https://` external URLs).

## Running Tests & Rebuilding the Single-File Plugin

```bash
python -m unittest discover -s tests -v
python scripts/empaquetar_plugin_orca.py
```

Every bug fix or new rule must include a unit test that fails if the fix/rule is removed.

## Direct Feedback

- Instagram: `@3dreplix`
- Email: `benjamin@3dreplix.com`
- Web: `3dreplix.com`
