# client.py
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import requests

API_URL = "http://127.0.0.1:8000/predict"  # misma URL que usa app.py

# El contrato de entrada: campo "input" con el texto del usuario
payload = {"input": "Dime 3 capitales europeas"}

# ── Petición ──────────────────────────────────────────────────────────────────
# timeout=60 s: margen amplio para cuando el modelo real (Gemma en CPU)
# tarde varios segundos en generar la respuesta.
r = requests.post(API_URL, json=payload, timeout=60)

# ── Respuesta ─────────────────────────────────────────────────────────────────
print("status:  ", r.status_code)        # 200 = OK, 422 = error de validación
print("json:    ", r.json())             # respuesta completa (output + meta)
print("output:  ", r.json()["output"])   # solo el texto generado
print("latencia:", r.json()["meta"]["latency_ms"], "ms")
print("motor:   ", r.json()["meta"]["provider"])