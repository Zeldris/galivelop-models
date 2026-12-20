<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/h13-schema` (desde `main`, línea 0.4 sin subir versión) |
| **Fase / tarea** | Bloque H13+H14 revisado (`5c8bba3..1ce6332`): 1 hallazgo importante arreglado (`check_additions_only` falla cerrado con una base mal formada), 3 leves a pendientes. H13 entregado a grun (`P-gx3rbe`) |
| **Último punto estable** | Lo público en inglés y D-27 en `main` (PR #10, `d3ecf03`); check en verde (267 tests) |
| **Siguiente paso** | Persona (2026-12-20): la rama va a la rama de versión `claude/release-v0.5.0` (desde `main`) y H13 entra en `0.5` (movido en el roadmap). Siguiente: PR de esta rama a `claude/release-v0.5.0`; decidir con la persona el número de versión (`pyproject.toml` sigue en `0.3.2`, `0.4` salió a `main` sin subirla); después, las tres fases en el PR de la versión a `main`. H6 bloqueado por Zeldris/galivelop-evaluator#17; gart en Zeldris/galivelop-artifacts#10. Presupuesto de compactaciones: 1 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde |

## Para la próxima publicación

Nada desde la 0.3.2.

## Hecho (5 últimas)

1. 2026-12-20 — H12: `fit.py` sin GPU no calla (`fit.missing` `gpus`), `fit.no_rule` con motor (`fit.no_rule.no_engine` sin él), `hash` de `Fit` y `Manifest`, `recommend` convierte una vez, tests de `memoryHints`; 274 tests en verde.
2. 2026-12-10 — 0.3.2 en `main` (PR #7, `eb18da0`), etiqueta `v0.3.2`; temas del repo en GitHub; entrada 0.3.2 del `CHANGELOG` en inglés.
3. 2026-12-09 — Lo público de GitHub, en inglés (persona): `README.md` en inglés con `README.es.md` enlazado, cabecera del `CHANGELOG` en inglés (entradas hasta la 0.3.1 se quedan en español; las nuevas, en inglés), `languages.public.primary: "en"`, regla de `AGENTS.md`: commits, PR y notas de release en inglés (el trailer sigue siendo `Siguiente:`); Lo interno (`docs/`, bitácora, `GLOSSARY.md`, `catalog/README.md`) sigue en español.
4. 2026-12-08 — GVSDealer encendido (`gvsd.enabled: true`, `installRef` `v0.1.0-a1`): skills `gvsd-inbox` y `gvsd-send` instaladas, `models` ya registrado en `Zeldris/gvsd-data`, bandeja vacía. Sin script de preparación en el entorno (la persona lo rechazó el 2026-12-08), cada sesión que use gvsd: `python3 -m pip install "git+https://github.com/Zeldris/galivelop-shared-dealer@v0.1.0-a1"` (el gancho de inicio da la orden si falta) y `Zeldris/gvsd-data` con escritura (`add_repo` con `push`).
5. 2026-12-08 — D-27 (persona): rama de trabajo → PR → rama de versión → PR → `main`; en `docs/ddd.md` y `AGENTS.md`.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
