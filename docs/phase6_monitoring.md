# Fase 6 — Monitorización, observabilidad y auditoría

## Estado y alcance

Esta fase añade instrumentación local y manifiestos declarativos para una demostración
temporal en Kind. No se publican imágenes, no se ejecutan workflows remotos y no se
modifica el modelo académico aprobado de la Fase 5 (`sha256:17a99efc...5866532`).

La referencia histórica de GitOps permanece documentada en
[`docs/phase5_gitops.md`](phase5_gitops.md). Los resultados operativos de esta fase
deben mantenerse separados de las métricas académicas de Twitter US Airline Sentiment.

## Diagnóstico de reutilización

La actividad `actividad8-observabilidad-mlops`, commit `31b71ce`, contiene patrones
reutilizables de SLI/SLO, presupuestos de error, JSD/KS para drift, logs JSON, alertas,
runbooks y simulaciones controladas. Se revisaron sus limitaciones documentadas:
las simulaciones no son incidentes reales, el drift no prueba pérdida de accuracy y
los SLO no son compromisos productivos. Actividades 9 y 10 se consideran fuentes de
patrones y no se copian al repositorio final sin adaptación.

## Métricas de la API

`GET /metrics` expone formato Prometheus 0.0.4 con etiquetas acotadas:

- `sentimentops_http_requests_total{method,endpoint,status}`.
- `sentimentops_http_request_duration_seconds` como histograma.
- `sentimentops_http_errors_total{method,endpoint,status}` solo para 5xx.
- `sentimentops_predictions_total{label}`.
- `sentimentops_inference_duration_seconds`.
- `sentimentops_model_ready`.

Los códigos 422 se contabilizan como solicitudes, pero no como errores 5xx. No se
registran textos, request IDs como etiquetas, usuarios ni credenciales. La tasa de
solicitudes y los percentiles se calculan en Prometheus con `rate` e
`histogram_quantile`; no se emiten valores constantes.

## SLI, SLO y error budget

Para una ventana observada con `N` solicitudes:

- Latencia: `p95(latencias HTTP)` ≤ 200 ms.
- Disponibilidad experimental: `count(status 200–499) / N` ≥ 0.99.
- Error 5xx: `count(status 500–599) / N` ≤ 0.01.
- Error budget de disponibilidad: `1 - disponibilidad observada`.

La disponibilidad es experimental y depende de la ventana, carga, hardware y tamaño
de muestra; no representa disponibilidad mensual contractual. El módulo
[`src/sentimentops/monitoring/slo.py`](../src/sentimentops/monitoring/slo.py) calcula
los indicadores únicamente a partir de muestras observadas.

## Drift de texto

[`src/sentimentops/monitoring/drift.py`](../src/sentimentops/monitoring/drift.py)
compara ventanas sintéticas mediante:

- JSD sobre bins de longitud de texto.
- KS sobre longitudes.
- JSD sobre distribución de etiquetas predichas, cuando está disponible.
- JSD sobre bins de confianza, cuando está disponible.

El mínimo predeterminado es 30 observaciones por ventana; JSD > 0.1 o KS > 0.2
dispara una detección. Los umbrales son iniciales y deben calibrarse con datos
operativos autorizados. Un drift detectado no demuestra pérdida de precisión: para
accuracy o F1 se requieren etiquetas reales y un protocolo independiente.

## Prometheus y Grafana

[`gitops/observability/`](../gitops/observability/) contiene configuración de
Prometheus, reglas, Grafana, datasource y dashboard versionado. Las imágenes están
fijadas (`prom/prometheus:v2.55.1` y `grafana/grafana:12.4.16-ubuntu`). Los servicios son
`ClusterIP`; no se exponen públicamente. El dashboard muestra throughput, p95,
errores 5xx, predicciones por clase y readiness. No muestra CPU/memoria porque no se
ha instalado un recolector real de recursos.

## Auditoría y respuesta

Los logs HTTP son JSON con timestamp UTC, request ID, endpoint, código, latencia,
versión del modelo y hash del artefacto. Las alertas declarativas cubren p95, 5xx y
modelo no preparado. Los runbooks de [`docs/runbooks/`](runbooks/) indican acciones
de diagnóstico y rollback; no promueven modelos automáticamente.

