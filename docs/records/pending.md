# Pendiente

Lo que queda abierto; la bitácora solo apunta aquí. Se añade y se quita en este archivo.

## Pendiente
- H5, prueba real (la persona): `python3 -c "import gmod, json; print(json.dumps(gmod.detect_hardware().to_dict()))"` en un Windows con GPU NVIDIA o AMD (la Steam Deck LCD ya pasó el 2026-11-28)
- H5: las APU de AMD se reconocen por id (Deck LCD 163f, OLED 1435) o por VRAM de 2 GiB o menos; una APU con más reserva en la BIOS saldría como discreta (leve, revisar con la prueba real)
- Q-42: a: pedido a galivelop-artifacts (Zeldris/galivelop-artifacts#10) que el `__init__.py` de `gart` use imports relativos; cuando llegue, la siguiente copia va a `gmod/_vendor/gart` sin editarla
- H7: pedir `registry.ollama.ai` en los hosts del entorno (el proxy lo rechazó en H2; retro 0.1, P5, aplazada)
- La persona: desactivar el conector `Claude_Docs` en el entorno (retro 0.1, P2)
- H1, revisión (leve): `_read` de `gmod/catalog.py` devuelve None ante un error de esquema y da falsos `catalog.missing_machine`/`catalog.unknown_base`; registrar los ids aunque no validen
- H1, revisión (leve): `layers` y `name`/`tag`/`digest` se aceptan en orígenes hf/url; decidir si `layers` es obligatorio en ollama
- H1, revisión (leve): `catalog.variant_id` lleva params `{model,id}` o `{expected}` según la rama; una sola forma o dos códigos
- H1, revisión (leve): los esquemas se leen con `json.loads` (clave duplicada en silencio) y sin caché; usar `gart.canon.loads_strict`
- H1, revisión (leve): gart da por entero `1.0`, así que `"bytes": 4920752841.0` valida; rechazar float en bytes/MiB/layers o escribir en el DDD que se acepta (invariante 10)
- H1, revisión (leve): `AGENTS.md` e invariante 12 dicen «nada fuera de la stdlib»; nombrar ahí la copia vendorizada de `gart`
- H3, revisión (leve): `_pools` calla si la máquina tiene API de GPU en común con la regla pero `gpus` vacío; sin `cpu` sale `fit.no_compute_api` en vez de `fit.missing` (`field: gpus`)
- H3, revisión (leve): `validate_catalog` no comprueba que cada motor de un modelo tenga regla en `memory-rules.json` (el esquema dice que sí); añadir `catalog.no_rule` o corregir la descripción
- H3, revisión (leve): `tests/test_fit.py` (memoryHints) usa un margen fijo de 512 en vez de `params["marginMiB"]` y no comprueba antes que el veredicto no sea `unknown`
- H3, revisión (leve): `Fit` es `frozen` con `params: dict`, así que `hash(Fit)` lanza TypeError; `field(hash=False)` o params inmutables
- H4, revisión (leve): `recommend` con un `Hardware` llama a `to_dict()` una vez por variante dentro de `fit`; convertirlo una vez antes del bucle
- H4, revisión (leve): `load_catalog` valida y luego vuelve a leer los archivos; si uno cambia entre medias devuelve contenido sin validar (construir el `Catalog` con lo que leyó la validación)
- H7, revisión (leve): `catalog/published.json` no está protegido como «solo de altas»: cambiar o borrar una entrada no falla; test contra `git show origin/main:catalog/published.json` o escribir en el DDD que solo lo protege la revisión
- H7, revisión (leve): `gmod.export` puede dejar un destino a medias (OSError en la copia, `export.vendor_invalid`) y los reintentos salen con `export.dest_not_empty`; escribir en un hermano temporal y renombrar al final
- H7, revisión (leve): `gmod.export` acaba en traceback sin `pyproject.toml`, con `version = "…"  # comentario` o desde una copia `--with-code`/site-packages (`REPO` de `__file__`); capturar con códigos `export.no_version`/`export.no_repo`
- H7, revisión (leve): `source.commit` de `VENDOR.json` no dice si el árbol estaba sucio ni comprueba que el repo git sea `repo`; añadir `-dirty` y comparar `--show-toplevel`
- H7, revisión (leve): `check_published` vuelve enseguida si `files` no es un dict de cadenas y no informa de `manifest.version` ni `manifest.published_changed` en esa pasada
- H7, revisión (leve): `check_vendor.check` se cae con `AttributeError`/`TypeError` si `VENDOR.json` no es un objeto o `files` no es un dict
- H7, revisión (leve): `tests/test_manifest.py` lee la versión con su propia regex (la primera `version =` del archivo); usar `gmod.export.project_version`
- H7, revisión (leve): `Manifest` es `frozen` con `files: dict` (`hash` lanza TypeError, mutable por dentro), como `Fit`
- H7, revisión (leve): el manifiesto cubre `*.json` que `validate_catalog` no lee (`catalog/notes.json`, `models/sub/x.json`) y se exportan sin validar; el patrón `version` de `gmod.vendor/0` no acaba en `$`; un destino dentro de `catalog/` lo ensucia
- H8, revisión (leve): `export.dest_not_empty` y `export.vendor_invalid` sin texto en los locales (van en f-strings y el test de cobertura no los ve); `gmod --lang es export <lleno>` sale sin traducir: que `export.main` devuelva los problemas y la CLI los pase por `t()`
- H8, revisión (leve): un valor None sale como «— MiB» (`gmod detect` en la Deck: «VRAM — MiB, integrada»; RAM, CPU y `cli.fit.line` de un `unknown`); claves aparte para el caso sin dato o quitar la unidad
- H8, revisión (leve): `fit.no_rule` no usa `{value}` («No memory rule for ollama (format).» sin decir qué formato); un texto por cada `missing`
- H8, revisión (leve): `gmod/cli.py` desempaqueta `code, params = exc.args` de cualquier `ValueError` de `recommend`; tratar solo los `recommend.*` de dos argumentos y relanzar los demás
- H8, revisión (leve): `DEFAULT_CATALOG` y la raíz del repo salen de `gmod.__file__`: tras un `pip install .` no editable apuntan a `site-packages/catalog`; con `--json`, `cli.fit.none`/`cli.recommend.empty`/`recommend.unknown_*` siguen yendo a stderr traducidos; `page.write_page` escribe `atlas.json` antes de componer el HTML (destino a medias si falla)
- Revisión pre-0.3.0 (leve): `tests/test_hygiene.py` no marca aserciones de código en tupla (`assertEqual((code, out), (1, ""))`) ni sobre un índice (`assertEqual(run(...)[0], 2)`, el patrón que lo motivó); y su docstring cuenta `assertIs...` como aserción de texto, pero `_text_assertion` no lo hace
- Revisión pre-0.3.0 (leve): `tests/test_cli.py` comprueba `invalid choice: 'fr'`, texto de argparse que puede cambiar entre versiones de Python; mejor un código propio de la CLI para el idioma no admitido
