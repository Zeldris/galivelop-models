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
- H3, revisión (leve): `_pools` calla si la máquina tiene API de GPU en común con la regla pero `gpus` vacío; sin `cpu` sale `fit.no_compute_api` en vez de `fit.missing` (`field: gpus`)
- H3, revisión (leve): `tests/test_fit.py` (memoryHints) usa un margen fijo de 512 en vez de `params["marginMiB"]` y no comprueba antes que el veredicto no sea `unknown`
- H3, revisión (leve): `Fit` es `frozen` con `params: dict`, así que `hash(Fit)` lanza TypeError; `field(hash=False)` o params inmutables
- H4, revisión (leve): `recommend` con un `Hardware` llama a `to_dict()` una vez por variante dentro de `fit`; convertirlo una vez antes del bucle
- H7, revisión (leve): `catalog/published.json` no está protegido como «solo de altas»: cambiar o borrar una entrada no falla; test contra `git show origin/main:catalog/published.json` o escribir en el DDD que solo lo protege la revisión
- H7, revisión (leve): `check_published` vuelve enseguida si `files` no es un dict de cadenas y no informa de `manifest.version` ni `manifest.published_changed` en esa pasada
- H7, revisión (leve): `check_vendor.check` se cae con `AttributeError`/`TypeError` si `VENDOR.json` no es un objeto o `files` no es un dict
- H7, revisión (leve): `tests/test_manifest.py` lee la versión con su propia regex (la primera `version =` del archivo); usar `gmod.export.project_version`
- H7, revisión (leve): `Manifest` es `frozen` con `files: dict` (`hash` lanza TypeError, mutable por dentro), como `Fit`
- H7, revisión (leve): el manifiesto cubre `*.json` que `validate_catalog` no lee (`catalog/notes.json`, `models/sub/x.json`) y se exportan sin validar; el patrón `version` de `gmod.vendor/0` no acaba en `$`; un destino dentro de `catalog/` lo ensucia
- Revisión pre-0.3.0 (leve): `tests/test_hygiene.py` no marca aserciones de código en tupla (`assertEqual((code, out), (1, ""))`) ni sobre un índice (`assertEqual(run(...)[0], 2)`, el patrón que lo motivó); y su docstring cuenta `assertIs...` como aserción de texto, pero `_text_assertion` no lo hace
- H9 (leve): un SIGTERM o SIGKILL a media exportación deja el temporal `.gmod-export-*` (dentro de un destino vacío, el reintento sale con `export.dest_not_empty`)
- H9, revisión (leve): en el `finally` de `_publish` (`gmod/export.py`), un `unlink` que falle al deshacer corta la limpieza y tapa la excepción original; `rmtree(ignore_errors=True)` calla lo que no borra y el reintento sale con `export.dest_not_empty`: proteger cada paso y no ocultar lo que quede
- H9, revisión (leve): el `except OSError` de `export_catalog` envuelve también `validate_catalog`, `check_published`, `iterdir` y `_sources`: un catálogo ilegible sale como `export.copy_failed`; estrechar el `try` o dar códigos propios
- H10 (leve, anterior): `validate_file` se cae con `TypeError` si `kind` es una lista o un objeto (`kind in SCHEMA_FILES`); comprobar que es cadena
- H11, revisión (leve): los errores de uso de argparse salen como texto a stderr también con `--json`
- H11, revisión (leve): `gmod/fit.py:144` crea un `fit.no_rule` sin `runtime` (`Fit.runtime=None`); con `fit.no_rule.runtime` saldría «… el motor —.»
- H11, revisión (leve): `cli.unknown_lang` sale en el idioma de reserva de `_pre_lang` y no en el de `default_lang()`: con `LANG=es_ES` y `--lang fr` contesta en inglés
- H11, revisión (leve): `publish_version` acepta y reescribe un `published.json` con un `kind` ajeno o sin `kind`, y si `versions` no es un objeto da `catalog.read` con el motivo `"versions"`, que no dice nada
