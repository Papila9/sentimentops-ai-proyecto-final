# Fase 4: API y contenerización

## Arquitectura

FastAPI recibe solicitudes Pydantic y delega en `ModelService`. Este servicio configura MLflow, valida la versión 2 y el alias `approved`, comprueba el Run ID académico y carga una sola vez el modelo PyFunc con su pipeline TF-IDF + Regresión Logística.

La API no registra textos. Los logs estructurados contienen timestamp UTC, request ID, endpoint, código HTTP, latencia y versión del modelo.

## Contrato

- `GET /health`: proceso disponible; no implica modelo listo.
- `GET /ready`: `200` solo si el modelo fue cargado; `503` si no está disponible.
- `GET /model/info`: metadatos agregados de versión, Run ID, alias, firma y hash local del artefacto.
- `POST /predict`: `{ "text": "..." }`.
- `POST /predict/batch`: `{ "texts": ["...", "..."] }`.

Los límites actuales son 5,000 caracteres por texto y 32 textos por lote. Los textos vacíos, espacios en blanco, campos desconocidos y lotes vacíos son rechazados con `422`. La salida contiene etiqueta, probabilidad estimada de la clase predicha, versión e identificador de solicitud. Esta probabilidad no se presenta como calibrada.

## Ejecución local

```powershell
.\.venv\Scripts\python.exe -m uvicorn sentimentops.api.app:app --host 127.0.0.1 --port 8000
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/ready
```

La configuración por defecto usa `sqlite:///mlflow.db`, modelo `sentimentops-logistic-regression`, versión `2` y el Run ID `0dd4f73e72af417f8ad6f853ede58265`.

## Trazabilidad del modelo

- Modelo desplegado: `sentimentops-logistic-regression`, versión `2`, alias `approved`.
- Run ID: `0dd4f73e72af417f8ad6f853ede58265`.
- SHA-256 del dataset académico registrado en Fase 2: `ea94b23f41892b290dec3330bb8cf9cb6b8bc669eaae5f3a84c40f7b0de8f15e`.
- SHA-256 observado del directorio de artefactos cargado: `5b2ef6c8c58c888d850636d52dcd5663d2fd53974237335beaf7477a9c4b7ae3`.
- Código de esta entrega: commit `1828af95e566f075a744371b3b3f2bfd6e0dd6a6`.
- Dependencias: [`requirements.lock`](../requirements.lock), con Python 3.13.3 validado localmente y en CI.

## Docker

La imagen usa `python:3.13.3-slim`, coherente con el entorno validado y con el workflow. Ejecuta como usuario no root. `compose.yaml` publica solamente `127.0.0.1:8000` y monta el directorio del modelo como solo lectura.

```powershell
$env:SENTIMENTOPS_MODEL_DIR = "C:\ruta\autorizada\al\runtime"
docker compose build
docker compose up
```

En esta ejecución el daemon Docker no está disponible, por lo que construcción, healthcheck, tamaño de imagen y consumo de recursos permanecen pendientes.

## Pruebas y rendimiento

Las pruebas de integración generan un modelo sintético en un directorio y SQLite temporales. No utilizan el registro académico. El script `scripts/benchmark_api.py` mide solicitudes HTTP reales con textos sintéticos, calentamiento, concurrencia, p50/p95/p99, throughput, errores y disponibilidad. Los objetivos iniciales son p95 <= 200 ms, disponibilidad >= 99% y 5xx <= 1%; no son resultados garantizados.

## Limitaciones y seguridad

El registro local SQLite y el directorio de artefactos son almacenamiento académico local. No deben exponerse públicamente ni incluirse en imágenes. El hash calculado por la API identifica el contenido local del directorio cargado; debe fijarse mediante `MODEL_ARTIFACT_SHA256` para una política de integridad estricta en un entorno controlado.

## Capturas manuales pendientes

Cuando el servicio esté disponible, capturar manualmente Swagger (`/docs`), `/health`, `/ready`, `/model/info` y una respuesta sintética de `/predict`. No capturar textos reales, rutas personales, bases SQLite ni credenciales.
