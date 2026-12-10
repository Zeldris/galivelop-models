# Changelog

Formato de [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y versiones [semver](https://semver.org/lang/es/);
la regla y las tareas de cada versión, en el [roadmap](docs/roadmap.md).

## [Unreleased]

## [0.3.2] - 2026-12-03

### Added

- `gmod manifest --publish` (H11): escribe el manifiesto y apunta la versión con su huella en `catalog/published.json`; no escribe nada si el catálogo no valida, hay enlaces simbólicos o la versión ya está con otra huella.

### Changed

- Con `--json`, los errores de la CLI salen como lista de problemas en stdout, sin texto en stderr (H11).
- El catálogo por defecto es el del árbol de fuentes o, tras instalar el paquete, `./catalog`; `cli.no_catalog` pide `--catalog` (H11).
- `--lang` con un idioma no admitido sale con `cli.unknown_lang` (H11).
- `gmod page` escribe todo o nada y conserva la carpeta de destino (H11).

### Fixed

- Un dato que falta ya no sale como «— MiB»; `fit.no_rule` dice qué formato o cuantización falta (H11).
- Un `pyproject.toml` ilegible, un destino de `gmod page` que es `.` o un enlace simbólico y un error de esquema con `--json` ya no acaban en traza (H11).

## [0.3.1] - 2026-12-03

### Changed

- `validate_catalog` es más estricta (H10): `catalog.float` para un número no entero (también `1.0`) y `catalog.no_rule` para un motor sin regla en `memory-rules.json`; los esquemas se leen en modo estricto y quedan en caché.
- `catalog.variant_id` lleva siempre los params `expected` y `found` (H10).
- `load_catalog` lee cada archivo una sola vez (H10).
- La exportación (H9) copia todo o nada, sus errores `export.*` salen traducidos y `source.commit` de `VENDOR.json` lleva `-dirty` si hay cambios sin commit.

### Fixed

- Un documento que no valida ya no da además `catalog.missing_machine`, `catalog.unknown_base` ni `catalog.base_chain` falsos (H10).

## [0.3.0] - 2026-12-03

### Added

- CLI `gmod` (H8): `python3 -m gmod` y el script `gmod` con `detect`, `fit`, `recommend`, `manifest`, `list`, `show`, `export` y `page`; textos en es y en (`--lang`), salida `--json` y códigos de salida 0, 1 y 2. `gmod page <destino>` genera la página estática del catálogo para el portal (`atlas.json` con `gmod.page/0` e `index.html` autocontenido).
- Manifiesto y exportación (H7): `catalog/manifest.json` (`gmod.manifest/0`, sha256 de cada archivo y huella global; `build_manifest`, `write_manifest`), `catalog/published.json` (`gmod.published/0`) con `check_published` para la invariante 4, y `python3 -m gmod.export <destino> [--with-code]` con `VENDOR.json` (`gmod.vendor/0`); consumidor de ejemplo en `tests/fixtures/consumer/check_vendor.py`.
- `gmod.recommend(task, machine, catalog, *, license_use=None)` (H4): las variantes de una tarea que dan `fits` o `tight`, ordenadas, con filtro de licencia (`unconfirmed` nunca pasa), y `gmod.load_catalog(root)` (`Catalog`, `CatalogError`).
- `gmod.fit.fit(variant, machine, rules)` (H3): veredicto `fits`, `tight`, `no` o `unknown` con memoria estimada, bolsa (`gpu`, `shared`, `ram`) y motivo; `catalog/memory-rules.json` con el esquema `gmod.memory_rules/0` (`validate_catalog` lo exige) y `sharedMemory` obligatorio en las GPU de `gmod.machine/0` (`Gpu.shared_memory` en `detect_hardware`).
- Esquemas `gmod.model/0`, `gmod.machine/0` y `gmod.licenses/0` en `gmod/schemas/` (datos del paquete), y `gmod.validate_catalog(root)` (valida `catalog/` con `gart`; devuelve `Problem(file, pointer, code, params)`).
- `stt` en el catálogo: `whisper-large-v3-turbo` (q5_0) y `whisper-small` (q8_0) con `whisper.cpp` v1.9.6, y la licencia `mit` en `catalog/licenses.json`.

## [0.1.0] - 2026-11-27

### Added

- Catálogo inicial en `catalog/`: 13 modelos (`models/<model-id>.json`, una variante cada uno, revisiones `hf` fijadas
  a commit y digests de Ollama), 2 máquinas (`steam-deck`, `gpu-12gb`) y `licenses.json`, migrados desde el
  instalador, gimg, gvoice y gvc según `docs/records/diferencias-catalogos-2026-11-27.md`; forma provisional hasta H1
  y `flux3-image-klein` con licencia `unconfirmed` (H2).
- `gmod.detect_hardware()` y `Hardware` (mismos campos que una `Machine`): Linux con `/proc`, `sysfs` y
  `nvidia-smi`; Windows con el registro, `GlobalMemoryStatusEx` y `System32`. Lo que no lee queda `None` (H5).
- Esqueleto: `pyproject.toml` sin dependencias (Python ≥ 3.10), paquete `gmod` vacío y `tests/test_skeleton.py`
  (solo stdlib y sin red, invariante 12); `python3 -m unittest discover` entra en el check y el CI (S1).
- Roadmap por versiones `0.0` a `0.4` en `docs/roadmap.md` y este CHANGELOG (D4, F0).
- DDD final en `docs/ddd.md`, decisiones D-1 a D-25 (D1, F-1).
- Inventario de los consumidores en `docs/records/inventario-consumidores-2026-11-26.md` (D2).
- Petición a GVE en `docs/records/peticion-gve-2026-11-27.md` (D3).
- Galivelop-workflow v0.9.1 instalado: scripts, skills, ganchos y CI.
