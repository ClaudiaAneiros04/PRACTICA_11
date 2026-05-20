# app.py
"""
Cliente Gradio para el endpoint /predict de PRACTICA_9.
Muestra la respuesta del motor (answer) y los metadatos (confidence, actions, error).
Maneja errores de red, timeouts y respuestas de error de forma visual y clara.
"""

import os
import gradio as gr
import requests

API_URL  = "http://127.0.0.1:8000/predict"
TIMEOUT  = 130  # segundos


# ── Lógica de llamada ─────────────────────────────────────────────────────────

def call_api(text: str) -> tuple[str, str]:
    """
    Envía *text* al endpoint /predict y retorna (respuesta, metadatos).
    Nunca lanza excepción: los errores se devuelven como texto legible.
    """
    # Validación client-side
    if not text or not text.strip():
        return "[WARN] Escribe algo antes de enviar.", ""

    try:
        r = requests.post(API_URL, json={"input": text}, timeout=TIMEOUT)

        # ── Respuesta exitosa (Cumple el esquema común) ─────────────────────
        if r.status_code == 200:
            res = r.json()
            ok = res.get("ok", False)
            data = res.get("data", {})
            
            answer = data.get("answer", "")
            confidence = data.get("confidence", 0.0)
            actions = data.get("actions", [])
            error = data.get("error", None)

            # Estructurar respuesta visual
            if not ok:
                txt_out = f"[FAIL] El sistema devolvió un error:\n→ {error or 'Error desconocido'}"
            else:
                txt_out = answer

            # Detallar metadatos
            meta_str = (
                f"Estado: {'OK' if ok else 'FALLIDO'}\n"
                f"Confianza: {confidence:.2f}\n"
                f"Acciones Sugeridas: {', '.join(actions) if actions else 'Ninguna'}"
            )
            if error:
                meta_str += f"\nDetalle Error: {error}"
                
            return txt_out, meta_str

        # ── Error de validación del servidor (422) ──────────────────────────
        elif r.status_code == 422:
            detail = r.json().get("detail", [])
            if isinstance(detail, list):
                msgs = " | ".join(e.get("msg", str(e)) for e in detail)
            else:
                msgs = str(detail)
            return f"[WARN] Datos inválidos (HTTP 422): {msgs}", ""

        # ── Cualquier otro código de error HTTP ──────────────────────────────
        else:
            return f"[ERROR] Error HTTP {r.status_code}: {r.text[:300]}", ""

    except requests.exceptions.ConnectionError:
        return (
            "[ERROR] No se puede conectar al servidor.\n"
            "¿Está uvicorn corriendo en el puerto 8000?\n"
            "→ Ejecuta: $env:ENGINE=\"stub\"; uvicorn server:app --host 127.0.0.1 --port 8000 --reload"
        ), ""

    except requests.exceptions.Timeout:
        return (
            f"[TIMEOUT] El servidor tardó más de {TIMEOUT} s.\n"
            "El modelo puede estar cargándose en la primera llamada. Inténtalo de nuevo."
        ), ""

    except Exception as exc:
        return f"[ERROR] Error inesperado en el cliente: {exc}", ""


# ── Interfaz Gradio ───────────────────────────────────────────────────────────

with gr.Blocks(title="PRACTICA_9 – Cliente /predict") as demo:

    gr.Markdown("## Cliente de Inferencia con RAG y Validación")
    gr.Markdown(
        "Esta interfaz interactúa directamente con el endpoint robusto `/predict` "
        "que devuelve la estructura JSON unificada."
    )
    
    with gr.Row():
        with gr.Column(scale=1):
            txt_in = gr.Textbox(
                label="Consulta (input)",
                placeholder="Escribe tu pregunta para el modelo o RAG aquí...",
                lines=5,
            )
            btn_send = gr.Button("Enviar Consulta", variant="primary")

        with gr.Column(scale=1):
            txt_out = gr.Textbox(
                label="Respuesta del Modelo (answer)",
                lines=5,
                interactive=False,
            )
            txt_meta = gr.Textbox(
                label="Metadatos del Contrato Común",
                lines=4,
                interactive=False,
            )

    # Envío con botón o con submit en el cuadro de texto
    btn_send.click(fn=call_api, inputs=txt_in, outputs=[txt_out, txt_meta])
    txt_in.submit(fn=call_api, inputs=txt_in, outputs=[txt_out, txt_meta])


if __name__ == "__main__":
    demo.launch()
