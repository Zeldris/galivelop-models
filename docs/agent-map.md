# Mapa del agente

Dónde está cada cosa, para no leer archivos enteros. Cada `ruta#nombre` existe y lo comprueba `python3 .claude/gw/scripts/agent-map.py`.

| Ruta | Contrato que implementa | Funciones públicas principales |
| --- | --- | --- |
| `gmod/catalog.py` | Validación y carga del catálogo contra los esquemas | `gmod/catalog.py#validate_catalog`, `gmod/catalog.py#validate_document`, `gmod/catalog.py#load_catalog` |
| `gmod/fit.py` | Si una variante cabe en una máquina, por motor (reglas de memoria) | `gmod/fit.py#fit`, `gmod/fit.py#fit_runtimes`, `gmod/fit.py#estimate_mib` |
| `gmod/recommend.py` | Qué variante recomendar para una tarea y una máquina | `gmod/recommend.py#recommend` |
| `gmod/hardware.py` | Lectura del hardware real (`/proc`, `sysfs`) | `gmod/hardware.py#detect_hardware` |
| `gmod/manifest.py` | Huella sha256 del catálogo y registro de versiones publicadas | `gmod/manifest.py#build_manifest`, `gmod/manifest.py#write_manifest`, `gmod/manifest.py#check_published`, `gmod/manifest.py#publish_version` |
| `gmod/page.py` | Página estática del atlas (`atlas.json` e `index.html`) | `gmod/page.py#build_page`, `gmod/page.py#render_html`, `gmod/page.py#write_page` |
| `gmod/export.py` | Copia exportable del catálogo con su manifiesto | `gmod/export.py#export_catalog`, `gmod/export.py#main`, `gmod/export.py#project_version` |
| `gmod/i18n.py` | Textos es/en y elección de idioma | `gmod/i18n.py#t`, `gmod/i18n.py#default_lang` |
| `gmod/cli.py` | La orden `gmod` (`python3 -m gmod`) | `gmod/cli.py#main` |
| `gmod/schemas/` | Esquemas JSON `gmod.*.0.json` (modelo, máquina, detección, licencias, reglas, manifiesto, publicados, página, vendor) | — |
| `gmod/locales/` | `es.json` y `en.json`; cada clave en los dos | — |
| `catalog/` | Datos del catálogo (D-3); forma en `catalog/README.md` | — |
| `tests/` | `python3 -m unittest discover -s tests -t .`; `tests/test_hygiene.py` vigila que los tests de fallo comprueben el motivo | — |

## Qué no leer

- Una copia vendorizada de gart, si llega a existir dentro de `gmod` (código copiado; ver `tests/test_vendor_gart.py`).
- `docs/metrics/ledger.jsonl` (lo escribe el `pre-commit`).
- `docs/records/`, salvo `docs/records/pending.md`.
