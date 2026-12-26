"""Base de datos SQLite. La tabla `facturas` hace también de cola."""
import json
import sqlite3
from contextlib import contextmanager

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS facturas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre      TEXT NOT NULL,
    archivo     TEXT NOT NULL,
    proveedor_ia TEXT NOT NULL,
    estado      TEXT NOT NULL DEFAULT 'pendiente',
    intentos    INTEGER NOT NULL DEFAULT 0,
    datos       TEXT,
    avisos      TEXT,
    creada      TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
)
"""


@contextmanager
def conectar():
    config.SUBIDAS.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.BASE_DATOS, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.execute(ESQUEMA)
        with con:
            yield con
    finally:
        con.close()


def _a_dict(fila):
    if fila is None:
        return None
    f = dict(fila)
    f["datos"] = json.loads(f["datos"]) if f["datos"] else {}
    f["avisos"] = json.loads(f["avisos"]) if f["avisos"] else []
    return f


def encolar(nombre, archivo, proveedor_ia):
    with conectar() as con:
        cur = con.execute(
            "INSERT INTO facturas (nombre, archivo, proveedor_ia) VALUES (?, ?, ?)",
            (nombre, archivo, proveedor_ia),
        )
        return cur.lastrowid


def insertar_leida(nombre, archivo, proveedor_ia, estado, datos, avisos):
    """Inserta una factura ya leída (demo): nunca pasa por la cola."""
    with conectar() as con:
        con.execute(
            "INSERT INTO facturas (nombre, archivo, proveedor_ia, estado, datos, avisos) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (nombre, archivo, proveedor_ia, estado, json.dumps(datos, ensure_ascii=False),
             json.dumps(avisos, ensure_ascii=False)),
        )


def tomar_siguiente():
    """Marca la factura pendiente más antigua como 'procesando' y la devuelve."""
    with conectar() as con:
        fila = con.execute(
            "UPDATE facturas SET estado = 'procesando', intentos = intentos + 1 "
            "WHERE id = (SELECT id FROM facturas WHERE estado = 'pendiente' ORDER BY id LIMIT 1) "
            "RETURNING *"
        ).fetchone()
        return _a_dict(fila)


def guardar(id_, estado, datos=None, avisos=None):
    with conectar() as con:
        con.execute(
            "UPDATE facturas SET estado = ?, datos = ?, avisos = ? WHERE id = ?",
            (estado, json.dumps(datos, ensure_ascii=False) if datos else None,
             json.dumps(avisos or [], ensure_ascii=False), id_),
        )


def reencolar(id_, proveedor_ia):
    with conectar() as con:
        con.execute(
            "UPDATE facturas SET estado = 'pendiente', intentos = 0, proveedor_ia = ?, "
            "datos = NULL, avisos = NULL WHERE id = ? AND estado != 'procesando'",
            (proveedor_ia, id_),
        )


def recuperar_interrumpidas():
    """Si el worker se cerró a mitad de una factura, vuelve a la cola."""
    with conectar() as con:
        con.execute("UPDATE facturas SET estado = 'pendiente' WHERE estado = 'procesando'")


def obtener(id_):
    with conectar() as con:
        return _a_dict(con.execute("SELECT * FROM facturas WHERE id = ?", (id_,)).fetchone())


def listar():
    with conectar() as con:
        return [_a_dict(f) for f in con.execute("SELECT * FROM facturas ORDER BY id DESC")]
