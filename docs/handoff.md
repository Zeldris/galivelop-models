<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/h23-inventory` |
| **Fase / tarea** | H23 `gmod inventory` (roadmap `0.12`, spec `docs/tasks/H23.md`, Q-84 a Q-98, D-28): pasos 1 a 5 hechos y revisados (`catalog/stores.json`; `gmod.inventory(...)` para almacenes `files` y `ollama`, con repetidos, discos, encaje y `want`; orden `gmod inventory`, esquema `gmod.inventory/0`, invariante 13 y línea de `CHANGELOG`; decisiones en la spec). La 0.8.0 está en la rama, sin etiqueta ni subida a `main`; un cambio posterior de `catalog/` antes de `main` obliga a actualizar su huella en `catalog/published.json`. 0.7.2 publicada (PR #26, `v0.7.2`) |
| **Último punto estable** | `main` en `db6afc4` (PR #26) |
| **Siguiente paso** | H23 cerrado en código (pasos 1 a 6; pendiente de la persona: prueba real en la Deck y en Windows). Esperar en los hilos P-d4wrx4, P-x4ncn6 y P-ev859c la confirmación de sus entradas de `stores.json` (la de `tarkor-ollama` no entra hasta P-ev859c); luego, fase de cierre de la 0.8.0 y PR. Peticiones de adopción abiertas (P-d4wrx4, P-x4ncn6, P-m890s2, P-ev859c, P-xkyb5b; P-6vq9c6 cerrada el 2026-12-21 (grun lee `gmod detect`, commit 52e905f)); H6 bloqueado por Zeldris/galivelop-evaluator#17 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde (410 tests) |
| **Presupuesto de compactaciones** | 1 (diseño de H23); paso 2: 0; paso 3: 0; paso 4: 0; paso 5: 0; paso 6: 0 |

## Para la próxima publicación

Sin tareas cerradas desde la 0.7.2.

## Hecho (5 últimas)

1. 2026-12-21 — H21: barrido de `gmod/cli.py`: `cli.manifest.write_failed`, `is_dir`/`is_file` sin traza, `--lang` no admitido en el idioma del entorno también en ayuda y errores de uso, salida con argumentos no UTF-8 escapada; 344 tests en verde.
2. 2026-12-21 — H20: barrido de `gmod/cli.py`: errores de uso en JSON con `--json`, `cli.unknown_lang` en el idioma del entorno, esquema `gmod.detect.0.json` y `OSError` de lectura con mensaje; 337 tests en verde.
3. 2026-12-20 — H12: `fit.py` sin GPU no calla (`fit.missing` `gpus`), `fit.no_rule` con motor (`fit.no_rule.no_engine` sin él), `hash` de `Fit` y `Manifest`, `recommend` convierte una vez, tests de `memoryHints`; 274 tests en verde.
4. 2026-12-10 — 0.3.2 en `main` (PR #7, `eb18da0`), etiqueta `v0.3.2`; temas del repo en GitHub; entrada 0.3.2 del `CHANGELOG` en inglés.
5. 2026-12-09 — Lo público de GitHub, en inglés (persona): `README.md` en inglés con `README.es.md` enlazado, cabecera del `CHANGELOG` en inglés (entradas hasta la 0.3.1 se quedan en español; las nuevas, en inglés), `languages.public.primary: "en"`, regla de `AGENTS.md`: commits, PR y notas de release en inglés (el trailer sigue siendo `Siguiente:`); Lo interno (`docs/`, bitácora, `GLOSSARY.md`, `catalog/README.md`) sigue en español.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
