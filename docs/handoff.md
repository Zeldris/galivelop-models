<!-- galivelop-workflow v0.10.1 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/h9-export` (sesión local, desde `main` en `3d2d130`) |
| **Fase / tarea** | 0.3.0 publicada en `main` (PR #5, `3d2d130`); 0.4: H9 hecha y revisada en la rama; H10 en curso (Q-72: a); sin fusionar en `main` |
| **Último punto estable** | H9 revisada (`eb3dcc7`, CI en verde; 4 leves: 1 arreglado y 3 en pendientes); check en verde (229 tests) |
| **Siguiente paso** | H10 según [`tasks/H10.md`](tasks/H10.md) con un `gw-worker`, y su revisión de bloque; luego H9 y H10 a `main`. La persona: etiqueta `v0.3.0` sobre `3d2d130` y `private-check.py --init-local`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10. Presupuesto de compactaciones: 1 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Desde la 0.3.0: H9 (exportación sin copias a medias, códigos `export.*` traducidos, `-dirty` en `VENDOR.json`).

## Hecho (5 últimas)

1. 2026-12-03 — H9: barrido de `gmod/export.py` (`export_catalog`/`ExportError`, copia todo o nada, `source.commit` con `-dirty`).
2. 2026-12-03 — 0.3.0 en `main` (PR #5, `3d2d130`): H1, H3, H4, H7, H8 y `stt`; `published.json` con la huella de la 0.3.0; retro aprobada (H10 a la 0.4).
3. 2026-12-03 — Flujo 0.10.0 → 0.10.1 sobre la misma rama del PR #4 (con permiso de la persona): 115 archivos del flujo, `settings.json` (el gancho vigila también `push_files`/`create_or_update_file`), `AGENTS.md` desde la propuesta conservando `branchCheck` `full` y las reglas del proyecto, marcas a v0.10.1. Revisión en sesión sin hallazgos; retro en `records/retro-2026-12-03-gw-update-0.10.1.md`, aprobada (P1 y P2 para el flujo, P3 aplicada: `AGENTS.md` a 150 líneas, sin aviso).
4. 2026-11-28 — H7: manifiesto sha256, registro de versiones publicadas (invariante 4) y `python3 -m gmod.export` con consumidor de ejemplo.
5. 2026-11-28 — H4: `recommend` (filtro por tarea y licencia, orden por veredicto, estimación e id) y `load_catalog`.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
