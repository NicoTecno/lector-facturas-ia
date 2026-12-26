"""Ajustes que se cambian desde la web. Se guardan en datos/ajustes.json, sin cifrar."""
import json
from urllib.parse import urlsplit

from . import config

PROVEEDORES = ("lmstudio", "openai", "claude")

# Servicios con API compatible con la de OpenAI.
SERVICIOS = {
    "OpenAI": "https://api.openai.com/v1",
    "OpenRouter": "https://openrouter.ai/api/v1",
    "Groq": "https://api.groq.com/openai/v1",
    "Google Gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "Mistral": "https://api.mistral.ai/v1",
}


def _por_defecto():
    return {
        "proveedor": config.PROVEEDOR,
        "lmstudio_url": config.LMSTUDIO_URL,
        "lmstudio_modelo": config.LMSTUDIO_MODELO,
        "openai_url": "",
        "openai_modelo": "",
        "openai_clave": "",
        "claude_modelo": config.CLAUDE_MODELO,
        "claude_clave": "",
    }


def _ruta():
    return config.DATOS / "ajustes.json"


def cargar():
    """Valores por defecto (.env) con lo guardado desde la web por encima."""
    ajustes = _por_defecto()
    try:
        guardado = json.loads(_ruta().read_text(encoding="utf-8"))
        ajustes.update({k: v for k, v in guardado.items() if k in ajustes and isinstance(v, str)})
    except (OSError, ValueError, AttributeError):
        pass  # todavía no hay archivo, o está dañado
    return ajustes


def url_valida(url):
    """http solo para este equipo o la red local: fuera de ahí la clave viajaría sin cifrar."""
    partes = urlsplit(url)
    host = partes.hostname or ""
    if partes.scheme == "https":
        return bool(host)
    local = host in ("localhost", "127.0.0.1", "::1") or host.startswith(("192.168.", "10."))
    return partes.scheme == "http" and local


def guardar(nuevos, borrar=()):
    """Guarda los cambios. Una clave vacía significa «no cambiar»."""
    actuales = cargar()
    cambios = {k: v.strip() for k, v in nuevos.items() if k in actuales}
    for campo in ("lmstudio_url", "openai_url"):
        url = cambios.get(campo, "").rstrip("/")
        if url and not url_valida(url):
            raise ValueError("La dirección debe empezar por https:// (http solo en tu equipo o red local).")
        if campo in cambios:
            cambios[campo] = url
    # La clave pertenece a una dirección: si cambia la dirección, no se envía a la nueva.
    if "openai_url" in cambios and cambios["openai_url"] != actuales["openai_url"]:
        actuales["openai_clave"] = ""
    for campo in ("openai_clave", "claude_clave"):
        if not cambios.get(campo):
            cambios.pop(campo, None)
        if campo in borrar:
            cambios[campo] = ""
    if cambios.get("proveedor") not in (None, *PROVEEDORES):
        raise ValueError("Proveedor desconocido.")
    actuales.update(cambios)
    config.DATOS.mkdir(parents=True, exist_ok=True)
    _ruta().write_text(json.dumps(actuales, ensure_ascii=False, indent=2), encoding="utf-8")


def clave_claude(ajustes):
    return ajustes["claude_clave"] or config.ANTHROPIC_API_KEY


def nombre_openai(ajustes):
    url = ajustes["openai_url"]
    return next((n for n, u in SERVICIOS.items() if u == url), "Otra API")


def nombres(ajustes):
    return {"lmstudio": "LM Studio (local, gratis)",
            "openai": f"{nombre_openai(ajustes)} (con tu clave)",
            "claude": "Claude (de pago)"}
