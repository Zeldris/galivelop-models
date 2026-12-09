<!-- galivelop-workflow v0.10.2 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `ccr-99b59083-p3cl8m` (al día con `main` en `24e4bc8`; sus 12 commits de H1 ya estaban en `main` desde la 0.3.0) |
| **Fase / tarea** | Flujo 0.10.2 en `main` (PR #8); siguiente, H11 |
| **Último punto estable** | PR #8 fusionado en `main` (`24e4bc8`, squash, CI en verde); `ccr-99b59083-p3cl8m` trae `main` por merge con el árbol de `main` (más `records/peticion-gart-2026-11-29.md`); check en verde |
| **Siguiente paso** | H11 (barrido de `gmod/cli.py`, versión `0.4`) con el flujo de D-27: rama de trabajo → PR → rama de la `0.4` → PR → `main`; rama de la versión `claude/release-v0.4.0` creada desde `main` (`24e4bc8`); la rama de trabajo es `ccr-99b59083-p3cl8m` y su PR va a `claude/release-v0.4.0`. La persona: etiquetas `v0.3.0` sobre `3d2d130` y `v0.3.1` sobre `a741104`, y `private-check.py --init-local`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Desde la 0.3.0: H9 (exportación sin copias a medias, códigos `export.*` traducidos, `-dirty` en `VENDOR.json`) y H10
(validación del catálogo: sin problemas derivados, `catalog.float`, `catalog.no_rule`, params nuevos de
`catalog.variant_id`, esquemas con lectura estricta y caché, `load_catalog` con una sola lectura).

## Hecho (5 últimas)

1. 2026-12-09 — Lo público de GitHub, en inglés (persona): `README.md` en inglés con `README.es.md` enlazado, cabecera del `CHANGELOG` en inglés (entradas hasta la 0.3.1 se quedan en español; las nuevas, en inglés), `languages.public.primary: "en"`, regla de `AGENTS.md`: commits, PR y notas de release en inglés (el trailer sigue siendo `Siguiente:`); temas del repo pendientes de la persona (el proxy no deja escribirlos): `local-ai`, `llm`, `model-catalog`, `python`, en Settings → About del repo. Lo interno (`docs/`, bitácora, `GLOSSARY.md`, `catalog/README.md`) sigue en español.
2. 2026-12-08 — GVSDealer encendido (`gvsd.enabled: true`, `installRef` `v0.1.0-a1`): skills `gvsd-inbox` y `gvsd-send` instaladas, `models` ya registrado en `Zeldris/gvsd-data`, bandeja vacía. Sin script de preparación en el entorno (la persona lo rechazó el 2026-12-08), cada sesión que use gvsd: `python3 -m pip install "git+https://github.com/Zeldris/galivelop-shared-dealer@v0.1.0-a1"` (el gancho de inicio da la orden si falta) y `Zeldris/gvsd-data` con escritura (`add_repo` con `push`).
3. 2026-12-08 — D-27 (persona): rama de trabajo → PR → rama de versión → PR → `main`; en `docs/ddd.md` y `AGENTS.md`.
4. 2026-12-08 — Flujo 0.10.2 en `main` (PR #8, `24e4bc8`, con la confirmación de la persona y el CI en verde). `ccr-99b59083-p3cl8m` puesta al día con `main`: sus 12 commits de H1 eran versiones anteriores de lo que ya llevó la 0.3.0, así que el merge toma el árbol de `main`.
5. 2026-12-08 — Flujo 0.10.1 → 0.10.2 en `claude/gw-update-0.10.2`: 111 archivos del flujo, `changelog.py` y `gvsd.py` nuevos (`gvsd` apagado), matcher del gancho `review-before-main` a `^mcp__.*github.*__|^Bash$` sin el antiguo duplicado, `AGENTS.md`/`CLAUDE.md` del proyecto conservados (la plantilla solo trae `branchCheck`, que ya estaba), marcas a v0.10.2.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
