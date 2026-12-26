"""Arranca el worker (proceso aparte) y la web en http://127.0.0.1:5000"""
import subprocess
import sys

from lector.config import RAIZ
from lector.web import app

if __name__ == "__main__":
    worker = subprocess.Popen([sys.executable, "-m", "lector.worker"], cwd=RAIZ)
    try:
        app.run(host="127.0.0.1", port=5000)
    finally:
        worker.terminate()
