"""Configuración: se lee de variables de entorno y del archivo .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ / ".env")

DATOS = Path(os.getenv("DATOS_DIR") or RAIZ / "datos")
SUBIDAS = DATOS / "subidas"
BASE_DATOS = DATOS / "facturas.db"

PROVEEDOR = os.getenv("PROVEEDOR_IA", "lmstudio")
if PROVEEDOR not in ("lmstudio", "openai", "claude"):
    PROVEEDOR = "lmstudio"

LMSTUDIO_URL = os.getenv("LMSTUDIO_URL", "http://localhost:1234").rstrip("/")
LMSTUDIO_MODELO = os.getenv("LMSTUDIO_MODELO", "")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLAUDE_MODELO = os.getenv("CLAUDE_MODELO", "claude-opus-5-6")

MAX_INTENTOS = 3
MAX_PAGINAS = 5
