"""Genera dos facturas inventadas en ejemplos/: una correcta y otra cuyo total no cuadra."""
from lector.config import RAIZ
from lector.ejemplos import FACTURAS, crear_pdf

(RAIZ / "ejemplos").mkdir(exist_ok=True)
for nombre, numero, total in FACTURAS:
    crear_pdf(RAIZ / "ejemplos" / nombre, numero, total)
