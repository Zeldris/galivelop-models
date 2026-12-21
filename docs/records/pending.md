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
- H12, revisión (leve): `fit.py` da `fit.no_compute_api` también cuando la máquina lista GPU pero ninguna sirve (`_usable`) y sí comparte API con la regla; el texto se contradice («Ninguna API … (cuda) sirve a la regla (cuda, vulkan, cpu)»). Dar un motivo propio (`fit.no_usable_gpu`, es y en) o acotar el criterio de `docs/tasks/H12.md`
- H18, revisión (leve): `gmod/manifest.py:85` dice «found kind 'list'» cuando published.json no es un objeto (es el tipo del documento, no su `kind`); `check_additions_only` (`:131`) nombra el archivo de trabajo cuando lo malformado es la base de `origin/main`, y no comprueba su `kind`
- H18, revisión (leve): el barrido de frases fijas de `tests/test_i18n.py:133` solo mira `gmod/*.py` (ni subpaquetes ni `scripts/`) y su patrón de código deja pasar frases con puntos en minúsculas
- H20 (leve, encontrado): en `gmod/cli.py`, `_cmd_manifest` llama a `publish_version` y `write_manifest` sin proteger `OSError` (catálogo de solo lectura o ilegible: traza); pide un mensaje de escritura, no `cli.catalog_unreadable`. `root.is_dir()` y `pyproject.is_file()` tampoco van protegidos (lanzan `PermissionError` antes de Python 3.14)
- H20 (leve, encontrado): con un `--lang` no admitido, los errores de uso de argparse y la ayuda salen en el idioma de reserva (`_pre_lang`), no en el de `default_lang()`
- H20, revisión (leve): `gmod list models $'\xff' --json` da traza `UnicodeEncodeError` (salida de los errores de uso en `gmod/cli.py`); escapar con `backslashreplace`
- H20, revisión (leve): la entrada del `CHANGELOG` promete que un catálogo ilegible no da traza, pero `manifest` sin `--check` y `--publish` la siguen dando; acotar la frase antes de publicar
- H20, revisión (leve): el criterio 2 de `docs/tasks/H13.md` aún pide validar contra `gmod.machine.0.json`; debe remitir a `gmod.detect.0.json`
- H20, revisión (leve): la lista de esquemas de `docs/agent-map.md` no incluye `gmod.detect.0.json`
