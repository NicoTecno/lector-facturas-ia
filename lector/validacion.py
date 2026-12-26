"""Comprobaciones aritméticas. Aquí no interviene la IA."""
from datetime import date
from decimal import Decimal, InvalidOperation

TOLERANCIA = Decimal("0.02")  # margen para redondeos


def a_decimal(valor):
    """Convierte 1234.5, "1.234,50" o "1234,50 €" a Decimal. None si no se puede."""
    if valor is None or isinstance(valor, bool):
        return None
    texto = str(valor).strip().replace("€", "").replace("$", "").replace(" ", "")
    if "," in texto and "." in texto:
        miles = "." if texto.rfind(",") > texto.rfind(".") else ","
        texto = texto.replace(miles, "")
    texto = texto.replace(",", ".")
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        return None
    return numero if numero.is_finite() else None


def totales(datos):
    """Devuelve (base total, IVA total) sumando todas las líneas de IVA."""
    lineas = datos.get("lineas_iva") or []
    base = sum((a_decimal(l.get("base")) or 0 for l in lineas), Decimal(0))
    cuota = sum((a_decimal(l.get("cuota")) or 0 for l in lineas), Decimal(0))
    return base, cuota


def formato_importe(numero):
    """1234.5 -> "1.234,50", como se escribe en España."""
    return f"{numero:,.2f}".translate(str.maketrans(",.", ".,"))


def diferencia(datos):
    """Total impreso menos lo que suman las líneas. None si no se puede calcular."""
    total = a_decimal(datos.get("total"))
    if total is None or not datos.get("lineas_iva"):
        return None
    base, cuota = totales(datos)
    retencion = abs(a_decimal(datos.get("retencion")) or Decimal(0))
    return total - (base + cuota - retencion)


def validar(datos):
    """Devuelve la lista de avisos. Lista vacía significa que todo cuadra."""
    avisos = []

    for campo, nombre in (("proveedor", "el proveedor"), ("numero", "el número de factura"),
                          ("fecha", "la fecha")):
        if not str(datos.get(campo) or "").strip():
            avisos.append(f"Falta {nombre}.")

    if datos.get("fecha"):
        try:
            date.fromisoformat(str(datos["fecha"]))
        except ValueError:
            avisos.append("La fecha no es válida (formato AAAA-MM-DD).")

    lineas = datos.get("lineas_iva") or []
    if not lineas:
        avisos.append("No hay ninguna línea de IVA.")

    for n, linea in enumerate(lineas, 1):
        base, tipo, cuota = (a_decimal(linea.get(c)) for c in ("base", "tipo", "cuota"))
        if base is None or tipo is None or cuota is None:
            avisos.append(f"Línea de IVA {n}: falta la base, el tipo o la cuota.")
            continue
        esperada = (base * tipo / 100).quantize(Decimal("0.01"))
        if abs(esperada - cuota) > TOLERANCIA:
            avisos.append(f"Línea de IVA {n}: el {tipo}% de {formato_importe(base)} es {formato_importe(esperada)}, no {formato_importe(cuota)}.")

    total = a_decimal(datos.get("total"))
    if total is None:
        avisos.append("Falta el importe total.")
    elif lineas:
        base, cuota = totales(datos)
        retencion = abs(a_decimal(datos.get("retencion")) or Decimal(0))
        esperado = base + cuota - retencion
        if abs(esperado - total) > TOLERANCIA:
            detalle = f"base {formato_importe(base)} + IVA {formato_importe(cuota)}"
            if retencion:
                detalle += f" - retención {formato_importe(retencion)}"
            avisos.append(f"El total no cuadra: {detalle} = {formato_importe(esperado)}, pero la factura dice {formato_importe(total)}.")

    return avisos
