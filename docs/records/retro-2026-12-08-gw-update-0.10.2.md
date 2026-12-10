# Retro — actualización del flujo 0.10.1 → 0.10.2 (2026-12-08)

**Estado:** aprobada (2026-12-08): P1 aplicada en `.claude/gw/gw-opt-tokens.md`; P2 a P5 aprobadas para Galivelop-workflow.

Rama `claude/gw-update-0.10.2`, commit `5198ef3` (CI en verde). Sesión en la nube, 30 llamadas, contexto medio 116k,
arranque fijo ~89k por llamada (77 %). Sin desviaciones de alcance (`task.py deviations` vacío). No cierra bloque ni
versión: no hay barrido que proponer.

## Propuestas, de más grave a menos

### P1 — Sesión abierta fuera del repo (proyecto; ya aprobada en gw-opt-tokens)

La sesión arrancó en `/home/user` con `galivelop-evaluator` adjunto: no cargó `.claude/settings.json` (ni el gancho
`review-before-main` ni el tope de compactación) y pagó dos `AGENTS.md`/`CLAUDE.md` y skills duplicadas. Apuntado en
«Costes conocidos» de `.claude/gw/gw-opt-tokens.md`; antes del PR se comprueban a mano la marca de revisión y el CI.

## Para Galivelop-workflow

### P2 — `apply.py` dice «solo cambia la marca» también en `.gw-new` y en las notas

Con `REVIEW.md` y `GLOSSARY.md` ya lo dice; con `AGENTS.md.gw-new`, `CLAUDE.md.gw-new`, la bitácora y
`.claude/gw/gw-opt-tokens.md` no, y hicieron falta 3 llamadas de diff de plantillas (~60k arrastrados) para ver que
solo cambiaba la línea de marca (y en `AGENTS.md`, el texto de `branchCheck` que el proyecto ya tenía).

### P3 — `apply.py --update --summary`

Se rechaza (`--summary only goes with --dry-run`) y cuesta una llamada repetida. Aceptarlo con `--update` (mismo
resumen de lo aplicado) o decirlo en `gw-update` paso 4.

### P4 — Aviso del matcher antiguo de `review-before-main`

`apply.py` dijo que el matcher antiguo `^mcp__github__(…)$|^Bash$` se mantenía «por ser más ancho que el de la
plantilla», pero el nuevo `^mcp__.*github.*__|^Bash$` lo contiene, y los dos juntos corren el gancho dos veces con
`Bash`. Cuando el nuevo cubre al antiguo, quitarlo en el merge (o decir que es más estrecho).

### P5 — `.gitignore`: líneas duplicadas

El fragmento común añadió `__pycache__/`, que el fragmento de Python ya traía. Saltar las líneas que el archivo ya
tiene. Leve.
