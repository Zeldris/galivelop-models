<!-- galivelop-workflow v0.11.0 -->
# gw-opt-tokens — notas del proyecto

Las lee la skill `gw-opt-tokens` antes de proponer nada, y se actualizan cuando la persona aprueba un cambio. El flujo
las crea una vez; desde entonces son del proyecto.

## Herramientas que ya ahorran

<!-- Una línea cada una, con cómo se corre. -->
- `python3 .claude/gw/scripts/recover.py --state` y `--search "<texto>"`: recuperar lo que se llevó una
  compactación.
- `gw-orchestrate-dealer`: el trabajo de más de un paso, repartido a subagentes de contexto limpio.

## Costes conocidos

<!-- Lo que se ha visto que cuesta mucho en este proyecto (archivos grandes leídos enteros, salidas largas...). -->
- `git diff --stat` de una rama que trae el flujo vendorizado lista cientos de archivos (4.8k tokens con 244): para
  ver qué trae, `git diff --shortstat` y `python3 .claude/gw/scripts/review-scope.py --workflow <clon>`. (Retro
  2026-11-27, P3.)

- `docs/roadmap.md` y `docs/ddd.md` leídos enteros una y otra vez (8 veces cada uno en 0.1, ~690k arrastrados): el
  roadmap con `python3 .claude/gw/scripts/roadmap.py show <id>` o `list <versión>`; el DDD con
  `grep -n -A8 'D-<n>' docs/ddd.md` sobre la decisión que toca. (Retro 0.1, P3.)
- La salida de un push o check en segundo plano se lee con `tail -5` (la última línea de `push.sh` lo resume); si
  falló, `ci-status.py --failed` o un `grep` de la causa. Un `tail -c 6000` costó 361k arrastrados. (Retro 0.1, P4.)

- Contratos de barrido: de `gart` (copia vendorizada) se mira la firma con `grep -n -A5 'def <nombre>' gart/*.py`; leer
  `gart/canon.py` casi entero costó 242k arrastrados. (Retro 0.3.1, P3.)
- Una tarea nueva que crea una retro entra en el roadmap con su `docs/tasks/<id>.md` en el mismo commit, o lo
  escribe un subagente: escribir el de H11 en la sesión principal costó 6 llamadas y ~250k arrastrados. (H11, Q-75.)

- Sesión en la nube abierta en `/home/user` con otro repo adjunto (`galivelop-evaluator`): arranque fijo ~89k por
  llamada frente a 14-23k desde el repo, dos `AGENTS.md`/`CLAUDE.md`, skills duplicadas y sin `.claude/settings.json`
  (ni ganchos ni tope de compactación). Las sesiones de este proyecto se crean solo con `galivelop-models`, y los
  conectores que no usa (Claude Docs) se desconectan en el cliente; `/context` dice cuánto pesa cada uno.
  (gw-opt-tokens 2026-12-08, P1 y P2.)
- Leer de un archivo solo lo que hace falta (`head -8` para copiar un formato, no el archivo entero: `docs/tasks/H12.md`
  entero arrastró 13,7k tokens). (gw-opt-tokens 2026-12-20, P1.)
- Juntar las consultas de gvsd en una llamada (`gvsd show <id>` directo, `accept` en el mismo comando) en vez de
  ayuda, `show` y `accept` por separado. (gw-opt-tokens 2026-12-20, P2.)
- Las revisiones de bloque y de fase 1 se lanzan con `Agent` `subagent_type: gw-reviewer` (que corre `/code-review`), no con
  la skill `/code-review` directa: esta se ejecuta como `general-purpose`, con un arranque de 40k frente a ~13k, unos
  300k de entrada de más por revisión. (Retro del bloque H13+H14, P1.)

- `roadmap.py show|list|done` no funcionaba porque `roadmapFiles` estaba vacío, y la sesión leía el roadmap con `sed`
  (25.8k arrastrados): rellenado. Desde entonces, el roadmap se lee solo con `roadmap.py`. (Retro de la subida de 0.4.0, P2.)

## Ajustes en vigor

- Ventana de compactación automática: `CLAUDE_CODE_AUTO_COMPACT_WINDOW` en `.claude/settings.json`.

## Referencias medidas

<!-- Cifras medidas con las que comparar: fecha, sesión, contexto medio, llamadas, total. -->
- 2026-11-27, fase 0.1 (sesión `c8fcc8e5`): 95 llamadas, contexto medio 131.6k, arranque fijo ~84k/llamada (64 %),
  1 compactación; subagentes 9 % de la entrada.
- 2026-11-29, actualización del flujo a 0.10.0 (sesión `00402383`): 30 llamadas, contexto medio 118k, arranque fijo
  ~89k/llamada (75 %), sin compactaciones ni subagentes.
- 2026-12-03, antes de llevar la 0.3.0 a `main` (sesión `84a20f52`, desde el `/clear`): 24 llamadas, contexto medio
  61.7k, arranque fijo ~22.8k/llamada (37 %), sin compactaciones ni subagentes.
- 2026-12-03, H10 y antes de llevar la 0.3.1 a `main` (sesión `06a301ed`, desde el `/clear`): 35 llamadas, contexto
  medio 97k, arranque fijo ~14.3k/llamada (15 %), sin compactaciones; 3 subagentes, 1,1M de entrada.
- 2026-12-03, H11 entera (sesión `6940d688`): 32 llamadas, contexto medio 77k (techo 100k), arranque fijo
  ~27.3k/llamada (35 %), sin compactaciones; 4 subagentes, 69 llamadas, 3,3M de entrada.
- 2026-12-08, actualización del flujo a 0.10.2 (sesión `00402383`, en la nube desde `/home/user`): 30 llamadas,
  contexto medio 116k, arranque fijo ~89k/llamada (77 %), sin compactaciones ni subagentes.
- 2026-12-20, cierre de la 0.4.0 (sesión `6ad77f5e`): 34 llamadas, contexto medio 63k (techo 75k), arranque fijo
  ~25.6k/llamada (40 %), sin compactaciones ni subagentes.
- No lanzar `--help` de scripts conocidos (un `questions.py --help` junto a `handoff.md` arrastró 13,6k): `questions.py add|answer|list`,
  `ci-status.py --wait|--failed|--json`, `push.sh <rama>`, `reviewed.sh`. (gw-opt-tokens 0.5.0, P1.)
- Releer menos lo mismo: la bitácora con `recover.py --state`, lo pendiente con `grep -n '^- ' docs/records/pending.md`, y el trabajo
  sobre `gmod/export.py` a un subagente (en 0.5.0: bitácora 5x, pending 4x, export.py 4x, ~40k arrastrados). (gw-opt-tokens 0.5.0, P2.)
- Conectores sin uso (Claude Docs y similares): desconectarlos en el cliente (`/context`); es la mayor parte del arranque fijo, ~25,7k
  por llamada, el 34 % del gasto medido en 0.5.0. Lo hace la persona. (gw-opt-tokens 0.5.0, P3.)
- Revisión de fase 1: se lanza **una vez** por diff, con `gw-reviewer`; `/code-review` no se encadena dentro de otra
  revisión ni se repite sobre el mismo diff (en 0.6.0 corrieron dos con Opus: 559k + 475k de input, ~45 % del gasto de
  subagentes). (gw-opt-tokens 2026-12-20, P1.)
- El encargo a `gw-reviewer` dice «revisa tú, sin la skill `/code-review`»: la skill abre otro revisor y cada revisión
  se hace dos veces (678k de entrada de más en H21). El método lo dan `REVIEW.md` y el formato de hallazgos del encargo.
  (Retro 0.7.1, P1.)
