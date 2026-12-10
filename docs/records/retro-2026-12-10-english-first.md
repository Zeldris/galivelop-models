# Retro: 0.3.2 en `main` y lo público en inglés (2026-12-10, sesión `e684899f`)

**Estado:** aprobada y aplicada (P1: las cuatro ramas borradas el 2026-12-10); W1 a W3 aplazadas al flujo

Gasto (`measure.py`, hasta el PR #9): 29 llamadas, contexto medio 81k (techo 110k), arranque fijo ~24.7k/llamada
(30 %), sin compactaciones ni subagentes. Sin propuesta de ahorro: ningún resultado pasó de 2,6k tokens.

## Propuestas

- **P1 (proyecto, leve):** borrar las ramas remotas ya integradas por squash (`ccr-99b59083-p3cl8m`, `claude/h11-cli`,
  `claude/gw-update-0.10.2`, `claude/public-english`), antes comprobando cada una contra `main`. El aviso de ramas con
  commits sin fusionar las mezcla con las que sí tienen trabajo, y se pasó por alto la que traía D-27 y el inglés.

## For Galivelop-workflow

- **W1:** `recover.py --state` lista las ramas con commits sin fusionar sin fecha ni contenido. Una bitácora más nueva
  que la propia en otra rama debería salir destacada con su «Siguiente paso»: aquí el PR #7 fue directo a `main`
  contra D-27, decidida dos días antes en otra rama.
- **W2:** `ci-status.py --wait` sobre un commit de `main` espera sin fin cuando ningún workflow corre en push a `main`
  (10 min perdidos). Debería salir al momento diciendo que no hay CI para esa rama.
- **W3:** `merge-main.py` no pudo resolver la marca de versión de la bitácora: «apply.py is not next to this script».
