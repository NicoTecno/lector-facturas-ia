# Lector de facturas con IA

Subes un PDF o imagen, entra en una cola, un worker extrae proveedor, importes e IVA,
comprueba que las sumas cuadren y se exporta a CSV.

## Instalación

    py -3.13 -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    copy .env.example .env

## Uso

1. Abre LM Studio y enciende el servidor local (puerto 1234) con un modelo que lea imágenes.
2. `.\.venv\Scripts\python.exe iniciar.py`
3. Entra en http://127.0.0.1:5000

La IA se configura en **Ajustes** (el engranaje): LM Studio, cualquier API compatible con OpenAI
(OpenAI, OpenRouter, Groq, Gemini, Mistral u otra) o Claude. El modelo debe leer imágenes.
Las claves se guardan sin cifrar en `datos/ajustes.json`, excluido de Git. Lo guardado en Ajustes
tiene prioridad sobre `.env`. La app nunca cambia sola de una IA a otra.

Sin ninguna IA puedes ver cómo funciona con **Cargar facturas de ejemplo**.

## Estados

pendiente → procesando → correcta / revisar / error. Al aprobarla una persona: revisada.

## Pruebas

    .\.venv\Scripts\python.exe -m unittest discover tests

## Estructura

- `lector/web.py`: subida, revisión y descarga
- `lector/templates/`, `lector/static/`: interfaz (HTML, CSS y JavaScript)
- `docs/Lector_de_facturas.pdf`: explicación del proyecto con diagramas
- `lector/db.py`: SQLite, que también hace de cola
- `lector/worker.py`: proceso que consume la cola
- `lector/extraccion.py`: LM Studio, APIs compatibles y Claude
- `lector/ajustes.py`: configuración guardada desde la web
- `lector/ejemplos.py`: facturas de demostración
- `lector/validacion.py`: comprobación de importes
- `lector/exportacion.py`: CSV
