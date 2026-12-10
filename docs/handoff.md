<!-- galivelop-workflow v0.10.2 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/h11-cli` (sesión local, desde `main` en `a741104`) |
| **Fase / tarea** | 0.3.2 (H11) en el PR #7, con main (flujo 0.10.2, #8) ya fusionado en la rama; la persona confirmó subirla como 0.3.2 |
| **Último punto estable** | 0.3.1 fusionada en `main` con la confirmación de la persona y el CI en verde; check en verde (260 tests) |
| **Siguiente paso** | Fusionar el PR #7 con squash (`gh pr merge 7 --squash`, título «Versión 0.3.2: barrido de la CLI y gmod manifest --publish (H11) (#7)»), etiqueta `v0.3.2` sobre el commit de la fusión y bitácora al día; después, H12 (`docs/tasks/H12.md`). El gancho de `main` no encontraba `gh` (está en `~/.local/bin`, fuera del PATH de Claude Code): la persona aprobó poner el PATH en `.claude/settings.local.json`, que se aplica al reabrir la sesión. La persona: `private-check.py --init-local`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10. Presupuesto de compactaciones: 1 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

0.3.2: H11 (CHANGELOG al día, `published.json` con la 0.3.2 vía `gmod manifest --publish`).

## Hecho (5 últimas)

1. 2026-12-03 — H11: barrido de `gmod/cli.py` (sin «— MiB» sin dato, `fit.no_rule` por `missing`, solo `recommend.*`, `--json` sin textos en stderr, `default_catalog()`, `write_page` todo o nada, `cli.unknown_lang`, `cli.pyproject_unreadable`, `errors` traducidos, `manifest --publish`).
2. 2026-12-08 — Flujo 0.10.1 → 0.10.2 en `claude/gw-update-0.10.2`: 111 archivos del flujo, `changelog.py` y `gvsd.py` nuevos (`gvsd` apagado), matcher del gancho `review-before-main` a `^mcp__.*github.*__|^Bash$` sin el antiguo duplicado, `AGENTS.md`/`CLAUDE.md` del proyecto conservados (la plantilla solo trae `branchCheck`, que ya estaba), marcas a v0.10.2.
3. 2026-12-03 — 0.3.1 en `main` (PR #6, `a741104`): H9 y H10; retro aprobada (H11 a la 0.4).
4. 2026-12-03 — H10: barrido de `gmod/catalog.py` (sin falsos problemas derivados, enteros sin `1.0`, `catalog.no_rule`, caché de esquemas, `load_catalog` sin segunda lectura).
5. 2026-12-03 — H9: barrido de `gmod/export.py` (`export_catalog`/`ExportError`, copia todo o nada, `source.commit` con `-dirty`).

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
