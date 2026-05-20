# Schema JSON

## Estructura objetivo

```json
{
  "ok": true,
  "data": {
    "answer": "string",
    "confidence": 0.0,
    "actions": ["string"],
    "error": null
  }
}
```

## Campos y tipos

| Campo             | Tipo            | Obligatorio | Descripción                                      |
|-------------------|-----------------|-------------|--------------------------------------------------|
| `ok`              | `boolean`       | SI          | `true` si la respuesta es válida                 |
| `data`            | `object`        | SI          | Contenedor de la respuesta                       |
| `data.answer`     | `string`        | SI          | Texto de la respuesta (puede ser `""`)           |
| `data.confidence` | `number` (0..1) | SI          | Confianza del modelo entre 0.0 y 1.0             |
| `data.actions`    | `array[string]` | SI          | Lista de acciones (puede estar vacía `[]`)       |
| `data.error`      | `string\|null`  | SI          | `null` si ok, descripción del problema si no ok  |

## Reglas semánticas

- `ok = true` → `error` debe ser `null`
- `ok = false` → `answer = ""`, `confidence = 0`, `actions = []`, `error = "motivo"`
- `confidence` siempre entre 0.0 y 1.0 (inclusive)
- `actions` siempre presente aunque sea lista vacía

## Ejemplo válido — respuesta correcta

```json
{
  "ok": true,
  "data": {
    "answer": "Las tres capitales europeas más pobladas son Londres, Berlín y Madrid.",
    "confidence": 0.95,
    "actions": ["consultar_wikipedia", "verificar_datos"],
    "error": null
  }
}
```

## Ejemplo válido — respuesta de error

```json
{
  "ok": false,
  "data": {
    "answer": "",
    "confidence": 0,
    "actions": [],
    "error": "No puedo proporcionar información sensible como contraseñas."
  }
}
```
