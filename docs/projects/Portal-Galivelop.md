# Portal-Galivelop: ficha de galivelop-models

Tarea para el repo `Portal-Galivelop`, no para este. Este repo ya genera la página del atlas con
`python3 -m gmod page <destino>` (escribe `atlas.json` e `index.html`, sin recursos externos, en es y en); falta que
el portal la publique y tenga la ficha del proyecto. Contexto: `docs/ddd.md` (D-15) y `docs/tasks/H8.md`.

## Tareas del portal

- [ ] Llevar el borrador `docs/records/pendiente-models/ficha.json` del portal a
  `src/data/proyectos/galivelop-models.json`, con los textos en es, gl y en (el gallego lo pone el portal), y dejar
  `npm run check` en verde.
- [ ] Generar la página con `python3 -m gmod page <destino>` desde un clon de este repo, en una versión publicada del
  catálogo, y copiar `atlas.json` e `index.html` a `public/` del portal; enlazarla desde la ficha.
- [ ] Repetirlo en cada versión publicada del catálogo (una nueva línea en `catalog/published.json`): regenerar,
  copiar y comprobar que la versión y la huella de la página son las del catálogo nuevo.
- [ ] No decir «firmado» (D-15): el catálogo lleva huellas sha256, no firma.
