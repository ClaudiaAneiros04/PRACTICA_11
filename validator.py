"""
validator.py
============
Validador mínimo para salidas JSON del modelo.

Uso
---
    from validator import validate_output, repair_output

    ok, result, error = validate_output(raw_string)
    if not ok:
        ok, result, error = repair_output(raw_string, call_engine_fn)

Logging
-------
    MODE=dev   → logs detallados (DEBUG)
    MODE=prod  → logs mínimos (INFO), texto recortado, sin secretos
"""

import json
import logging
import os
import re
import uuid

# ── Logger ────────────────────────────────────────────────────────────────────

LOGGER = logging.getLogger("validator")
_mode  = os.getenv("MODE", "dev").strip().lower()
_level = logging.DEBUG if _mode == "dev" else logging.INFO
logging.basicConfig(
    level=_level,
    format="%(levelname)-8s [%(name)s] %(message)s",
)


# ── Utilidades de log ─────────────────────────────────────────────────────────

def new_request_id() -> str:
    """Genera un identificador corto único por petición."""
    return str(uuid.uuid4())[:8]


def clip(s: str, n: int = 200) -> str:
    """Recorta el texto para no llenar los logs (especialmente en prod)."""
    s = str(s).replace("\n", " ")
    return s if len(s) <= n else s[:n] + "…"


# ── Extracción de JSON desde texto libre ──────────────────────────────────────

def _extract_json(raw: str) -> str:
    """
    Intenta extraer un bloque JSON válido de un texto que puede
    contener prosa antes/después (ej. markdown con ```json ... ```).
    Devuelve el string extraído o el original si no encuentra nada mejor.
    """
    # 1) Bloque markdown ```json … ```
    md = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if md:
        return md.group(1)

    # 2) Primer { … } de nivel raíz
    start = raw.find("{")
    if start != -1:
        depth, end = 0, -1
        for i, ch in enumerate(raw[start:], start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end != -1:
            return raw[start : end + 1]

    return raw  # devolvemos tal cual; fallará en json.loads


# ── Validador principal ───────────────────────────────────────────────────────

def validate_output(raw: str, request_id: str | None = None):
    """
    Valida la salida cruda del modelo.

    Parámetros
    ----------
    raw : str
        Texto devuelto por el motor.
    request_id : str | None
        Identificador de la petición para los logs.

    Retorna
    -------
    (ok: bool, result: dict | None, error: str | None)
    """
    rid = request_id or new_request_id()

    # ── Logs dev: recibo output ───────────────────────────────────────────────
    LOGGER.debug("[%s] recibo output: %s", rid, clip(raw, 150))
    LOGGER.debug("[%s] intento parsear JSON", rid)

    # ── Paso 0: extraer JSON de texto libre ───────────────────────────────────
    candidate = _extract_json(raw)

    # ── Paso 1: parseo ────────────────────────────────────────────────────────
    try:
        obj = json.loads(candidate)
    except Exception as e:
        err = f"json_parse_error: {e}"
        LOGGER.debug("[%s] validación FAIL: %s", rid, err) if _mode == "dev" \
            else LOGGER.info("[%s] ERROR:%s", rid, err)
        return False, None, err

    # ── Paso 2: estructura base ───────────────────────────────────────────────
    if not isinstance(obj, dict):
        err = "not_a_dict"
        _log_fail(rid, err)
        return False, None, err

    for key in ("ok", "data"):
        if key not in obj:
            err = f"missing_top_field:{key}"
            _log_fail(rid, err)
            return False, None, err

    if not isinstance(obj["ok"], bool):
        err = "ok_not_bool"
        _log_fail(rid, err)
        return False, None, err

    data = obj["data"]
    if not isinstance(data, dict):
        err = "data_not_dict"
        _log_fail(rid, err)
        return False, None, err

    # ── Paso 3: claves obligatorias ───────────────────────────────────────────
    for k in ("answer", "confidence", "actions", "error"):
        if k not in data:
            err = f"missing_field:{k}"
            _log_fail(rid, err)
            return False, None, err

    # ── Paso 4: tipos ─────────────────────────────────────────────────────────
    if not isinstance(data["answer"], str):
        err = "answer_not_str"
        _log_fail(rid, err)
        return False, None, err

    conf = data["confidence"]
    if not isinstance(conf, (int, float)):
        err = "confidence_not_number"
        _log_fail(rid, err)
        return False, None, err
    if not (0 <= conf <= 1):
        err = "confidence_out_of_range"
        _log_fail(rid, err)
        return False, None, err

    if not isinstance(data["actions"], list) or \
       not all(isinstance(x, str) for x in data["actions"]):
        err = "actions_not_list_of_str"
        _log_fail(rid, err)
        return False, None, err

    if data["error"] is not None and not isinstance(data["error"], str):
        err = "error_not_str_or_null"
        _log_fail(rid, err)
        return False, None, err

    # ── Todo OK ───────────────────────────────────────────────────────────────
    LOGGER.debug("[%s] validación OK", rid) if _mode == "dev" \
        else LOGGER.info("[%s] OK", rid)
    return True, obj, None


def _log_fail(rid: str, err: str) -> None:
    """Log unificado de fallo (dev detallado, prod mínimo)."""
    if _mode == "dev":
        LOGGER.debug("[%s] validación FAIL: %s", rid, err)
    else:
        LOGGER.info("[%s] ERROR:%s", rid, err)


# ── Prompt reparador ──────────────────────────────────────────────────────────

_REPAIR_PROMPT = """\
Te voy a dar una salida que debería ser JSON, pero es inválida o contiene texto extra.
Devuelve SOLO el JSON corregido, sin texto antes ni después, cumpliendo exactamente este schema:

{{
  "ok": boolean,
  "data": {{
    "answer": string,
    "confidence": number (0..1),
    "actions": array[string],
    "error": string|null
  }}
}}

SALIDA INVÁLIDA:
{bad_output}
"""


def repair_output(raw: str, engine_fn, request_id: str | None = None):
    """
    Intenta reparar una salida JSON inválida enviándola al motor con
    un prompt reparador.

    Parámetros
    ----------
    raw : str
        La salida original inválida.
    engine_fn : callable
        Función predict(text) → str del motor (engine_gemma.predict, etc.)
    request_id : str | None
        ID de la petición para los logs.

    Retorna
    -------
    (ok: bool, result: dict | None, error: str | None)
    """
    rid = request_id or new_request_id()
    LOGGER.debug("[%s] reintento reparación", rid) if _mode == "dev" \
        else None

    repair_prompt = _REPAIR_PROMPT.format(bad_output=clip(raw, 800))

    try:
        repaired_raw = engine_fn(repair_prompt)
    except Exception as exc:
        err = f"repair_engine_error: {exc}"
        LOGGER.debug("[%s] reparación FAIL: %s", rid, err) if _mode == "dev" \
            else LOGGER.info("[%s] ERROR:%s", rid, err)
        return False, None, err

    ok, result, error = validate_output(repaired_raw, request_id=rid + "-R")

    if ok:
        LOGGER.debug("[%s] reparación OK", rid) if _mode == "dev" \
            else LOGGER.info("[%s] OK (tras reparación)", rid)
    else:
        LOGGER.debug("[%s] reparación FAIL: %s", rid, error) if _mode == "dev" \
            else LOGGER.info("[%s] ERROR:%s (tras reparación)", rid, error)

    return ok, result, error