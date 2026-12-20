# Retro: cierre del bloque H13+H14 en `claude/h13-schema` (2026-12-20, sesiones `d3738617` y `7f47f0eb`)

**Estado:** aprobada y aplicada (P1: nota en `.claude/gw/gw-opt-tokens.md`; P2 con la opción `gmod/export.py`: H15 en `0.6`, `docs/tasks/H15.md`); P3, lo del flujo, aplazado a su gw-update

Gasto (`gw-opt-tokens`), sin compactaciones:

- H14 (`d3738617`): 13 llamadas con un contexto medio de 65k, más un `gw-worker` Sonnet de 19 llamadas (arranque 13k), 1,6M de entrada.
- Cierre (`7f47f0eb`): 23 llamadas con un contexto medio de 65k (techo 80k). El arranque fijo es de ~25,5k por llamada (39 %). La revisión se hizo con un subagente `general-purpose` en Opus de 11 llamadas: arranque 40k, 724k de entrada.

Qué pasó: la revisión del bloque (`5c8bba3..1ce6332`) dio 1 hallazgo importante, ya arreglado en `edb5dc7`, con el CI en verde: `check_additions_only` dejaba pasar sin comprobar nada un `published.json` mal formado en `main`. Los 3 hallazgos leves están en `docs/records/pending.md`. No hubo desvíos (`task.py deviations` vacío).

## Propuestas

- **P1 (proyecto, gasto):** la revisión de bloque se lanzó con la skill `/code-review`, que se ejecuta como un subagente `general-purpose` con un arranque de 40k. Lanzada con `Agent` `subagent_type: gw-reviewer`, que corre el mismo `/code-review` y en el mismo modelo (Opus), el arranque está cerca de 13k: unos 27k × 11 llamadas ≈ 300k de entrada menos por revisión. Se apunta en «Costes conocidos» de `.claude/gw/gw-opt-tokens.md`. Riesgo de calidad: ninguno, porque son el mismo modelo y la misma skill.
- **P2 (proyecto, barrido):** H15 (el id se pone a mano porque `next-id` necesita `plan`): un barrido de `gmod/export.py`, que es el script con más leves abiertos (3, todos de H9):
  - el temporal `.gmod-export-*` que queda tras un SIGTERM;
  - el `unlink` del `finally` de `_publish`, que corta la limpieza;
  - el `except OSError` de `export_catalog`, que envuelve demasiado.

  Alternativa, entre los scripts que tocó el bloque: `gmod/manifest.py`, con 2 leves (`publish_version` con un `kind` ajeno, de H11; el docstring de la cobertura, de H14), más la nota en `docs/questions.md`. Va en la próxima versión que no haya empezado.
- **P3 (flujo):** ver abajo.

## For Galivelop-workflow

- `before-stop.py` exigió programar una comprobación del CI cuando ya corría `ci-status.py --wait` en segundo plano, y eso costó un turno de más. El gancho debería dar por cubierta la espera si hay una tarea en segundo plano con `ci-status.py --wait` para el mismo commit. Otra opción: que `push.sh` lance esa espera y deje una marca que el gancho lea.
- La fila «Closing a block» de `gw-selector` dice `/code-review`, pero no dice que se lance con `gw-reviewer` (P1). Hay que nombrar ahí el `subagent_type`.
