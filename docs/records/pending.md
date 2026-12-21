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
- H18, revisión (leve): el barrido de frases fijas de `tests/test_i18n.py:133` solo mira `gmod/*.py` (ni subpaquetes ni `scripts/`) y su patrón de código deja pasar frases con puntos en minúsculas
- H22, revisión (leve, anterior): `scripts/bump_version.py:136` acaba en traceback con `manifest.json` o `published.json` en `chmod 000` (y antes de 3.14 con `catalog/` en 000, `:120`); meterlo en un `try` que dé `cannot read …`, y con `catalog/models` ilegible (`:151`) no decir `cannot write`
- H22, revisión (leve, anterior): `export --with-code` con `gmod/schemas` en `chmod 111` sale 0 sin los esquemas (`gmod/export.py:87`, `glob` calla el error); dar `export.code_unreadable`
- H22 (leve, visto al leer, sin ejecutar): un `manifest.json` con `null` pasa `manifest --check` (`check_published`, `if doc is None`); y con `pyproject.toml` inaccesible en 3.14, `_version` (`gmod/cli.py`) daría `cli.no_pyproject`
- H23: esperar si galivelop-ade quiere ser la pantalla del inventario (aviso A-g7qp4r); lo que pida entra en `docs/tasks/H23.md` antes de implementar
- Peticiones de adopción de gmod abiertas (2026-12-21), a comprobar y cerrar con `gvsd close`: P-d4wrx4 gimg, P-x4ncn6 gvoice, P-m890s2 gvc, P-ev859c instalador, P-6vq9c6 grun, P-xkyb5b portal. Avisos: A-9knfb0 ADE, A-arjbae model-creator
- Revisión pre-0.7.2 (leve): `gmod/manifest.py:23` fija la base `origin/main:catalog/published.json` y los mensajes `manifest.base_*` (es y en) escriben «origin/main» a mano; pasar la etiqueta de la base como parámetro `{base}`
- Revisión pre-0.7.2 (observaciones): con `models` o `machines` como archivo, `page` y `export` salen con `*.catalog_unreadable` y no con `catalog.read`; y `validate_catalog` con una raíz que es un archivo no lanza `OSError`, pese a su docstring
- H23 revisión del paso 1 (leve): `catalog/README.md`, «De dónde sale cada dato», no dice de dónde salen ni de qué fecha son las rutas y variables de `catalog/stores.json` (Q-96, fuente de Ollama, peticiones de adopción); cerrarlo al confirmar las entradas (paso 6)
- H23 revisión del paso 2 (leve): `gmod/inventory.py:83`, un override vacío (`stores={"app": ""}`, o `--store app=`) recorre el directorio actual; rechazarlo como error de uso, con su test (paso 5)
- H23 revisión del paso 2 (observaciones, decidir en el paso 5): un `--store` a una carpeta que no existe se ignora en silencio; un archivo o subcarpeta ilegible deja la variante `partial` o ausente (solo `problems` lo dice); dos almacenes o candidatos anidados repiten el mismo desconocido; un archivo en `bad_*` sale también como desconocido; las variantes que comparten archivos salen `partial` cuando otra está completa
- H23, paso 5: un tag fuera del catálogo con el mismo manifiesto que una variante del catálogo (p. ej. `qwen2.5:1.5b-instruct-q4_K_M`) sale como desconocido con todo su tamaño; `duplicates` ya no lo cuenta, y las tablas del CLI no deben sumarlo como espacio de más
- H23 revisión del paso 4 (leve): `inventory.unknown_variant` repite en `gmod/locales/` el texto de `cli.fit.unknown_variant`; unificar en el paso 5
- H23, sin verificar: un manifiesto con `layers: null` o sin `config` (modelos remotos o en la nube) daría `inventory.unreadable` y ocultaría los huérfanos del almacén; comprobarlo con uno real
