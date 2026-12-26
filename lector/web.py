"""Interfaz web: subir, ver el estado, revisar y exportar."""
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from flask import (Flask, Response, abort, redirect, render_template, request,
                   send_from_directory, url_for)

from . import ajustes, config, db
from .ejemplos import cargar_demo
from .exportacion import generar_csv
from .extraccion import TIPOS, ErrorExtraccion, probar
from .validacion import (TOLERANCIA, a_decimal, diferencia, formato_importe,
                         validar)

app = Flask(__name__)
# Cómo se agrupa cada estado en los contadores de la portada.
GRUPOS = {"pendiente": "cola", "procesando": "cola", "revisar": "revisar",
          "correcta": "listas", "revisada": "listas", "error": "error"}
app.add_template_filter(formato_importe, "importe")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]


@app.before_request
def rechazar_origen_ajeno():
    """Otra web abierta en tu navegador no debe poder enviar formularios aquí."""
    origen = request.headers.get("Origin")
    if request.method == "POST" and origen and urlsplit(origen).netloc != request.host:
        abort(403)


@app.context_processor
def comunes():
    opciones = ajustes.cargar()
    return {"proveedores": ajustes.nombres(opciones), "proveedor_defecto": opciones["proveedor"]}


def _proveedor_elegido():
    elegido = request.form.get("proveedor_ia") or ajustes.cargar()["proveedor"]
    if elegido not in ajustes.PROVEEDORES:
        abort(400)
    return elegido


def _factura(id_):
    return db.obtener(id_) or abort(404)


@app.get("/")
def inicio():
    facturas = db.listar()
    cuentas = dict.fromkeys(["cola", "revisar", "listas", "error"], 0)
    for f in facturas:
        cuentas[GRUPOS[f["estado"]]] += 1
    cuentas["todas"] = len(facturas)
    # Por cuánto descuadra cada factura que está por revisar.
    diferencias = {}
    for f in facturas:
        d = diferencia(f["datos"]) if f["estado"] == "revisar" else None
        if d is not None and abs(d) > TOLERANCIA:
            diferencias[f["id"]] = d
    return render_template("inicio.html", facturas=facturas, en_curso=cuentas["cola"] > 0,
                           cuentas=cuentas, grupos=GRUPOS, diferencias=diferencias,
                           rechazados=request.args.get("rechazados"))


@app.post("/subir")
def subir():
    proveedor = _proveedor_elegido()
    rechazados = []
    for archivo in request.files.getlist("archivos"):
        if not archivo.filename:
            continue
        extension = Path(archivo.filename).suffix.lower()
        if extension not in TIPOS:
            rechazados.append(archivo.filename)
            continue
        nombre_interno = uuid.uuid4().hex + extension
        config.SUBIDAS.mkdir(parents=True, exist_ok=True)
        archivo.save(config.SUBIDAS / nombre_interno)
        db.encolar(Path(archivo.filename).name, nombre_interno, proveedor)
    return redirect(url_for("inicio", rechazados=", ".join(rechazados) or None))


@app.get("/factura/<int:id_>")
def ver(id_):
    f = _factura(id_)
    return render_template("factura.html", f=f, es_pdf=f["archivo"].endswith(".pdf"))


@app.post("/factura/<int:id_>/guardar")
def guardar(id_):
    f = _factura(id_)
    if f["estado"] in ("pendiente", "procesando"):
        abort(409)
    datos = {c: request.form.get(c, "").strip() or None
             for c in ("proveedor", "nif", "numero", "fecha", "moneda")}
    for c in ("retencion", "total"):
        numero = a_decimal(request.form.get(c))
        datos[c] = None if numero is None else float(numero)
    datos["lineas_iva"] = []
    for fila in zip(*(request.form.getlist(c) for c in ("base", "tipo", "cuota"))):
        if any(v.strip() for v in fila):
            numeros = [a_decimal(v) for v in fila]
            datos["lineas_iva"].append({c: None if n is None else float(n)
                                        for c, n in zip(("base", "tipo", "cuota"), numeros)})
    avisos = validar(datos)
    # "Aprobar igualmente": una persona confirma que la factura es así.
    aprobada = not avisos or "forzar" in request.form
    db.guardar(id_, "revisada" if aprobada else "revisar", datos, avisos)
    return redirect(url_for("inicio") if aprobada else url_for("ver", id_=id_))


@app.post("/factura/<int:id_>/releer")
def releer(id_):
    _factura(id_)
    db.reencolar(id_, _proveedor_elegido())
    return redirect(url_for("inicio"))


@app.get("/factura/<int:id_>/archivo")
def archivo(id_):
    return send_from_directory(config.SUBIDAS, _factura(id_)["archivo"])


@app.get("/exportar.csv")
def exportar():
    return Response(generar_csv(db.listar()), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=facturas.csv"})


def _pagina_ajustes(mensaje=None, error=None, modelos=(), probado=None):
    opciones = ajustes.cargar()
    # Las claves no se envían nunca a la página: solo si existen.
    hay_clave = {"openai": bool(opciones.pop("openai_clave")),
                 "claude": bool(ajustes.clave_claude(opciones))}
    opciones.pop("claude_clave")
    return render_template("ajustes.html", a=opciones, hay_clave=hay_clave, mensaje=mensaje,
                           error=error, modelos=modelos, probado=probado,
                           servicios=ajustes.SERVICIOS)


@app.get("/ajustes")
def ver_ajustes():
    return _pagina_ajustes("Ajustes guardados." if "guardado" in request.args else None)


@app.post("/ajustes")
def guardar_ajustes():
    borrar = [c for c in ("openai_clave", "claude_clave") if f"borrar_{c}" in request.form]
    try:
        ajustes.guardar(request.form.to_dict(), borrar)
    except ValueError as e:
        return _pagina_ajustes(error=str(e)), 400
    proveedor = request.form.get("probar")
    if proveedor not in ajustes.PROVEEDORES:
        return redirect(url_for("ver_ajustes", guardado=1))
    try:
        mensaje, modelos = probar(proveedor)
    except ErrorExtraccion as e:
        return _pagina_ajustes(error=str(e), probado=proveedor)
    return _pagina_ajustes(mensaje, modelos=modelos, probado=proveedor)


@app.post("/demo")
def demo():
    cargar_demo()
    return redirect(url_for("inicio"))
