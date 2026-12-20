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
- H10 (leve, anterior): `validate_file` se cae con `TypeError` si `kind` es una lista o un objeto (`kind in SCHEMA_FILES`); comprobar que es cadena
- H11, revisión (leve): los errores de uso de argparse salen como texto a stderr también con `--json`
- H11, revisión (leve): `cli.unknown_lang` sale en el idioma de reserva de `_pre_lang` y no en el de `default_lang()`: con `LANG=es_ES` y `--lang fr` contesta en inglés
- H15 (leve, encontrado): `_cmd_page` en `gmod/cli.py` (líneas 405-411) llama a `validate_catalog` y `check_published` sin proteger `OSError` y hace `any(dest.iterdir())` sin protección: el mismo patrón que H15 arregló en `export_catalog`
- H15, revisión (leve): `KeyboardInterrupt` durante `_undo` pierde el aviso de lo que quedó sin borrar
- H15, revisión (leve): un enlace roto como destino sale con `export.dest_not_empty`; la tabla de `docs/tasks/H9.md` no lo dice
- H15, revisión (leve): `rmtree(onerror=)` está deprecado desde Python 3.12; comentarlo para migrar a `onexc` cuando suba el mínimo
- H12, revisión (leve): `fit.py` da `fit.no_compute_api` también cuando la máquina lista GPU pero ninguna sirve (`_usable`) y sí comparte API con la regla; el texto se contradice («Ninguna API … (cuda) sirve a la regla (cuda, vulkan, cpu)»). Dar un motivo propio (`fit.no_usable_gpu`, es y en) o acotar el criterio de `docs/tasks/H12.md`
- H13, revisión (leve): `gmod detect --json` se etiqueta `gmod.machine/0` pero no valida contra `gmod/schemas/gmod.machine.0.json` (faltan `kind`, `id`, `name`, `provenance`, `notes`; `additionalProperties: false` rechaza `schema`); el test reescribe el esquema en memoria. Dar un esquema propio al subconjunto detectado o acotar el criterio 2 de `docs/tasks/H13.md`
- H18, revisión (leve): `export.cleanup_failed` en `gmod/export.py:198` lleva `str(dest)` en el `ExportError` mientras que stderr usa `shown` (el destino como se escribió); usar `shown` y un test como `test_the_stderr_leftovers_name_the_destination_as_given` para `OSError`
- H18, revisión (leve): `gmod/manifest.py:85` dice «found kind 'list'» cuando published.json no es un objeto (es el tipo del documento, no su `kind`); `check_additions_only` (`:131`) nombra el archivo de trabajo cuando lo malformado es la base de `origin/main`, y no comprueba su `kind`
- H18, revisión (leve): `_write_copy` con `--with-code` da `export.catalog_unreadable` con `catalog=<catálogo>` aunque el ilegible sea un archivo de código; solo el `error` del SO nombra el real
- H18, revisión (leve): el barrido de frases fijas de `tests/test_i18n.py:133` solo mira `gmod/*.py` (ni subpaquetes ni `scripts/`) y su patrón de código deja pasar frases con puntos en minúsculas
