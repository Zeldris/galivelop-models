# Retro: actualización del flujo a v0.10.0 (2026-11-29)

Sesión `00402383`, rama `claude/gw-update-0.10.0` (desde `main`).

**Estado:** aprobada por la persona (2026-11-29): P1, P2 y P3 aprobadas para el flujo, en «Para Galivelop-workflow»;
P4 aplazada a `pending.md`; la referencia medida, aplicada en `.claude/gw/gw-opt-tokens.md`.

## Medida (`gw-opt-tokens`, desde el `/clear`)

30 llamadas de la sesión principal, contexto medio 118k (suelo 98k, techo 136k), sin compactaciones; 98 % lectura de
caché. **Arranque fijo ~89k por llamada (75 % de la entrada).** Lo más arrastrado: `git diff --stat` y diff entero de
`templates/es` (3.6k tokens, 75k arrastrados, casi todo reflujo de líneas) y el CHANGELOG en ES y EN (2.9k, 72k).

## Propuestas, de más a menos importante

### P1. Clon del flujo ausente en la nube (general, para el flujo)

Ninguna ruta de `workflowCloneAlso` existía. **Cambio:** en el paso 1 de `gw-update`, si no hay clon, `add_repo` (o
`git clone --depth 1`) a `/home/user/<owner>/<repo>` y traer cada tag con `git fetch --depth 1 origin tag vX.Y.Z`.
**Riesgo:** ninguno.

### P2. Rama propia para la actualización (general, para el flujo)

La sesión estaba en la rama de H1 con 12 commits sin fusionar y hubo que preguntar. **Cambio:** `gw-update` recomienda
por defecto `claude/gw-update-<Y>` desde la rama protegida, con su PR, y deja la tabla de estado de la bitácora a la
rama de trabajo (solo una entrada en «Hecho»). **Riesgo:** un choque leve en la bitácora al fusionar; contrapeso, la
rama de actualización solo añade una línea.

### P3. Leer menos al comparar versiones (general, para el flujo; `gw-opt-tokens` P1 y P2)

**Cambio:** en el paso 3 de `gw-update`, `git diff --word-diff=porcelain v<X> v<Y> -- templates/<idioma>/ | grep -E
'^[-+][^-+]'` en vez de `--stat` y del diff entero, y del CHANGELOG solo la sección del idioma (`### ES`). **Ahorro:**
~100k arrastrados por actualización. **Riesgo:** un cambio que solo mueve líneas no sale; contrapeso, el `.gw-new` se
compara igual contra el archivo del proyecto.

### P4. `AGENTS.md` con 158 líneas (proyecto)

`doctor` avisa por encima de 150 (falla por encima de 250). Casi todo es texto del flujo; las reglas propias ya son
cortas. **Aplazada** a `pending.md`.

## Para Galivelop-workflow

- P1: `gw-update`, paso 1: qué hacer sin clon del flujo en la nube (clon superficial y `fetch --depth 1 origin tag`).
- P2: `gw-update`: rama propia desde la protegida por defecto y la bitácora solo con una entrada en «Hecho».
- P3: `gw-update`, pasos 1 y 3: diff de palabras de las plantillas y solo la sección del idioma del CHANGELOG.
