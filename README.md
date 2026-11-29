# SentimentOps AI

## Cierre Fase 6

La validación final [46280342624](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46280342624) aprobó las 44 pruebas, promtool, Kustomize, la construcción, smoke test y publicación de la imagen instrumentada `sha256:e6557ef76b28ab8257ad67fa0eec6d41d1701720b1fc5c6009373a7ba19e61f2`. Kind y Argo CD se iniciaron, pero la Application de observabilidad no alcanzó Healthy en 180 segundos; A–C fueron omitidos y D solo restauró la API. No se realizarán más ejecuciones en esta fase.

## Fase 6F: resultado final de validación remota

La última ejecución autorizada [46278433195](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46278433195) aprobó las 44 pruebas, cobertura, Kustomize e importaciones. `promtool` falló porque la configuración temporal apuntó a `/workspace/rules.yaml`, aunque el archivo montado está en `/workspace/gitops/observability/rules.yaml`. No se construyó imagen ni se ejecutaron los escenarios; no habrá más reintentos en esta fase.

## Fase 6E: resultado del reintento remoto

El reintento autorizado [46277207386](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46277207386) corrigió la importación de `scripts` y aprobó las 44 pruebas, pero falló en `promtool` porque la imagen Prometheus usa `prometheus` como entrypoint y recibió `promtool` como argumento. No se construyó imagen ni se ejecutaron los escenarios; no se realizarán más reintentos.

## Fase 6D: validación remota

La única ejecución integral autorizada fue el run [46275997686](https://github.com/Papila9/sentimentops-ai-proyecto-final/actions/runs/46275997686). Falló en la recolección de pruebas en Ubuntu porque `tests/contract/test_pipeline_contract.py` no pudo importar `scripts`; no se construyó ni publicó imagen y los escenarios de observabilidad no comenzaron. No se ejecutaron reintentos.

Pipeline académico reproducible para clasificación de sentimientos con prevención explícita de data leakage y registro real de modelos en MLflow.

## Alcance de la Fase 2

Esta fase implementa validación y preparación de datos, partición agrupada, TF-IDF con Regresión Logística y Random Forest, DummyClassifier de referencia, métricas, prueba de McNemar y MLflow Model Registry local. No implementa todavía CI/CD, FastAPI, Docker, Kubernetes, Argo CD, Prometheus ni Grafana.

El CSV original se mantiene fuera de este repositorio. El pipeline recibe su ruta mediante `--source`.

## Reproducción en Windows

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts\run_pipeline.py --source ..\datos\datos_ini\Tweets.csv
```

El pipeline escribe reportes en `reports/generated/` y usa `mlflow.db` y `mlartifacts/` localmente. Estos artefactos están ignorados por Git porque pueden contener modelos y datos derivados.

## Servicio FastAPI de Fase 4

La API carga únicamente la versión explícita `2` del modelo aprobado desde un registro MLflow local. No incluye el modelo ni el dataset en el repositorio.

```powershell
.\.venv\Scripts\python.exe -m uvicorn sentimentops.api.app:app --host 127.0.0.1 --port 8000
```

Endpoints: `/health`, `/ready`, `/model/info`, `/predict` y `/predict/batch`. Swagger está disponible en `/docs` cuando el servicio está ejecutándose.

Para Docker se requiere montar un directorio local autorizado que contenga `mlflow.db` y `mlartifacts/` como solo lectura. Consulte [`docs/phase4_api_container.md`](docs/phase4_api_container.md). La imagen no contiene datos ni modelos académicos.

La validación real de contenerización se ejecuta bajo demanda en GitHub Actions mediante [`container-validation.yml`](.github/workflows/container-validation.yml), usando exclusivamente un modelo sintético y reportes agregados. Consulte [`docs/phase4b_container_validation.md`](docs/phase4b_container_validation.md).

## Procedencia

El diseño reutiliza componentes de:

- `actividad5-mlops-clasificacion-sentimiento`, commit verificable en el diagnóstico de Fase 1.
- `actividad8-observabilidad-mlops`, commit `3a485f7` en la copia local inspeccionada.

El dataset es Twitter US Airline Sentiment, documentado como procedente de Kaggle/Crowdflower/Figure Eight y con licencia declarada CC BY-NC-SA 4.0. No existe checksum oficial del editor en los repositorios revisados.

## Preparación de Fase 5: GitOps

La arquitectura de despliegue continuo está preparada, pero no ejecutada: los manifiestos Kustomize están en [`gitops/`](gitops/), la Application de Argo CD en [`gitops/argocd/application-demo.yaml`](gitops/argocd/application-demo.yaml) y los workflows son manuales. Consulte [`docs/phase5_gitops.md`](docs/phase5_gitops.md). No se ha publicado una imagen GHCR ni se ha instalado un clúster local.
La Fase 5B conserva la activación manual y prepara un flujo encadenado de calidad, smoke test, publicación GHCR, digest, reconciliación Argo CD y validación HTTP. El modelo sintético se genera durante el build de la release y se reutiliza en los Pods; el modelo académico nunca se incluye en la imagen.

## Fase 6: monitorización y auditoría

La API expone `GET /metrics` en formato Prometheus con contadores, histogramas de latencia, predicciones por clase, tiempo de inferencia y readiness del modelo. La instrumentación no registra textos ni datos personales. Las funciones reproducibles de SLO, error budget, drift JSD/KS y alertas están en [`src/sentimentops/monitoring/`](src/sentimentops/monitoring/).

Las configuraciones declarativas de Prometheus y Grafana están en [`gitops/observability/`](gitops/observability/), con servicios internos `ClusterIP`, versiones de imagen fijadas y dashboard versionado. La implementación local no construye imágenes ni instala Kubernetes; la validación del stack queda pendiente de una ejecución remota autorizada. Consulte [`docs/phase6_monitoring.md`](docs/phase6_monitoring.md) y [`docs/phase6_architecture.md`](docs/phase6_architecture.md).
