<!-- galivelop-workflow v0.10.2 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/public-english` (desde `ccr-99b59083-p3cl8m`, con `main` en `eb18da0` fusionado) |
| **Fase / tarea** | Lo público en inglés y D-27 hacia `claude/release-v0.4.0` por PR; H12 (`docs/tasks/H12.md`) sin empezar |
| **Último punto estable** | 0.3.2 en `main` (PR #7, `eb18da0`) con etiqueta `v0.3.2`; temas del repo puestos; check en verde |
| **Siguiente paso** | PR de `claude/public-english` a `claude/release-v0.4.0` y, con la confirmación de la persona, fusionarlo; después, H12 en su rama de trabajo con PR a la rama de la `0.4` (D-27). La persona: `private-check.py --init-local`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10. Presupuesto de compactaciones: 1 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Nada desde la 0.3.2.

## Hecho (5 últimas)

1. 2026-12-10 — 0.3.2 en `main` (PR #7, `eb18da0`), etiqueta `v0.3.2`; temas del repo en GitHub; entrada 0.3.2 del `CHANGELOG` en inglés.
2. 2026-12-09 — Lo público de GitHub, en inglés (persona): `README.md` en inglés con `README.es.md` enlazado, cabecera del `CHANGELOG` en inglés (entradas hasta la 0.3.1 se quedan en español; las nuevas, en inglés), `languages.public.primary: "en"`, regla de `AGENTS.md`: commits, PR y notas de release en inglés (el trailer sigue siendo `Siguiente:`); Lo interno (`docs/`, bitácora, `GLOSSARY.md`, `catalog/README.md`) sigue en español.
3. 2026-12-08 — GVSDealer encendido (`gvsd.enabled: true`, `installRef` `v0.1.0-a1`): skills `gvsd-inbox` y `gvsd-send` instaladas, `models` ya registrado en `Zeldris/gvsd-data`, bandeja vacía. Sin script de preparación en el entorno (la persona lo rechazó el 2026-12-08), cada sesión que use gvsd: `python3 -m pip install "git+https://github.com/Zeldris/galivelop-shared-dealer@v0.1.0-a1"` (el gancho de inicio da la orden si falta) y `Zeldris/gvsd-data` con escritura (`add_repo` con `push`).
4. 2026-12-08 — D-27 (persona): rama de trabajo → PR → rama de versión → PR → `main`; en `docs/ddd.md` y `AGENTS.md`.
5. 2026-12-03 — H11: barrido de `gmod/cli.py` (sin «— MiB» sin dato, `fit.no_rule` por `missing`, solo `recommend.*`, `--json` sin textos en stderr, `default_catalog()`, `write_page` todo o nada, `cli.unknown_lang`, `cli.pyproject_unreadable`, `errors` traducidos, `manifest --publish`).

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
