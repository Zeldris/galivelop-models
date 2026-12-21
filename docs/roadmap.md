# Roadmap

Todo el desarrollo de galivelop-models (`gmod`), separado por versiones, con la misma forma que el roadmap de los
demás repos Galivelop (D-1). El diseño está en el [DDD](ddd.md); aquí, el orden en que se entrega. Lo que salga al
trabajar entra aquí como tarea `pendiente` en la versión que le toca; la bitácora ([handoff.md](handoff.md)) solo
enlaza la tarea en curso.

## Identificadores

Cada tarea tiene un id con la **letra de su bloque** y un número. Los ids **nunca se reutilizan**: una tarea
descartada se queda con su id y estado `descartada`.

| Letra | Bloque |
|---|---|
| `D` | Diseño: el DDD y sus decisiones (fase F-1) |
| `S` | Esqueleto del repo: paquete, check, CI |
| `H` | Los hitos del DDD ([§7](ddd.md#7-escalera-de-hitos)), con el mismo número |

**Estados**, en texto: `pendiente`, `en curso`, `esperando <qué>`, `hecho`, `descartada`. Al cerrar:
`hecho (\`0.1.0\`, \`<sha>\`)`; antes de la primera versión publicada, `hecho (<fecha>)`.

## Regla de versiones

- **Semver** (`MAYOR.MENOR.PARCHE`): mayor, lo que obliga a cambiar cómo se usa (esquemas `gmod.*`, órdenes de la
  CLI, formato de la exportación); menor, una capacidad compatible; parche, un arreglo. Mientras la versión sea `0.x`,
  lo que rompe sube la **menor**.
- Cada versión tiene su sección aquí, con el nombre de lo que entrega, y su entrada en [CHANGELOG.md](../CHANGELOG.md)
  (Keep a Changelog): cada viñeta con la ruta, los ids y qué cambia.
- La versión vive en **un único sitio** cuando haya código (`pyproject.toml`); hasta entonces, aquí y en el CHANGELOG.
- Se publica con un tag `vX.Y.Z` sobre `main`.
- El número de sección de este archivo ordena el trabajo y **no es la versión**: la publicada es la siguiente semver al
  publicar, y la rama de versión se nombra con ella.
- Una versión se cierra cuando todas sus tareas están `hecho` o `descartada`, o se mueven a otra versión diciéndolo.
- **Orden por dependencias:** lo que espera a otro repo (el validador de `gart`, D-9; los informes de GVE, D-19) no
  bloquea una versión entera; lo que no depende de nadie va antes.

## `0.0` «Diseño»

Fase F-1. No lleva código ni se publica.

| Id | Tarea | Estado |
|---|---|---|
| D1 | DDD final, D-1 a D-25 ([DDD](ddd.md), [preguntas](questions.md)) | hecho (2026-11-27) |
| D2 | Inventario de los consumidores, en solo lectura ([inventario](records/inventario-consumidores-2026-11-26.md)) | hecho (2026-11-26) |
| D3 | Petición a GVE: variante, máquina y motor en sus informes ([petición](records/peticion-gve-2026-11-27.md)) | hecho (2026-11-27) |
| D4 | Roadmap por versiones y CHANGELOG (F0, este archivo); reparto aprobado (Q-26) | hecho (2026-11-27) |

## `0.1` «Esqueleto, catálogo y detección»

Lo que no depende del validador de `gart`: el esqueleto, los datos del catálogo y la detección de hardware.

| Id | Tarea | Estado |
|---|---|---|
| S1 | Esqueleto: `pyproject.toml` sin dependencias, paquete `gmod` vacío, `python3 -m unittest discover` en el check y en el CI; en `AGENTS.md`, las reglas del proyecto y el texto de `branchCheck` como lo fija `.claude/gw.json` (leve de la fase 1, retro P4) | hecho (`0.1.0`, `f53a9b2`) |
| H2 | Catálogo inicial: tabla de diferencias entre los catálogos del instalador, gimg, gvoice y gvc, con revisiones `hf` fijadas a un commit (D-24); revisión de la persona; migración a `catalog/` (valida al llegar H1) | hecho (`0.1.0`, `f53a9b2`); valida al llegar H1 |
| H5 | `detect_hardware` en Linux y Windows, con `/proc` y `sysfs` simulados en los tests; prueba real en la Deck, pendiente de la persona | hecho (`0.1.0`, `f53a9b2`); prueba real en la Deck y en Windows, pendiente de la persona |

## `0.2` «Esquemas y encaje»

| Id | Tarea | Estado |
|---|---|---|
| H1 | Esquemas `gmod.model/0` y `gmod.machine/0`, con ejemplos válidos e inválidos; valida el catálogo de H2 | hecho (`0.3.0`, `3d2d130`; Q-40: a, `gart` vendorizado a mano en `7d26869`; esquemas en `gmod/schemas/`, `gmod.validate_catalog`) |
| H3 | `fit` con la tabla de reglas de memoria a mano (D-5, D-21, D-22) | hecho (`0.3.0`, `3d2d130`) |
| H4 | `recommend` con filtro por tarea y por licencia (D-13) | hecho (`0.3.0`, `3d2d130`; `gmod.recommend`, `gmod.load_catalog`) |

## `0.3` «Exportación, CLI y portal»

La primera versión que puede vendorizar un consumidor.

| Id | Tarea | Estado |
|---|---|---|
| H7 | Manifiesto sha256 y exportación vendorizada (D-2, D-26) | hecho (`0.3.0`, `3d2d130`; `gmod.manifest`, `python3 -m gmod.export`) |
| H8 | Textos es/en, CLI `gmod` y página para el portal (D-15) | hecho (`0.3.0`, `3d2d130`; [spec](tasks/H8.md), `gmod` y `gmod page`) |

## `0.4` «Medidas de GVE»

Rompe los esquemas (paso a `/1`), así que sube la menor.

| Id | Tarea | Estado |
|---|---|---|
| H6 | Ingesta de `gmod.measurement`, informe de desviación con umbral (D-5) y paso de todos los tipos a `/1` | esperando la versión de GVE con variante, máquina y motor (D-19) |
| H9 | Barrido de `gmod/export.py`: problemas por `t()` (`export.dest_not_empty`, `export.vendor_invalid`), copia en un hermano temporal y renombrado, códigos `export.no_*` en vez de traceback, `-dirty` y `--show-toplevel` en `VENDOR.json` (retro H8, P3) | hecho (`0.3.1`) |
| H10 | Barrido de `gmod/catalog.py`: `_read` sin falsos `catalog.missing_machine`/`catalog.unknown_base`, una sola forma de params en `catalog.variant_id`, esquemas con `gart.canon.loads_strict` y caché, float en bytes/MiB/layers, `catalog.no_rule` por motor sin regla, `load_catalog` sin segunda lectura (retro 0.3.0, P1) | hecho (`0.3.1`) |
| H11 | Barrido de `gmod/cli.py`: «— MiB» sin dato, `fit.no_rule` con `{value}`, solo los `ValueError` `recommend.*`, `DEFAULT_CATALOG` y raíz del repo, `--json` sin textos en stderr, `page.write_page` sin destino a medias, idioma no admitido con código propio, `_version` ante un `pyproject.toml` ilegible, `errors` de `export.vendor_invalid` traducidos y `gmod manifest --publish` (retro 0.3.1, P1 y P2) | hecho |
| H12 | Barrido de `gmod/fit.py`: `_pools` sin GPU no calla, `fit.no_rule` siempre con motor, `Fit`/`Manifest` con `hash`, `recommend` convierte una vez, `memoryHints` con `marginMiB` (retro de H11, P4; [spec](tasks/H12.md)) | hecho (PR #11) |

## `0.5`

| Id | Tarea | Estado |
|---|---|---|
| H13 | `gmod.machine/0` y `gmod detect --json` como contrato para grun, con `schema` en la salida (P-gx3rbe; [spec](tasks/H13.md)) | hecho |
| H14 | Barrido de `gmod/manifest.py`: `published.json` solo de altas, `check_published` sin salida temprana, `check_vendor` sin caídas, versión con `project_version`, manifiesto solo de lo validado (retro de la subida de 0.4.0, P3; [spec](tasks/H14.md)) | hecho |

## `0.6`

| Id | Tarea | Estado |
|---|---|---|
| H15 | Barrido de `gmod/export.py`: temporal tras un SIGTERM, limpieza de `_publish` que no se corta ni calla, `except OSError` de `export_catalog` solo sobre la copia (retro del bloque H13+H14, P2; [spec](tasks/H15.md)) | hecho (2026-12-20) |
| H16 | Barrido de `gmod/manifest.py`: `publish_version` ante un `published.json` ajeno, docstrings de `manifest.py` y `validate_catalog`, y la decisión del manifiesto en `docs/questions.md` (retro de la subida de 0.4.0, P3; [spec](tasks/H16.md)) | hecho (2026-12-20) |

## `0.7`

| Id | Tarea | Estado |
|---|---|---|
| H17 | Barrido de `scripts/bump_version.py`: test de la negativa por catálogo inválido, `--date` validado, `OSError` sin traceback, CRLF conservado (retro de 0.5.0, P1; [spec](tasks/H17.md)) | hecho (2026-12-20) |
| H18 | Barrido de `gmod/export.py` y `gmod/manifest.py`: motivos traducidos, test de textos sin traducir, docstring y stderr de `export`, `kind` ajeno en los chequeos de `published.json` (retro de 0.5.0, P2 y P3; [spec](tasks/H18.md)) | hecho (2026-12-20) |

## `0.8`

| Id | Tarea | Estado |
|---|---|---|
| H19 | Barrido de `gmod/export.py`: aviso ante `KeyboardInterrupt` en `_undo`, enlace roto como destino, `rmtree` con `onexc`, `shown` en `export.cleanup_failed`, motivo de `_write_copy` con código (retro de 0.6.0, P1; [spec](tasks/H19.md)) | hecho |

## `0.9`

| Id | Tarea | Estado |
|---|---|---|
| H20 | Barrido de `gmod/cli.py`: errores de argparse con `--json`, idioma de `cli.unknown_lang`, `detect --json` contra su esquema, `OSError` en `_cmd_page` (retro de la publicación de 0.6.0, P2; [spec](tasks/H20.md)) | hecho (2026-12-21) |

## `0.10`

| Id | Tarea | Estado |
|---|---|---|
| H21 | Barrido de `gmod/cli.py`: `OSError` al escribir en `manifest`, idioma de los errores de argparse con `--lang` no admitido, `UnicodeEncodeError` en los errores de uso (retro de la publicación de 0.7.0, P2; [spec](tasks/H21.md)) | hecho (2026-12-21) |

## `0.11`

| Id | Tarea | Estado |
|---|---|---|
| H22 | Barrido de `gmod/manifest.py`: `publish` con `catalog/models` ilegible, mensajes de `published.json` malformado, humo de catálogo de solo lectura y `gmod list` con el catálogo raíz ilegible (retro 0.7.1, P2; [spec](tasks/H22.md)) | hecho (2026-12-21) |

## `0.12` «Inventario»

Capacidad nueva (contexto «Inventario», D-28): sube la menor.

| Id | Tarea | Estado |
|---|---|---|
| H23 | `gmod inventory`: inventario de solo lectura de los almacenes de la máquina (Ollama, instalador, gimg, gvoice), `catalog/stores.json` (`gmod.stores/0`), salida `gmod.inventory/0`, invariante 13; primer consumidor gimg ([spec](tasks/H23.md)) | pendiente |

## Después

`1.0` se decide al cerrar `0.4`, con al menos un consumidor usando la copia vendorizada. La migración de cada
consumidor es tarea de su repo, no de este (DDD, §7).
