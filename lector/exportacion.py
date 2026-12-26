"""CSV para contabilidad, pensado para Excel en español (separador ; y coma decimal)."""
import csv
import io

from .validacion import a_decimal, totales

EXPORTABLES = ("correcta", "revisada")


def _seguro(valor):
    """Evita que Excel ejecute como fórmula un texto leído de la factura."""
    texto = str(valor or "")
    return "'" + texto if texto.startswith(("=", "+", "-", "@", "\t", "\r")) else texto


def _importe(numero):
    return f"{numero:.2f}".replace(".", ",")


def generar_csv(facturas):
    salida = io.StringIO()
    w = csv.writer(salida, delimiter=";")
    w.writerow(["Fecha", "Número", "Proveedor", "NIF", "Moneda", "Base", "IVA",
                "Retención", "Total", "Archivo"])
    for f in sorted(facturas, key=lambda f: f["id"]):
        if f["estado"] not in EXPORTABLES:
            continue
        d = f["datos"]
        base, cuota = totales(d)
        w.writerow([_seguro(d.get("fecha")), _seguro(d.get("numero")), _seguro(d.get("proveedor")),
                    _seguro(d.get("nif")), _seguro(d.get("moneda")), _importe(base), _importe(cuota),
                    _importe(a_decimal(d.get("retencion")) or 0),
                    _importe(a_decimal(d.get("total")) or 0), _seguro(f["nombre"])])
    return salida.getvalue().encode("utf-8-sig")  # BOM para que Excel respete las tildes
