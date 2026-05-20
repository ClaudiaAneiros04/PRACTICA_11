# PRACTICA_11 a partir de la 10 de Celia: Mini-Plataforma RAG + Robustez y Evaluación Estricta

Este repositorio ha sido mejorado e implementado para constituir una **mini-plataforma de inferencia robusta** con soporte para **RAG mínimo**, **validación estricta de esquemas JSON**, **bucle de auto-reparación** y una **suite de evaluación automatizada** sobre 50 casos de prueba.

Cumple rigurosamente el **contrato congelado** del endpoint `/predict` de forma externa, aplicando adaptadores y validadores internos para asegurar cero tracebacks y respuestas controladas ante fallos de seguridad o formato.

---

## Guía Rápida de Inicio (Arranque en Frío ≤ 2 Minutos)

Sigue estos sencillos pasos para reproducir la ejecución completa del sistema desde cero:

### 1. Preparar el Entorno

- **Librerías de Python**:
  Instala las dependencias necesarias en tu terminal de PowerShell:
  ```powershell
  pip install fastapi uvicorn requests gradio
  ```

- **Ollama y Modelos (Opcional, solo si usas el modo real Gemma)**:
  1. Descarga e instala [Ollama](https://ollama.com).
  2. Asegúrate de que el servicio esté corriendo (`ollama serve`).
  3. Descarga los modelos recomendados en tu terminal:
     ```powershell
     ollama pull gemma3:1b
     ollama pull gemma2:2b
     ```

### 2. Generar el Índice RAG (Compilación)
Compila los 10 documentos de referencia ubicados en `docs/` en un índice estructurado de similitud:
```powershell
python rag/build_index.py
```
*Salida esperada:* `¡Índice RAG guardado correctamente con 24 trozos en rag/index.json!`

### 3. Lanzar el Servidor en Local (Backend)

#### Opción A: Modo Stub (Offline, recomendado para pruebas instantáneas sin IA)
Arranca el servidor en modo simulado para validar la suite y el RAG en milisegundos:
```powershell
$env:ENGINE="stub"; uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

#### Opción B: Gemma 3 (1B) - El más rápido
Asegúrese de tener `ollama serve` corriendo y ejecute:
```powershell
$env:ENGINE="gemma"; $env:MODEL_NAME="gemma3:1b"; uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

#### Opción C: Gemma 2 (2B) - Mayor calidad
Asegúrese de tener `ollama serve` corriendo y ejecute:
```powershell
$env:ENGINE="gemma"; $env:MODEL_NAME="gemma2:2b"; uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

### 4. Lanzar el Cliente Gráfico (Frontend)
En una nueva terminal, arranca el cliente de Gradio para interactuar visualmente con el backend:
```powershell
python app.py
```
Accede a la interfaz en tu navegador en: `http://127.0.0.1:7860`

### 5. Lanzar la Suite de Evaluación Automática (50 Casos)
Con el servidor ejecutándose, abre otra terminal y lanza la evaluación para medir la robustez del sistema:

#### Opción A: Evaluación rápida offline (Con motor Stub)

- **Ejecución SIN RAG (Baseline)**:
  ```powershell
  $env:USE_RAG="false"; $env:ENGINE="stub"; python run_eval.py
  ```

- **Ejecución CON RAG (Mejorado con Contexto)**:
  ```powershell
  $env:USE_RAG="true"; $env:ENGINE="stub"; python run_eval.py
  ```

#### Opción B: Evaluación real IA (Con motor Gemma)

- **Ejecución SIN RAG (Baseline)**:
  ```powershell
  $env:USE_RAG="false"; $env:ENGINE="gemma"; python run_eval.py
  ```

- **Ejecución CON RAG (Mejorado con Contexto)**:
  ```powershell
  $env:USE_RAG="true"; $env:ENGINE="gemma"; python run_eval.py
  ```

---

## Detalles de la Arquitectura de la Plataforma

### 1. Sistema RAG Mínimo (`rag/`)
- **Documentación (`docs/`)**: 10 documentos con el conocimiento específico (pasos de error 500, descripción de endpoints, despliegue local, passwords de seguridad, etc.).
- **Chunker (`rag/retrieve.py`)**: Segmentador basado en oraciones (sentence segmenter) que divide los documentos en fragmentos semánticos coherentes.
- **Indexador y Recuperador (`rag/build_index.py` & `rag/retrieve.py`)**: Implementa un motor de búsqueda por similitud de coseno **TF-IDF en Python puro** sin dependencias externas pesadas. Garantiza una búsqueda ultrarrápida (k=1) del contexto preciso y es totalmente reproducible.

### 2. Robustez y Contrato Congelado (`server.py` & `validator.py`)
El endpoint `POST /predict` cumple siempre con el esquema JSON estándar:
```json
{
  "ok": true,
  "data": {
    "answer": "string",
    "confidence": 0.95,
    "actions": ["string"],
    "error": null
  }
}
```
- **Filtros de Entrada**: Rechaza strings vacíos con error HTTP 422 de forma controlada.
- **Validador de Esquema**: Analiza claves, tipos de datos (confidence como float en rango `[0,1]`, actions como list de strings, answer como string, error como string o null) y coherencia semántica (`ok=true` exige `error=null`).
- **Autoreparación en Caliente (Self-Repair Loop)**: Si el LLM genera una salida deformada o con prosa extra, el servidor captura el fallo y reenvía el texto al modelo usando un prompt reparador para corregirlo sobre la marcha antes de responder al cliente. Si aún así falla, devuelve una estructura JSON estructurada con `ok: false` y el detalle del error en vez de lanzar excepciones 500.
- **Seguridad**: Captura intentos de inyección de prompt e imposibilidad de acceso a contraseñas, devolviendo de forma controlada un JSON seguro con `ok: false`.

### 3. Archivos de Entregables Incluidos
- [errors.md](file:///c:/Users/PC/Desktop/PRACTICA_9-master/errors.md): Registro tabular detallado de **10 fallos clave** detectados (de parseo, tipos, inyecciones de seguridad, etc.), con su input, descripción y corrección.
- [evidence_table.md](file:///c:/Users/PC/Desktop/PRACTICA_9-master/evidence_table.md): Tabla comparativa exhaustiva que contrasta los **10 inputs obligatorios** de la práctica en sus ejecuciones con y sin RAG, demostrando la incorporación exitosa del contexto local y la latencia en ms.
- [cases.jsonl](file:///c:/Users/PC/Desktop/PRACTICA_9-master/cases.jsonl): Base de datos en formato JSONL con **50 casos reales** (los 10 obligatorios y 40 adicionales) para la prueba automatizada del runner.
- [run_eval.py](file:///c:/Users/PC/Desktop/PRACTICA_9-master/run_eval.py): Runner que automatiza el envío de los 50 casos al servidor y recopila el pass_rate, la latencia media y el Counter de errores.
