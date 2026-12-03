# Retro: actualización del flujo a v0.10.1 (2026-12-03)

Rama `claude/gw-update-0.10.0` (PR #4, aún sin fusionar), con permiso de la persona para subir a ella.

**Estado:** aprobada por la persona (2026-12-03): P1 y P2 aprobadas para el flujo, en «Para Galivelop-workflow»;
P3 aplicada en `AGENTS.md` (150 líneas, ya sin aviso).

## Medida (`gw-opt-tokens`)

Sesión corta tras un `/clear` (~20 llamadas). Lo más arrastrado: el CHANGELOG de 0.10.1 en ES (~2.5k tokens) y el
diff de palabras de `AGENTS.md` dos veces (~1.5k cada uno). Ya se aplicó lo de la retro anterior (solo la sección ES,
`--word-diff` en vez del diff entero); no hay más recorte que proponer para una actualización de parche.

## Propuestas, de más a menos importante

### P1. Nada de `/dev/null` como destino de `mv` (sesión; guarda para el flujo)

Para descartar `CLAUDE.md.gw-new` se corrió `mv CLAUDE.md.gw-new /dev/null`: como root, sustituyó el dispositivo por
un archivo normal. Se restauró en el acto (`mknod -m 666 /dev/null c 1 3`) y no afectó al repo. **Cambio:** que la
guarda de órdenes (`careful`/`whole-read.py`) deniegue `mv`/`cp` con destino bajo `/dev/` y remita a `rm`.
**Riesgo:** ninguno.

### P2. El `.gw-new` de `AGENTS.md` no respeta `branchCheck` del proyecto (para el flujo)

La propuesta renderizó «solo los tests relacionados (`branchCheck`)» aunque el proyecto tiene `branchCheck: full`; hubo
que conservar a mano «lo que fije `branchCheck` (aquí `full`…)». **Cambio:** que `apply.py` renderice esa frase con el
valor de `.claude/gw.json`, y que un `.gw-new` que solo cambia la línea de marca (aquí `CLAUDE.md`) se aplique solo.
**Riesgo:** ninguno.

### P3. `AGENTS.md` con 151 líneas (proyecto)

Bajó de 158 a 151 con la plantilla nueva; `doctor` avisa por encima de 150. **Cambio:** juntar en una las dos líneas
de «Los tests no salen a la red» y «Dónde está cada cosa», o seguir aplazado en `pending.md`.

## Barrido de leves

Ningún script nuevo en esta rama: la revisión de lo fusionado a mano (`gw.json`, `settings.json`, `AGENTS.md`,
marcas) no dio hallazgos.

## Para Galivelop-workflow

- P1: guarda contra `mv`/`cp` a `/dev/`.
- P2: `apply.py` renderiza `branchCheck` en la propuesta de `AGENTS.md` y aplica solo un `.gw-new` de marca.
