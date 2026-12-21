<!-- galivelop-workflow v0.11.0 -->
# Bitácora (traspaso)

> Léela entera al empezar cualquier sesión. Lo que no está subido no existe: commit + push en cada punto estable,
> con esta bitácora actualizada en el mismo commit. El flujo nunca la sobrescribe una vez creada.

## Estado actual

| Campo | Valor |
|---|---|
| **Rama** | `claude/release-v0.7.2` |
| **Fase / tarea** | H22 hecha y fusionada en la rama (`de48a3a`); 0.7.2 sin publicar, 2026-12-21 |
| **Último punto estable** | `de48a3a` en la rama; `main` en `883d45f` (PR #25) |
| **Siguiente paso** | Preparar la 0.7.2 (versión, revisión pre-PR, `gw-opt-tokens` y retro) y su PR, con confirmación de la persona (pendiente: si arregla antes el leve de `catalog/models` como archivo); Peticiones de adopción enviadas el 2026-12-21 (P-d4wrx4, P-x4ncn6, P-m890s2, P-ev859c, P-6vq9c6, P-xkyb5b); H6 bloqueado por Zeldris/galivelop-evaluator#17 |
| **Check** | `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`, `python3 -m unittest discover -s tests -t .`: verde (349 tests) |
| **Presupuesto de compactaciones** | 0 |

## Para la próxima publicación

0.7.2: H22.

## Hecho (5 últimas)

1. 2026-12-21 — H21: barrido de `gmod/cli.py`: `cli.manifest.write_failed`, `is_dir`/`is_file` sin traza, `--lang` no admitido en el idioma del entorno también en ayuda y errores de uso, salida con argumentos no UTF-8 escapada; 344 tests en verde.
2. 2026-12-21 — H20: barrido de `gmod/cli.py`: errores de uso en JSON con `--json`, `cli.unknown_lang` en el idioma del entorno, esquema `gmod.detect.0.json` y `OSError` de lectura con mensaje; 337 tests en verde.
3. 2026-12-20 — H12: `fit.py` sin GPU no calla (`fit.missing` `gpus`), `fit.no_rule` con motor (`fit.no_rule.no_engine` sin él), `hash` de `Fit` y `Manifest`, `recommend` convierte una vez, tests de `memoryHints`; 274 tests en verde.
4. 2026-12-10 — 0.3.2 en `main` (PR #7, `eb18da0`), etiqueta `v0.3.2`; temas del repo en GitHub; entrada 0.3.2 del `CHANGELOG` en inglés.
5. 2026-12-09 — Lo público de GitHub, en inglés (persona): `README.md` en inglés con `README.es.md` enlazado, cabecera del `CHANGELOG` en inglés (entradas hasta la 0.3.1 se quedan en español; las nuevas, en inglés), `languages.public.primary: "en"`, regla de `AGENTS.md`: commits, PR y notas de release en inglés (el trailer sigue siendo `Siguiente:`); Lo interno (`docs/`, bitácora, `GLOSSARY.md`, `catalog/README.md`) sigue en español.

## Pendiente

Lo pendiente está en [`docs/records/pending.md`](records/pending.md); se añade y se quita allí.

## Comprobar el estado

- Últimos commits: `git fetch origin <rama> && git log --oneline -5 origin/<rama>`.
- El check: `python3 .claude/gw/scripts/md-links.py`, `python3 .claude/gw/scripts/agent-map.py`, `python3 .claude/gw/scripts/ci-local.py --validate`, `python3 .claude/gw/scripts/tests-after-main.py`.
- Flujo bien montado: `python3 .claude/gw/scripts/doctor.py`.
- Estado de la bitácora tal como lo recibe una sesión nueva: `python3 .claude/gw/scripts/recover.py --state`.
