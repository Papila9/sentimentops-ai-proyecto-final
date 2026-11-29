# SentimentOps AI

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

## Procedencia

El diseño reutiliza componentes de:

- `actividad5-mlops-clasificacion-sentimiento`, commit verificable en el diagnóstico de Fase 1.
- `actividad8-observabilidad-mlops`, commit `3a485f7` en la copia local inspeccionada.

El dataset es Twitter US Airline Sentiment, documentado como procedente de Kaggle/Crowdflower/Figure Eight y con licencia declarada CC BY-NC-SA 4.0. No existe checksum oficial del editor en los repositorios revisados.

