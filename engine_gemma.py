# engine_gemma.py
"""
Motor de inferencia: Gemma vía Ollama.

Contrato público
----------------
  predict(text: str) -> str
      Devuelve el texto generado por el modelo.
      Lanza EngineError si el motor no está disponible o falla.
"""

import requests
import os

# ── Configuración ────────────────────────────────────────────────────────────

OLLAMA_URL  = "http://127.0.0.1:11434/api/generate"
# Se puede cambiar el modelo con la variable de entorno MODEL_NAME
MODEL_NAME  = os.getenv("MODEL_NAME", "gemma2:2b").strip()
TIMEOUT_S   = 120            # segundos; CPU puede ser lenta


# ── Excepción propia ─────────────────────────────────────────────────────────

class EngineError(Exception):
    """El motor de inferencia no pudo completar la solicitud."""


# ── Función pública ──────────────────────────────────────────────────────────

def predict(text: str) -> str:
    """
    Envía *text* a Ollama y retorna la respuesta generada por Gemma.

    Raises
    ------
    EngineError
        Si Ollama no está disponible, tarda demasiado, o devuelve un error.
    """
    payload = {
        "model":  MODEL_NAME,
        "prompt": text,
        "stream": False,        # respuesta completa en un solo JSON
    }

    try:
        r = requests.post(OLLAMA_URL, json=payload, timeout=TIMEOUT_S)
        r.raise_for_status()
        return r.json()["response"].strip()

    except requests.exceptions.ConnectionError:
        raise EngineError(
            "Ollama no está disponible en 127.0.0.1:11434. "
            "Ejecuta 'ollama serve' en otra terminal."
        )
    except requests.exceptions.Timeout:
        raise EngineError(
            f"Ollama tardó más de {TIMEOUT_S} s en responder."
        )
    except Exception as exc:
        raise EngineError(f"Error inesperado al llamar a Ollama: {exc}") from exc