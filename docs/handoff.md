<!-- galivelop-workflow v0.10.2 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/h12-fit` (sesión local, desde `main` en `eb18da0`) |
| **Fase / tarea** | H12 (barrido de `gmod/fit.py`, `docs/tasks/H12.md`), sin empezar |
| **Último punto estable** | 0.3.2 fusionada en `main` (PR #7, `eb18da0`) y etiqueta `v0.3.2` subida; check en verde (267 tests) |
| **Siguiente paso** | Hacer H12 (`docs/tasks/H12.md`). La persona: `private-check.py --init-local`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10. Presupuesto de compactaciones: 1 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Nada desde la 0.3.2.

## Hecho (5 últimas)

1. 2026-12-10 — 0.3.2 en `main` (PR #7, `eb18da0`), etiqueta `v0.3.2`.
2. 2026-12-03 — H11: barrido de `gmod/cli.py` (sin «— MiB» sin dato, `fit.no_rule` por `missing`, solo `recommend.*`, `--json` sin textos en stderr, `default_catalog()`, `write_page` todo o nada, `cli.unknown_lang`, `cli.pyproject_unreadable`, `errors` traducidos, `manifest --publish`).
3. 2026-12-08 — Flujo 0.10.1 → 0.10.2 en `claude/gw-update-0.10.2`: 111 archivos del flujo, `changelog.py` y `gvsd.py` nuevos (`gvsd` apagado), matcher del gancho `review-before-main` a `^mcp__.*github.*__|^Bash$` sin el antiguo duplicado, `AGENTS.md`/`CLAUDE.md` del proyecto conservados (la plantilla solo trae `branchCheck`, que ya estaba), marcas a v0.10.2.
4. 2026-12-03 — 0.3.1 en `main` (PR #6, `a741104`): H9 y H10; retro aprobada (H11 a la 0.4).
5. 2026-12-03 — H10: barrido de `gmod/catalog.py` (sin falsos problemas derivados, enteros sin `1.0`, `catalog.no_rule`, caché de esquemas, `load_catalog` sin segunda lectura).

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
