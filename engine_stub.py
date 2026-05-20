# engine_stub.py
"""
Motor stub: respuesta simulada, sin Ollama.

Mismo contrato que engine_gemma.py:
  predict(text: str) -> str

Permite probar la arquitectura completa (cliente → API → motor)
sin necesidad de que Ollama esté corriendo.
"""

from engine_gemma import EngineError  # contrato compartido de excepciones


def predict(text: str) -> str:
    """
    Devuelve una respuesta fija basada en el texto recibido.
    Útil para tests de integración end-to-end sin IA real.

    Raises
    ------
    EngineError
        (nunca en la implementación actual, pero el contrato lo permite)
    """
    preview = text[:60] + ("…" if len(text) > 60 else "")
    return (
        f"[stub] Echo de tu mensaje: «{preview}»\n"
        "Esta respuesta la genera el motor stub, sin IA real.\n"
        "Cambia ENGINE=gemma para usar Gemma vía Ollama."
    )