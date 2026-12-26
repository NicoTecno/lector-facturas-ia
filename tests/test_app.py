import io
import json
import os
import tempfile
import unittest
from unittest import mock

os.environ["DATOS_DIR"] = tempfile.mkdtemp()

from lector import ajustes, config, db, extraccion, worker  # noqa: E402
from lector.validacion import a_decimal, diferencia, formato_importe, validar  # noqa: E402
from lector.web import app  # noqa: E402

BUENA = {"proveedor": "Papelería Sol", "nif": "B1", "numero": "F-1", "fecha": "2026-03-01",
         "moneda": "EUR", "lineas_iva": [{"base": 100, "tipo": 21, "cuota": 21}],
         "retencion": 0, "total": 121}


class Validacion(unittest.TestCase):
    def test_cuadra(self):
        self.assertEqual(validar(BUENA), [])

    def test_total_mal(self):
        self.assertIn("no cuadra", validar({**BUENA, "total": 127})[0])

    def test_cuota_mal(self):
        lineas = [{"base": 100, "tipo": 21, "cuota": 27}]
        self.assertTrue(validar({**BUENA, "lineas_iva": lineas, "total": 127}))

    def test_retencion_y_varios_tipos(self):
        lineas = [{"base": 100, "tipo": 21, "cuota": 21}, {"base": 50, "tipo": 10, "cuota": 5}]
        self.assertEqual(validar({**BUENA, "lineas_iva": lineas, "retencion": 15, "total": 161}), [])

    def test_diferencia_y_formato(self):
        self.assertEqual(diferencia({**BUENA, "total": 127}), 6)
        self.assertIsNone(diferencia({**BUENA, "total": None}))
        self.assertEqual(formato_importe(a_decimal("1234.5")), "1.234,50")

    def test_formatos_de_numero(self):
        for texto in ("1.234,50", "1,234.50", "1234,50 €"):
            self.assertEqual(a_decimal(texto), a_decimal("1234.50"))
        self.assertIsNone(a_decimal("abc"))


class Flujo(unittest.TestCase):
    def test_subir_leer_revisar_exportar(self):
        web = app.test_client()
        web.post("/subir", data={"proveedor_ia": "lmstudio",
                                 "archivos": (io.BytesIO(b"x"), "a.png")})
        id_ = db.listar()[0]["id"]

        worker.procesar_siguiente(lambda ruta, ia: {**BUENA, "total": 127, "proveedor": "=1+1"})
        self.assertEqual(db.obtener(id_)["estado"], "revisar")
        self.assertNotIn("F-1", web.get("/exportar.csv").get_data(as_text=True))
        self.assertEqual(web.get("/").status_code, 200)
        self.assertEqual(web.get(f"/factura/{id_}").status_code, 200)

        web.post(f"/factura/{id_}/guardar", data={
            "proveedor": "=1+1", "numero": "F-1", "fecha": "2026-03-01", "moneda": "EUR",
            "base": ["100", ""], "tipo": ["21", ""], "cuota": ["21", ""], "total": "121,00"})
        self.assertEqual(db.obtener(id_)["estado"], "revisada")
        csv = web.get("/exportar.csv").get_data(as_text=True)
        self.assertIn("F-1;'=1+1", csv)
        self.assertIn("121,00", csv)

    def test_reintentos(self):
        worker.time.sleep = lambda s: None
        id_ = db.encolar("b.png", "b.png", "lmstudio")

        def falla(ruta, ia):
            raise RuntimeError("sin conexión")

        while worker.procesar_siguiente(falla):
            pass
        self.assertEqual(db.obtener(id_)["estado"], "error")
        self.assertEqual(db.obtener(id_)["intentos"], 3)

    def test_origen_ajeno(self):
        r = app.test_client().post("/subir", headers={"Origin": "http://otra.web"})
        self.assertEqual(r.status_code, 403)


class Ajustes(unittest.TestCase):
    def setUp(self):
        (config.DATOS / "ajustes.json").unlink(missing_ok=True)

    def test_la_clave_no_vuelve_a_la_pagina(self):
        web = app.test_client()
        web.post("/ajustes", data={"openai_url": ajustes.SERVICIOS["Groq"], "openai_modelo": "m",
                                   "openai_clave": "clave-de-prueba", "proveedor": "openai"})
        self.assertEqual(ajustes.cargar()["openai_clave"], "clave-de-prueba")
        self.assertNotIn("clave-de-prueba", web.get("/ajustes").get_data(as_text=True))
        ajustes.guardar({"openai_clave": ""})  # vacío: se conserva
        self.assertEqual(ajustes.cargar()["openai_clave"], "clave-de-prueba")

    def test_cambiar_de_direccion_olvida_la_clave(self):
        ajustes.guardar({"openai_url": "https://uno.example/v1", "openai_clave": "clave-de-prueba"})
        ajustes.guardar({"openai_url": "https://dos.example/v1"})
        self.assertEqual(ajustes.cargar()["openai_clave"], "")

    def test_http_solo_en_local(self):
        with self.assertRaises(ValueError):
            ajustes.guardar({"openai_url": "http://api.example.com/v1"})
        ajustes.guardar({"openai_url": "http://localhost:11434/v1"})

    def test_api_compatible_sin_esquemas(self):
        ajustes.guardar({"openai_url": "https://uno.example/v1", "openai_modelo": "m",
                         "openai_clave": "clave-de-prueba"})
        no = mock.Mock(status_code=400, ok=False)
        si = mock.Mock(status_code=200, ok=True)
        si.json.return_value = {"choices": [{"message": {
            "content": "```json\n" + json.dumps(BUENA) + "\n```"}}]}
        config.SUBIDAS.mkdir(parents=True, exist_ok=True)
        (config.SUBIDAS / "c.png").write_bytes(b"x")
        with mock.patch("requests.post", side_effect=[no, si]) as post:
            datos = extraccion.extraer(config.SUBIDAS / "c.png", "openai")
        self.assertEqual(datos["total"], 121)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["headers"], {"Authorization": "Bearer clave-de-prueba"})

    def test_demo_sin_ia(self):
        antes = len(db.listar())
        app.test_client().post("/demo")
        nuevas = db.listar()[: len(db.listar()) - antes]
        self.assertEqual(sorted(f["estado"] for f in nuevas), ["correcta", "revisar"])


if __name__ == "__main__":
    unittest.main()
