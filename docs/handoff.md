<!-- galivelop-workflow v0.10.1 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/h11-cli` (sesión local, desde `main` en `a741104`) |
| **Fase / tarea** | 0.4: H11 en curso (contrato en `docs/tasks/H11.md`, barrido con un `gw-worker`) |
| **Último punto estable** | 0.3.1 fusionada en `main` con la confirmación de la persona y el CI en verde; check en verde (241 tests) |
| **Siguiente paso** | H11: barrido de `gmod/cli.py` (contrato en `docs/tasks/H11.md` y un `gw-worker`). La persona: etiquetas `v0.3.0` sobre `3d2d130` y `v0.3.1` sobre `a741104`, y `private-check.py --init-local`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10. Presupuesto de compactaciones: 1 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Desde la 0.3.1: nada todavía.

## Hecho (5 últimas)

1. 2026-12-03 — 0.3.1 en `main` (PR #6, `a741104`): H9 y H10; retro aprobada (H11 a la 0.4).
2. 2026-12-03 — H10: barrido de `gmod/catalog.py` (sin falsos problemas derivados, enteros sin `1.0`, `catalog.no_rule`, caché de esquemas, `load_catalog` sin segunda lectura).
3. 2026-12-03 — H9: barrido de `gmod/export.py` (`export_catalog`/`ExportError`, copia todo o nada, `source.commit` con `-dirty`).
4. 2026-12-03 — 0.3.0 en `main` (PR #5, `3d2d130`): H1, H3, H4, H7, H8 y `stt`; `published.json` con la huella de la 0.3.0; retro aprobada (H10 a la 0.4).
5. 2026-12-03 — Flujo 0.10.0 → 0.10.1 sobre la misma rama del PR #4 (con permiso de la persona): 115 archivos del flujo, `settings.json` (el gancho vigila también `push_files`/`create_or_update_file`), `AGENTS.md` desde la propuesta conservando `branchCheck` `full` y las reglas del proyecto, marcas a v0.10.1. Revisión en sesión sin hallazgos; retro en `records/retro-2026-12-03-gw-update-0.10.1.md`, aprobada (P1 y P2 para el flujo, P3 aplicada: `AGENTS.md` a 150 líneas, sin aviso).

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
