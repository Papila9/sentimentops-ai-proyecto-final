FROM python:3.13.3-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    MLFLOW_TRACKING_URI=sqlite:////app/model/mlflow.db \
    MODEL_NAME=sentimentops-logistic-regression \
    MODEL_VERSION=2 \
    MODEL_RUN_ID=0dd4f73e72af417f8ad6f853ede58265

WORKDIR /app
COPY requirements.lock ./requirements.lock
RUN pip install --no-cache-dir --requirement requirements.lock
COPY pyproject.toml README.md ./
COPY src ./src

RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=3)"
CMD ["uvicorn", "sentimentops.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
