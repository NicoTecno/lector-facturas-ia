"""Facturas inventadas: para probar la IA y para ver la app sin tener ninguna."""
import uuid

import pymupdf

from . import config, db
from .validacion import validar

# (archivo, número, total): la segunda no cuadra a propósito.
FACTURAS = (("factura_correcta.pdf", "EJ-001", 121), ("factura_descuadrada.pdf", "EJ-002", 127))


def crear_pdf(ruta, numero, total):
    doc = pymupdf.open()
    pagina = doc.new_page()
    lineas = ["FACTURA", "", "Papeleria Ejemplo S.L.", "NIF: B00000000", "",
              f"Factura n.: {numero}", "Fecha: 15/03/2026", "Cliente: Cliente de Prueba", "",
              "Material de oficina", "", "Base imponible:      100,00 EUR",
              "IVA 21%:              21,00 EUR", f"TOTAL:               {total},00 EUR"]
    for i, texto in enumerate(lineas):
        pagina.insert_text((60, 70 + i * 24), texto, fontsize=14)
    doc.save(ruta)
    doc.close()


def cargar_demo():
    """Añade las dos facturas ya leídas. No llama a ninguna IA."""
    config.SUBIDAS.mkdir(parents=True, exist_ok=True)
    for nombre, numero, total in FACTURAS:
        archivo = uuid.uuid4().hex + ".pdf"
        crear_pdf(config.SUBIDAS / archivo, numero, total)
        datos = {"proveedor": "Papeleria Ejemplo S.L.", "nif": "B00000000", "numero": numero,
                 "fecha": "2026-03-15", "moneda": "EUR", "retencion": 0, "total": total,
                 "lineas_iva": [{"base": 100, "tipo": 21, "cuota": 21}]}
        avisos = validar(datos)
        db.insertar_leida(nombre, archivo, "demo", "revisar" if avisos else "correcta", datos, avisos)
