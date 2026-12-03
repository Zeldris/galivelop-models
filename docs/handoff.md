<!-- galivelop-workflow v0.10.1 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/release-v0.1.0` (sesión local; reúne `ccr-c9ef964f-38192u` y `ccr-99b59083-p3cl8m`) |
| **Fase / tarea** | 0.2 hecha (H1, H3, H4); de la 0.3, H7 y H8 hechos (revisión del bloque H8 cerrada); retro de H8 escrita |
| **Último punto estable** | Retro de H8 aplicada; check en verde en local con LANG=C y es (199 tests); los tests de mensajes fijan `--lang` |
| **Siguiente paso** | Publicar 0.3.0 en main (Q-69: a): `main` (flujo v0.10.1) ya fusionado; revisión hecha (3 leves a pending.md); retro escrita en `records/retro-2026-12-03-v0.3-subida-a-main.md` y presentada, esperando la decisión (P1 H10, P2 flujo) y Q-71 (commit de versión en este PR); falta reviewed.sh y PR. Antes de subir a main, la persona crea la lista local de nombres privados (`private-check.py --init-local`, aviso de doctor). H9 después en otra rama. Gart: Zeldris/galivelop-artifacts#10. H6 bloqueado por Zeldris/galivelop-evaluator#17. Presupuesto de compactaciones: 1 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Desde la 0.1.0: esquemas y `validate_catalog` (H1), `fit` (H3), `recommend` (H4), manifiesto y exportación (H7) y `stt` con Whisper, todo en `[Unreleased]` del CHANGELOG

## Hecho (5 últimas)

1. 2026-12-03 — Flujo 0.10.0 → 0.10.1 sobre la misma rama del PR #4 (con permiso de la persona): 115 archivos del flujo, `settings.json` (el gancho vigila también `push_files`/`create_or_update_file`), `AGENTS.md` desde la propuesta conservando `branchCheck` `full` y las reglas del proyecto, marcas a v0.10.1. Revisión en sesión sin hallazgos; retro en `records/retro-2026-12-03-gw-update-0.10.1.md`, aprobada (P1 y P2 para el flujo, P3 aplicada: `AGENTS.md` a 150 líneas, sin aviso).
2. 2026-11-28 — H7: manifiesto sha256, registro de versiones publicadas (invariante 4) y `python3 -m gmod.export` con consumidor de ejemplo.
3. 2026-11-28 — H4: `recommend` (filtro por tarea y licencia, orden por veredicto, estimación e id) y `load_catalog`.
4. 2026-11-28 — H3: `fit` con reglas de memoria, `sharedMemory` en `gmod.machine/0` y `Gpu`.
5. 2026-11-28 — H5 probado en la Steam Deck LCD: 4 núcleos, 8 hilos, GPU AMD `163f` integrada sin VRAM, `vulkan` y `cpu`.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
