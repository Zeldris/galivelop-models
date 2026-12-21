<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/release-v0.8.0` (rama de versión). PR #21 (H19) fusionado en ella (`9c3d6c5`); `main` sigue en `0.5.0` |
| **Fase / tarea** | Publicar `0.6.0` (H17-H19): fases 1-3 hechas, retro aprobada y aplicada; PR a `main` confirmado por la persona (2026-12-21) |
| **Último punto estable** | `main` en `507bbb0` (PR #20) |
| **Siguiente paso** | Fusionar el PR de `claude/release-v0.8.0` a `main` con el CI en verde y etiquetar `v0.6.0`; después, H20 (barrido de `gmod/cli.py`, [spec](tasks/H20.md)). H6 bloqueado por Zeldris/galivelop-evaluator#17 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde (315 tests) |

## Para la próxima publicación

`0.6.0` (H17, H18, ya en `main`; H19 en `claude/release-v0.8.0`): versión puesta; se publica con el PR a `main` y la etiqueta `v0.6.0`.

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
