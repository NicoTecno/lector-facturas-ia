"""Proceso aparte: saca facturas de la cola y las lee. Ejecutar un solo worker."""
import logging
import time

from . import config, db
from .extraccion import extraer
from .validacion import validar

log = logging.getLogger("worker")


def procesar_siguiente(leer=extraer):
    """Procesa una factura. Devuelve False si la cola está vacía."""
    factura = db.tomar_siguiente()
    if factura is None:
        return False
    log.info("Leyendo #%s %s con %s", factura["id"], factura["nombre"], factura["proveedor_ia"])
    try:
        datos = leer(config.SUBIDAS / factura["archivo"], factura["proveedor_ia"])
        avisos = validar(datos)
    except Exception as e:  # una factura que falla no debe parar la cola
        agotada = factura["intentos"] >= config.MAX_INTENTOS
        log.warning("Fallo en #%s (intento %s): %s", factura["id"], factura["intentos"], e)
        db.guardar(factura["id"], "error" if agotada else "pendiente", avisos=[str(e)])
        if not agotada:
            time.sleep(5)
        return True
    estado = "revisar" if avisos else "correcta"
    db.guardar(factura["id"], estado, datos, avisos)
    log.info("#%s: %s", factura["id"], estado)
    return True


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    db.recuperar_interrumpidas()
    log.info("Worker en marcha. Ctrl+C para parar.")
    try:
        while True:
            if not procesar_siguiente():
                time.sleep(2)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