## Validación local ejecutable

```powershell
& 'C:/Users/pqm95/AppData/Local/Programs/Python/Python313/python.exe' -m pytest --cov=src/sentimentops
& 'C:/Users/pqm95/AppData/Local/Programs/Python/Python313/python.exe' -m compileall -q src tests scripts
ruff check .
& 'C:/Users/pqm95/AppData/Local/Programs/Python/Python313/python.exe' -m pip check
```

La validación de Prometheus/Grafana queda pendiente de un runner remoto por la
restricción de almacenamiento local. No se deben construir imágenes en este equipo.

## Presupuesto futuro

## Resultado final de validación integral

El run [46280342624](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46280342624), commit `68dbf5b`, aprobó calidad, 44 pruebas, cobertura, Kustomize y `promtool`. Construyó, probó y publicó la imagen privada con digest `sha256:e6557ef76b28ab8257ad67fa0eec6d41d1701720b1fc5c6009373a7ba19e61f2`. Kind, Argo CD y la API se iniciaron, pero `sentimentops-observability` no alcanzó `Healthy` en 180 segundos. A–C fueron omitidos por el fallo de bootstrap; D restauró health/readiness, aunque la recolección de evidencias falló porque el directorio no se creó después del fallo. El clúster fue eliminado por la limpieza del runner.

## Incidente final Fase 6F

El run [46278433195](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46278433195), commit `63e9b0e`, confirmó que `/bin/promtool` es el entrypoint correcto y aprobó las 44 pruebas, cobertura y Kustomize. `promtool check config` falló porque el `sed` generó `/workspace/rules.yaml`, pero el montaje del repositorio deja las reglas en `/workspace/gitops/observability/rules.yaml`. No se construyó ni publicó imagen y no se ejecutaron A–D. No se realizarán más reintentos.

## Incidente Fase 6E

El run [46277207386](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46277207386), commit `1e1642d`, aprobó `PYTHONPATH`, `python -m pytest`, las 44 pruebas, cobertura y renderización Kustomize. Falló al ejecutar `promtool`: `prom/prometheus:v2.55.1` tiene entrypoint `prometheus`, por lo que el comando produjo `unexpected promtool`. La corrección futura debe usar `docker run --entrypoint promtool ...`; no se consumirá otro reintento en esta fase.

## Incidente de validación remota Fase 6D

El run [46275997686](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46275997686), commit `c745b6e`, fue la única ejecución autorizada. `pip check`, Ruff y `compileall` pasaron, pero pytest falló durante la colección en Ubuntu con `ModuleNotFoundError: No module named 'scripts'` en `tests/contract/test_pipeline_contract.py`. Por ello no se construyó imagen, no se publicó GHCR, no se desplegó Kind/Argo CD y no existen resultados remotos de A–D. El fallo y sus logs permanecen en GitHub; no se consumió un reintento.

La demostración remota usa scraping de 5 segundos y alertas de 10–15 segundos para
obtener evidencia dentro del presupuesto. No son ventanas productivas: una operación
real debe usar ventanas sostenidas, por ejemplo scraping de 15 segundos y evaluación
durante varios minutos.

La integración con Argo CD se realiza mediante la Application independiente
[`application-observability.yaml`](../gitops/argocd/application-observability.yaml).
Comparte `sentimentops-demo` con la API, pero mantiene separado el estado del stack.
Grafana requiere el Secret externo `grafana-admin` con la clave `admin-password`;
ninguna contraseña se versiona en Git. El workflow manual
[`observability-e2e.yml`](../.github/workflows/observability-e2e.yml)
prepara validación real con `promtool` en el runner, sin activación automática.

Se recomienda una única ejecución remota de 15–20 minutos: CI, construcción o
reutilización de imagen sintética, Kind temporal, Prometheus/Grafana, prueba normal,
incidente controlado y limpieza. Debe solicitarse autorización antes de commit, push
o activar Actions.
