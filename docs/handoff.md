<!-- galivelop-workflow v0.10.2 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/gw-update-0.10.2` (desde `main` en `a741104`, con 0.3.1 ya fusionada) |
| **Fase / tarea** | Flujo Galivelop-workflow 0.10.1 → 0.10.2: aplicado, falta revisión, retro y PR |
| **Último punto estable** | `5198ef3` con CI en verde; gw-opt-tokens aprobado (P1, P2 en notas); retro `records/retro-2026-12-08-gw-update-0.10.2.md` presentada, pendiente de la persona |
| **Siguiente paso** | Decisión de la persona sobre la retro del flujo 0.10.2 → `**Estado:**`, `reviewed.sh` (sesión fuera del repo: marca y CI se comprueban a mano) y PR a `main`; después, H11 (en la rama de H1, `ccr-99b59083-p3cl8m`, quedan 12 commits sin fusionar). La persona: etiquetas `v0.3.0` sobre `3d2d130` y `v0.3.1` sobre `a741104`, y `private-check.py --init-local`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Desde la 0.3.0: H9 (exportación sin copias a medias, códigos `export.*` traducidos, `-dirty` en `VENDOR.json`) y H10
(validación del catálogo: sin problemas derivados, `catalog.float`, `catalog.no_rule`, params nuevos de
`catalog.variant_id`, esquemas con lectura estricta y caché, `load_catalog` con una sola lectura).

## Hecho (5 últimas)

1. 2026-12-08 — Flujo 0.10.1 → 0.10.2 en `claude/gw-update-0.10.2`: 111 archivos del flujo, `changelog.py` y `gvsd.py` nuevos (`gvsd` apagado), matcher del gancho `review-before-main` a `^mcp__.*github.*__|^Bash$` sin el antiguo duplicado, `AGENTS.md`/`CLAUDE.md` del proyecto conservados (la plantilla solo trae `branchCheck`, que ya estaba), marcas a v0.10.2.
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
