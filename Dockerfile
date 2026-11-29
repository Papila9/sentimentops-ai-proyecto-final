FROM python:3.13.3-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    SENTIMENTOPS_MODEL_DIR=/opt/synthetic-runtime

WORKDIR /app
COPY requirements.lock ./requirements.lock
RUN pip install --no-cache-dir --requirement requirements.lock
COPY pyproject.toml README.md ./
COPY src ./src
COPY scripts/create_synthetic_container_model.py scripts/serve_synthetic_api.py ./scripts/

ARG GIT_COMMIT=unknown
ARG SYNTHETIC_SEED=20261128
ARG MODEL_RELEASE=local
RUN python scripts/create_synthetic_container_model.py \
    --output-dir /opt/synthetic-runtime \
    --seed "${SYNTHETIC_SEED}" \
    --code-commit "${GIT_COMMIT}" \
    --release "${MODEL_RELEASE}"

RUN useradd --create-home --uid 10001 appuser
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=3)"
CMD ["python", "/app/scripts/serve_synthetic_api.py"]
