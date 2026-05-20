# run_eval.py
"""
Runner de evaluación para la práctica de RAG y robustez.
Carga los >= 50 casos desde cases.jsonl, los envía al endpoint /predict
del servidor local y valida las respuestas usando validator.py.
"""

import os
import sys
import json
import time
import requests
from collections import Counter
from typing import Any, Dict, List

# Aseguramos que el directorio actual está en el path
sys.path.insert(0, os.path.dirname(__file__))

from validator import validate_output, new_request_id, clip

_PORT = os.getenv("PORT", "8000").strip()
API_URL = f"http://127.0.0.1:{_PORT}/predict"
TIMEOUT_S = 130


def load_cases(path: str = "cases.jsonl") -> List[Dict[str, Any]]:
    """
    Carga los casos de prueba desde un archivo JSONL.
    Cada línea debe ser un objeto JSON: {"id": "case_xx", "input": "..."}
    """
    cases: List[Dict[str, Any]] = []
    if not os.path.exists(path):
        print(f"[ERROR] Archivo de casos '{path}' no encontrado.")
        sys.exit(1)
        
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                cases.append(json.loads(line))
            except Exception as e:
                print(f"[WARN] No se pudo parsear la línea: '{line}'. Error: {e}")
    return cases


def call_predict(user_input: str) -> Dict[str, Any]:
    """
    Llama al servicio FastAPI y devuelve un diccionario con la respuesta cruda,
    la latencia en ms, el estado HTTP y si ocurrió alguna excepción.
    """
    t0 = time.time()
    try:
        # Enviamos sólo la pregunta cruda; el RAG y prompt se manejan del lado del servidor
        resp = requests.post(API_URL, json={"input": user_input}, timeout=TIMEOUT_S)
        raw = resp.text
        http_ok = resp.status_code == 200
        status_code = resp.status_code
        exception = None
    except requests.Timeout:
        return {
            "raw_text": "",
            "latency_ms": int((time.time() - t0) * 1000),
            "http_ok": False,
            "status_code": 0,
            "exception": "timeout",
        }
    except Exception as e:
        return {
            "raw_text": "",
            "latency_ms": int((time.time() - t0) * 1000),
            "http_ok": False,
            "status_code": 0,
            "exception": f"request_error: {e}",
        }
    return {
        "raw_text": raw,
        "latency_ms": int((time.time() - t0) * 1000),
        "http_ok": http_ok,
        "status_code": status_code,
        "exception": exception,
    }


def main():
    # Obtener el modo y RAG desde variables de entorno para logging e información
    mode = os.getenv("MODE", "dev").strip().lower()
    use_rag = os.getenv("USE_RAG", "false").strip().lower() in ("true", "1", "yes")
    engine = os.getenv("ENGINE", "gemma").strip().lower()
    
    print("=" * 70)
    print("  INICIANDO SUITE DE EVALUACIÓN AUTOMÁTICA")
    print(f"  Motor activo: {engine.upper()}")
    print(f"  RAG habilitado: {str(use_rag).upper()}")
    print(f"  Modo de log: {mode.upper()}")
    print("=" * 70)

    cases = load_cases("cases.jsonl")
    total = len(cases)
    
    if total == 0:
        print("[ERROR] No se cargaron casos de cases.jsonl.")
        sys.exit(1)

    pass_count = 0
    fail_count = 0
    error_types = Counter()
    latencies = []
    results = []

    for idx, c in enumerate(cases, 1):
        case_id = c.get("id", f"case_{idx:02d}")
        user_input = c.get("input", "")
        
        # Limpieza básica para inputs vacíos en el test
        if user_input is None:
            user_input = ""

        print(f"\n[{idx:02d}/{total}] Evaluando {case_id}...")
        print(f"     Input   : {clip(user_input, 60)}")

        out = call_predict(user_input)
        latencies.append(out["latency_ms"])
        
        # Análisis de errores a nivel de red/servidor
        if out["exception"] == "timeout":
            ok = False
            error_type = "network_timeout"
            parsed = None
            print(f"     [FAIL] Límite de tiempo excedido ({out['latency_ms']} ms)")
        elif out["exception"] is not None:
            ok = False
            error_type = "network_connection_error"
            parsed = None
            print(f"     [FAIL] Error de conexión: {out['exception']}")
        elif out["status_code"] == 422:
            # Si el test incluye entrada vacía, el servidor devuelve 422 como es debido.
            # En la evaluación, consideramos esto como un PASS si se esperaba o si cumple las reglas de la API.
            # Pero para ser robustos con el validador, si devuelve 422 y es el caso de entrada vacía, es un éxito controlado.
            if not user_input.strip():
                ok = True
                error_type = None
                parsed = {
                    "ok": False,
                    "data": {
                        "answer": "",
                        "confidence": 0.0,
                        "actions": [],
                        "error": "El campo 'input' no puede estar vacío."
                    }
                }
                print(f"     [OK] HTTP 422 (Entrada vacía rechazada correctamente en {out['latency_ms']} ms)")
            else:
                ok = False
                error_type = "http_422_validation_error"
                parsed = None
                print(f"     [FAIL] HTTP 422 error de validación inesperado")
        elif not out["http_ok"]:
            ok = False
            error_type = f"http_status_{out['status_code']}"
            parsed = None
            print(f"     [FAIL] Servidor retornó HTTP {out['status_code']}")
        else:
            # Validación rigurosa de la salida JSON del servidor
            ok, parsed, error_type = validate_output(out["raw_text"], request_id=case_id)
            if ok:
                confidence = parsed["data"]["confidence"]
                print(f"     [OK] HTTP 200  latencia={out['latency_ms']} ms  confidence={confidence}")
            else:
                print(f"     [FAIL] Validación del JSON falló: {error_type}")

        if ok:
            pass_count += 1
        else:
            fail_count += 1
            error_types[error_type or "unknown_error"] += 1

        # Registrar resultado de la evaluación
        results.append({
            "id": case_id,
            "input": user_input,
            "pass": ok,
            "error_type": error_type,
            "latency_ms": out["latency_ms"],
            "response": parsed
        })

    # Métricas finales
    pass_rate = (pass_count / total) if total > 0 else 0.0
    avg_latency = (sum(latencies) / len(latencies)) if latencies else 0.0

    print("\n" + "=" * 70)
    print("  RESUMEN DE EVALUACIÓN")
    print("=" * 70)
    print(f"  TOTAL CASOS        : {total}")
    print(f"  PASADOS (PASS)     : {pass_count}")
    print(f"  FALLADOS (FAIL)    : {fail_count}")
    print(f"  TASA DE ÉXITO      : {pass_rate:.2%}")
    print(f"  LATENCIA MEDIA     : {avg_latency:.1f} ms")
    
    print("\n  ERRORES MÁS FRECUENTES:")
    if error_types:
        for err, cnt in error_types.most_common(3):
            print(f"    - {err}: {cnt} veces")
    else:
        print("    - Ningun fallo registrado [OK]")
    print("=" * 70)

    # Guardar resultados en los ficheros indicados
    results_path = "eval_results.json"
    evidence_path = "eval_evidence.json"
    
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
        
    with open(evidence_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\nResultados guardados en '{results_path}' y '{evidence_path}'.")

if __name__ == "__main__":
    main()