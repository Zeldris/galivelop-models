<!-- galivelop-workflow v0.9.1 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/release-v0.1.0` (sesión local; reúne `ccr-c9ef964f-38192u` y `ccr-99b59083-p3cl8m`) |
| **Fase / tarea** | 0.2 hecha (H1, H3, H4); de la 0.3, H7 y H8 hechos (revisión del bloque H8 cerrada); retro de H8 escrita |
| **Último punto estable** | Revisión del bloque H8 cerrada (`Findings: 3`, `663325f`), check y CI en verde (195 tests) |
| **Siguiente paso** | Retro de H8 decidida (1. a, 2. a, 3. a, 4. a, 5. b): un worker aplica P2 (`tests/test_hygiene.py`) y P5 (`docs/agent-map.md`); H9 ya en el roadmap; luego H6 o la publicación 0.2. Presupuesto de compactaciones: 1. Pedir a gart imports relativos (Q-42: a). D-19 pedida a GVE en Zeldris/galivelop-evaluator#17 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Desde la 0.1.0: esquemas y `validate_catalog` (H1), `fit` (H3), `recommend` (H4), manifiesto y exportación (H7) y `stt` con Whisper, todo en `[Unreleased]` del CHANGELOG

## Hecho (5 últimas)

1. 2026-11-28 — H7: manifiesto sha256, registro de versiones publicadas (invariante 4) y `python3 -m gmod.export` con consumidor de ejemplo.
2. 2026-11-28 — H4: `recommend` (filtro por tarea y licencia, orden por veredicto, estimación e id) y `load_catalog`.
3. 2026-11-28 — H3: `fit` con reglas de memoria, `sharedMemory` en `gmod.machine/0` y `Gpu`.
4. 2026-11-28 — H5 probado en la Steam Deck LCD: 4 núcleos, 8 hilos, GPU AMD `163f` integrada sin VRAM, `vulkan` y `cpu`.
5. 2026-11-28 — Fusionadas aquí `ccr-c9ef964f-38192u` (stt) y `ccr-99b59083-p3cl8m` (H1); preguntas de stt renumeradas a Q-43 a Q-45.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
