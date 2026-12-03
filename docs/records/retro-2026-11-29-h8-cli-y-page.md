# Retro: bloque H8, CLI `gmod` y `gmod page` (2026-11-29)

Sesión `9cc88c64`, rama `claude/release-v0.1.0`, commits `b4c2e0e`..`663325f`. Retro de bloque: sin medida de
`gw-opt-tokens` (esa va con la subida a `main`).

**Estado:** aprobada por la persona (2026-11-29): P1 y P4 aprobadas para el flujo, en «For Galivelop-workflow»;
P2 aprobada y aplicada; P3 aprobada (H9 en la 0.4, solo `gmod/export.py`); P5 aprobada y aplicada con
`docs/agent-map.md`.

## Qué pasó

Tres pasos (CLI, `gmod page`, revisión) repartidos a `gw-worker`, revisión con `gw-reviewer`: 3 medios arreglados
(`Findings: 3`, tests en rojo sin el arreglo) y 6 leves a `pending.md`. CI verde en `663325f`, 195 tests. Dos
tropiezos: la bitácora del commit de arreglos quedó un paso atrás, y el worker de arreglos chocó con `commit-msg` por
poner `Siguiente:` en un párrafo aparte.

## Propuestas, de más a menos importante

### P1. Avisar cuando la bitácora y el trailer `Siguiente:` no casan (general, para el flujo)

En `663325f` el trailer dice «retro de H8» y la bitácora, en el mismo commit, «Arreglos de la revisión del bloque
H8… luego retro»: se escribió antes de que el worker hiciera los arreglos. La sesión siguiente arrancó con un
siguiente paso ya hecho y tuvo que deducirlo del log. **Cambio:** `commit-msg` (o `handoff.py`) compara el
`Siguiente:` del mensaje con el «Siguiente paso» de la bitácora del commit y avisa si no comparten el comienzo.
**Riesgo:** avisos falsos si se redactan distinto; que sea aviso, no rechazo.

### P2. Los tests que esperan un fallo, comprobados por un test (proyecto)

La regla de `AGENTS.md` («un test que espera un fallo comprueba el motivo») se rompió en cinco tests de H8 (leve en
`pending.md`) y la revisión lo cazó a mano. Es mecánica. **Cambio:** `tests/test_hygiene.py`, que recorre `tests/` con
`ast` y falla en cada función que compara un código de salida distinto de 0 (o `assertTrue(err)`) sin un
`assertIn`/`assertRegex` sobre el texto en la misma función. **Riesgo:** algún caso legítimo; se marca con un
comentario de exención.

### P3. Barrido H9 de `gmod/export.py` para la 0.4 (proyecto)

`gmod/export.py` es el script con más leves abiertos (4) y lo tocó este bloque. H9 los cierra:

- `export.dest_not_empty` y `export.vendor_invalid` sin texto en los locales (van en f-strings); que `export.main`
  devuelva los problemas y la CLI los pase por `t()`. Con eso, el test de cobertura de locales los ve.
- destino a medias tras un `OSError` en la copia: escribir en un hermano temporal y renombrar al final.
- traceback sin `pyproject.toml`, con comentario tras `version` o desde una copia `--with-code`: códigos `export.no_*`.
- `source.commit` de `VENDOR.json` sin `-dirty` ni comprobación de `--show-toplevel`.

`gmod/cli.py` tiene 3 (el `ValueError` desempaquetado, `DEFAULT_CATALOG` desde `__file__`, el «— MiB»); queda para
otro barrido o entra en H9 si la persona lo pide.

### P4. El encargo del worker nombra la forma de los trailers (general, para el flujo)

El worker de arreglos perdió un intento con `commit-msg` por `Siguiente:` en otro párrafo. **Cambio:** la plantilla de
encargo de `gw-orchestrate-dealer` dice «`Findings:`, `Refs:` y `Siguiente:` juntos en el último párrafo».
**Riesgo:** ninguno.

### P5. El aviso fijo de `agent-map` (proyecto, leve)

Cada check avisa de que no hay `docs/agent-map.md`, y los workers lo repiten en cada informe. **Cambio:** crear el
mapa (el paquete ya tiene seis módulos) o apagar el aviso en `.claude/gw.json`. **Riesgo:** ninguno.

## Skills

`gw-orchestrate-dealer`, `gw-reviewer` y `red-without-fix.sh` funcionaron: los tres medios llegaron con su test en
rojo. El único fallo de skill es P4.

## For Galivelop-workflow

- P1: aviso cuando el «Siguiente paso» de la bitácora y el trailer `Siguiente:` del mismo commit no casan.
- P4: trailers juntos en el último párrafo, dicho en la plantilla de encargo de `gw-orchestrate-dealer`.
