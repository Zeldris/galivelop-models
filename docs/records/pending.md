# Pendiente

Lo que queda abierto; la bitácora solo apunta aquí. Se añade y se quita en este archivo.

## Pendiente
- H5, prueba real (la persona): `python3 -c "import gmod, json; print(json.dumps(gmod.detect_hardware().to_dict()))"` en un Windows con GPU NVIDIA o AMD (la Steam Deck LCD ya pasó el 2026-11-28)
- H5: las APU de AMD se reconocen por id (Deck LCD 163f, OLED 1435) o por VRAM de 2 GiB o menos; una APU con más reserva en la BIOS saldría como discreta (leve, revisar con la prueba real)
- Q-42: a: pedido a galivelop-artifacts (Zeldris/galivelop-artifacts#10) que el `__init__.py` de `gart` use imports relativos; cuando llegue, la siguiente copia va a `gmod/_vendor/gart` sin editarla
- H7: pedir `registry.ollama.ai` en los hosts del entorno (el proxy lo rechazó en H2; retro 0.1, P5, aplazada)
- La persona: desactivar el conector `Claude_Docs` en el entorno (retro 0.1, P2)
- H1, revisión (leve): `layers` y `name`/`tag`/`digest` se aceptan en orígenes hf/url; decidir si `layers` es obligatorio en ollama
- H1, revisión (leve): `AGENTS.md` e invariante 12 dicen «nada fuera de la stdlib»; nombrar ahí la copia vendorizada de `gart`
- Revisión pre-0.3.0 (leve): `tests/test_hygiene.py` no marca aserciones de código en tupla (`assertEqual((code, out), (1, ""))`) ni sobre un índice (`assertEqual(run(...)[0], 2)`, el patrón que lo motivó); y su docstring cuenta `assertIs...` como aserción de texto, pero `_text_assertion` no lo hace
- H9 (leve): un SIGTERM o SIGKILL a media exportación deja el temporal `.gmod-export-*` (dentro de un destino vacío, el reintento sale con `export.dest_not_empty`)
- H9, revisión (leve): en el `finally` de `_publish` (`gmod/export.py`), un `unlink` que falle al deshacer corta la limpieza y tapa la excepción original; `rmtree(ignore_errors=True)` calla lo que no borra y el reintento sale con `export.dest_not_empty`: proteger cada paso y no ocultar lo que quede
- H9, revisión (leve): el `except OSError` de `export_catalog` envuelve también `validate_catalog`, `check_published`, `iterdir` y `_sources`: un catálogo ilegible sale como `export.copy_failed`; estrechar el `try` o dar códigos propios
- H10 (leve, anterior): `validate_file` se cae con `TypeError` si `kind` es una lista o un objeto (`kind in SCHEMA_FILES`); comprobar que es cadena
- H11, revisión (leve): los errores de uso de argparse salen como texto a stderr también con `--json`
- H11, revisión (leve): `cli.unknown_lang` sale en el idioma de reserva de `_pre_lang` y no en el de `default_lang()`: con `LANG=es_ES` y `--lang fr` contesta en inglés
- H11, revisión (leve): `publish_version` acepta y reescribe un `published.json` con un `kind` ajeno o sin `kind`, y si `versions` no es un objeto da `catalog.read` con el motivo `"versions"`, que no dice nada (→ H16)
- H12, revisión (leve): `fit.py` da `fit.no_compute_api` también cuando la máquina lista GPU pero ninguna sirve (`_usable`) y sí comparte API con la regla; el texto se contradice («Ninguna API … (cuda) sirve a la regla (cuda, vulkan, cpu)»). Dar un motivo propio (`fit.no_usable_gpu`, es y en) o acotar el criterio de `docs/tasks/H12.md`
- H13, revisión (leve): `gmod detect --json` se etiqueta `gmod.machine/0` pero no valida contra `gmod/schemas/gmod.machine.0.json` (faltan `kind`, `id`, `name`, `provenance`, `notes`; `additionalProperties: false` rechaza `schema`); el test reescribe el esquema en memoria. Dar un esquema propio al subconjunto detectado o acotar el criterio 2 de `docs/tasks/H13.md`
- H14, revisión (leve): el docstring de `gmod/manifest.py` aún dice que la huella cubre todos los `*.json` del catálogo (ahora solo `COVERED_TOP`/`COVERED_DIRS`), y el de `validate_catalog` no nombra `memory-rules.json` (→ H16)
- H14, revisión (leve): la decisión del manifiesto en `docs/questions.md` (≈ línea 543) dice «entran todos los *.json de catalog/»; H14 la acotó a lo que lee `validate_catalog`: añadir la nota allí o en `catalog/README.md` (→ H16)
- Fase 3 0.4.0, revisión de `scripts/bump_version.py` (leve): la negativa por un catálogo inválido (`manifest publish failed`) no tiene test
- Fase 3 0.4.0, revisión de `scripts/bump_version.py` (leve): `--date` no se valida (`--date notadate` escribe `## [X] - notadate`)
- Fase 3 0.4.0, revisión de `scripts/bump_version.py` (leve): un OSError en `publish_version`/`write_manifest` (catálogo de solo lectura) acaba en traceback en vez de `bump_version: …` y salida 1
- Fase 3 0.4.0, revisión de `scripts/bump_version.py` (leve): `read_text`/`write_text` convierten a LF un CHANGELOG o pyproject con CRLF
