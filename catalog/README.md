# Catálogo de gmod

Datos del catálogo, migrados en H2 desde los cuatro consumidores. Solo JSON; lo valida `gmod.validate_catalog("catalog")` (H1) contra los esquemas de `schemas/`.

## Qué hay

- `licenses.json`: licencias (`apache-2.0`, `llama-3.1-community`, `mit`, `unconfirmed`).
- `models/<model-id>.json`: 15 modelos, una variante cada uno (formato, cuantización, origen, archivos, licencia, runtimes).
- `machines/<id>.json`: 2 máquinas, `steam-deck` y `gpu-12gb`.
- `memory-rules.json`: reglas de memoria por motor para `fit` (H3, a mano, D-5).
- `stores.json`: almacenes de `gmod inventory` (H23, D-28), las carpetas donde una app guarda modelos. Cada uno con `id`, `layout` (`ollama`: `manifests/` y `blobs/`; `files`: archivos sueltos) y `candidates`: `env` (variable, con `join` opcional de subcarpetas) o `home` (subcarpetas desde la carpeta personal), y `os` (`linux`, `windows`). Todavía no entra en el manifiesto ni en la exportación.
- `manifest.json` y `published.json` (H7): la huella sha256 de cada archivo y la global (`gmod.manifest/0`, se regenera con `write_manifest`) y el registro de versiones publicadas con su huella (`gmod.published/0`, solo altas).

## Forma

La forma (claves en inglés, camelCase, bytes enteros, memoria en MiB, listas ordenadas por id) la fijan `gmod/schemas/gmod.model.0.json`, `gmod/schemas/gmod.machine.0.json`, `gmod/schemas/gmod.licenses.0.json` y `gmod/schemas/gmod.stores.0.json` (`/0`, provisionales hasta H6). Lo que un esquema sin `if` no puede decir (campos según el origen, base de un LoRA, ids únicos, licencia existente, suma de bytes, `steam-deck` presente) lo comprueba `gmod/catalog.py`; ejemplos en `tests/fixtures/schemas/`. Las variantes de Ollama llevan `layers` (su suma es igual a `bytes`; `other` recoge lo que no es modelo, proyector ni borrador) y digest del manifiesto; las de Hugging Face, un origen por archivo, fijado a commit de 40 hex.

**Consumidores de `gmod.machine/0`:** `grun` (zeldris/galivelop-runtime) lee el hardware con `gmod detect --json`, no una copia del esquema: la salida lleva `"schema": "gmod.machine/0"` y solo los campos del hardware (`cpu`, `ramMiB`, `gpus`, `computeApis`, `os`), porque un equipo detectado no tiene `id`, `name` ni `provenance`. Esa salida no valida contra `gmod.machine.0.json` (el de las máquinas del catálogo) sino contra `gmod/schemas/gmod.detect.0.json`, que comparte sus definiciones. Sigue provisional hasta H6 y puede pasar a `/1` al cerrarlo.

## De dónde sale cada dato

Todo sale de `docs/records/diferencias-catalogos-2026-11-27.md`: la tabla de modelos y máquinas (secciones 1 y 2) y lo resuelto con red (sección 5, que manda sobre la 1). La sección 6 de ese archivo resume la migración. Cada modelo y máquina cita en `provenance` el consumidor, la ruta y el commit leídos.

Los dos Whisper (`stt`, Q-43) no vienen de un consumidor: salen de la búsqueda de `docs/records/stt-candidatos-2026-11-27.md`, que citan en `provenance`.

## Qué no está aquí

Lo propio de cada app (ajustes, reservas de memoria, roles, asignación por rol) se queda en su consumidor (D-11, D-20, D-22).
