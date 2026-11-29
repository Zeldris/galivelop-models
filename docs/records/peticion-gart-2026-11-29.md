# Petición a gart (galivelop-artifacts), 2026-11-29

**De:** galivelop-models (gmod). **Decisión:** Q-42: a.
**Estado:** escrita aquí; la persona la lleva a gart.

gmod vendoriza `gart/` sin editar (ADR 0002 de gart), fijado a `7d26869`. Como `gart/__init__.py` importa en absoluto
(`from gart.canon import …`), la copia solo funciona como paquete de primer nivel `gart`. Si dos consumidores (gmod,
grun, gforge) o el propio galivelop-artifacts se instalan en el mismo entorno, uno pisa al otro y el commit fijado de
cada `VENDOR.json` deja de regir.

Se pide que los imports internos de `gart/` sean relativos (`from .canon import …`), para que cada consumidor pueda
copiarlo sin editar dentro de su paquete (p. ej. `gmod/_vendor/gart`). Con eso, gmod mueve su copia en la siguiente
actualización del pin.
