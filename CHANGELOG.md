# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions: [semver](https://semver.org/). The rule
and the tasks of each version are in the [roadmap](docs/roadmap.md) (in Spanish). Entries up to 0.3.1 are in Spanish;
new entries are written in English.

## [Unreleased]

### Added

- `catalog/stores.json` (`gmod.stores/0`): the model stores of the machine, checked by `validate_catalog`, which reports a catalog without it, and part of the manifest and the export (H23).
- `gmod inventory` (command) and `gmod.inventory()` (Python): read-only inventory of the models in the stores, with their state, fit, duplicates, disks and wanted variants; `--json` follows the `gmod.inventory/0` schema (H23).

## [0.7.2] - 2026-12-21

### Fixed

- `gmod manifest` and `gmod page`: an unreadable `models`, `machines` or other part of the catalog is reported instead of being left out of the fingerprint; `--publish` writes nothing (H22).
- `published.json` that is not an object, or is `null`, is reported as such (`manifest.published_object`), not as a foreign `kind`; a malformed `origin/main` base is named as the base and its `kind` is checked (`manifest.base_object`, `manifest.base_kind`, `manifest.base_versions`) (H22).
- `gmod list` and the other commands: an unreadable catalog root is `cli.catalog_unreadable` on Python 3.14, not a missing `licenses.json` or catalog (H22).
- `gmod manifest`: a `models` or `machines` that is not a directory is reported (`catalog.read`) instead of publishing a fingerprint without its files (H22).

## [0.7.1] - 2026-12-21

### Fixed

- `gmod manifest`: a catalog that cannot be written is reported (`cli.manifest.write_failed`) instead of a traceback (H21).
- `gmod`: with an unsupported `--lang`, help and usage errors follow the language of the environment; non-UTF-8 arguments no longer cause a traceback (H21).

## [0.7.0] - 2026-12-21

### Added

- `gmod/schemas/gmod.detect.0.json`: the schema of the `gmod detect --json` output, which is unchanged and keeps `"schema": "gmod.machine/0"` (H20).

### Fixed

- `gmod --json`: usage errors are a problem list on stdout (`cli.usage_error`, `cli.missing_command`, `cli.manifest.publish_check`) with exit code 2, no longer text on stderr (H20).
- `gmod`: an unsupported `--lang` is reported in the language of the environment (H20).
- `gmod list`, `show`, `fit`, `recommend`, `page` and `manifest --check`: a catalog that cannot be read is reported (`cli.catalog_unreadable`) instead of a traceback; so is a `page` destination that cannot be read (`cli.dest_unreadable`) (H20).

## [0.6.0] - 2026-12-21

First release since 0.5.0; it sweeps `scripts/bump_version.py` (H17), `gmod export` and the manifest checks (H18, H19).

### Fixed

- `scripts/bump_version.py`: `--date` is validated, a write error is reported without a traceback and rolls the files back, and CRLF line endings are kept (H17).
- `gmod export`: the reasons for a rejected `published.json` are translated; a failure to read the catalog (`export.catalog_unreadable`) is told apart from a failure to write the copy (`export.copy_failed`) (H18).
- `gmod manifest`: the checks of `catalog/published.json` reject a foreign `kind`, as `--publish` does (H18).
- `gmod export`: an interruption while undoing a failed export still reports on stderr what could be left (`export.cleanup_failed`); the `ExportError` of `export.cleanup_failed` names the destination as written; with `--with-code`, an unreadable code file is `export.code_unreadable` and names the file (H19).

## [0.5.0] - 2026-12-20

First release since 0.4.0; it sweeps `gmod export` (H15) and the manifest publishing (H16).

### Fixed

- `gmod export`: a destination that holds only `.gmod-export-*` leftovers of an interrupted export fails with `export.stale_temp`, naming them without deleting them; whenever a destination has such leftovers it reports that code, and `export.dest_not_empty` only applies without them (H15).
- `gmod export`: undoing a failed publication guards each step; what cannot be removed comes out in `export.cleanup_failed` without hiding the original failure, and an `ExportError` keeps its own code. An unreadable catalog gives `export.catalog_unreadable` and an unreadable destination `export.dest_unreadable` (H15).
- `gmod manifest --publish` no longer rewrites a `catalog/published.json` with a foreign or missing `kind` (`catalog.read` at `/kind`), and a non-object `versions` says so; docstrings of the manifest module corrected (H16).

## [0.4.0] - 2026-12-20

First release since 0.3.2; it ships H12 (already in `main`) and the 0.5 line of the roadmap (H13, H14). H6 is still pending, so the catalog schemas have not moved to `/1` yet.

### Changed

- `gmod detect --json` now starts with `"schema": "gmod.machine/0"`; the other keys and units are unchanged (H13, P-gx3rbe). It carries only the hardware fields (`cpu`, `ramMiB`, `gpus`, `computeApis`, `os`): a detected machine has no `id`, `name` or `provenance`, so it validates against the catalog schema with those fields not required. `gmod.machine/0` and this output stay provisional until H6 closes and may become `/1` then.
- The manifest now covers only what `validate_catalog` reads (`licenses.json`, `memory-rules.json`, `models/*.json`, `machines/*.json`); other `*.json` files and nested ones no longer enter its digest (H14). The repo's own manifest is unchanged. `check_published` keeps reporting `manifest.version` and `manifest.published_changed` on a malformed manifest, and the `gmod.vendor/0` `version` pattern now ends in `$`.

### Fixed

- `fit` on a machine with no GPU reports `fit.missing` for `gpus` instead of staying silent; `fit.no_rule` always names the engine, and `fit.no_rule.no_engine` covers a variant without one; `Fit` and `Manifest` are hashable (H12).

## [0.3.2] - 2026-12-03

### Added

- `gmod manifest --publish` (H11): writes the manifest and records the version with its digest in `catalog/published.json`; writes nothing if the catalog does not validate, there are symbolic links or the version already has another digest.

### Changed

- With `--json`, CLI errors come out as a list of problems on stdout, with no text on stderr (H11).
- The default catalog is the one in the source tree or, once the package is installed, `./catalog`; `cli.no_catalog` asks for `--catalog` (H11).
- `--lang` with an unsupported language fails with `cli.unknown_lang` (H11).
- `gmod page` writes everything or nothing and keeps the destination folder (H11).

### Fixed

- Missing data no longer shows as "— MiB"; `fit.no_rule` says which format or quantization is missing (H11).
- An unreadable `pyproject.toml`, a `gmod page` destination that is `.` or a symbolic link, and a schema error with `--json` no longer end in a traceback (H11).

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
