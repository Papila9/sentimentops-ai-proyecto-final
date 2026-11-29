"""HTTP application for sentiment inference."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from contextlib import asynccontextmanager
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from sentimentops.api.model_service import ModelService
from sentimentops.monitoring.metrics import METRICS
from sentimentops.monitoring.runtime import DriftMonitor

LOGGER = logging.getLogger("sentimentops.api")


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=5_000)

    @field_validator("text")
    @classmethod
    def non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value


class BatchPredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    texts: list[str] = Field(min_length=1, max_length=32)

    @field_validator("texts")
    @classmethod
    def non_blank_texts(cls, values: list[str]) -> list[str]:
        if any(not value.strip() for value in values):
            raise ValueError("texts must not contain blank values")
        if any(len(value) > 5_000 for value in values):
            raise ValueError("text exceeds the maximum length")
        return values


class PredictionResponse(BaseModel):
    predicted_label: str
    predicted_probability: float = Field(ge=0, le=1)
    model_version: str
    request_id: str


class BatchPredictionResponse(BaseModel):
    predictions: list[PredictionResponse]
    model_version: str
    request_id: str


def create_app(service: ModelService | None = None) -> FastAPI:
    model_service = service or ModelService()
    drift_monitor = DriftMonitor(model_service.settings.drift_monitor_enabled)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        model_service.load()
        METRICS.set_gauge("sentimentops_model_ready", float(model_service.ready))
        yield

    app = FastAPI(
        title="SentimentOps AI Inference API",
        version="0.1.0",
        description="Inference using the immutable approved MLflow model version.",
        lifespan=lifespan,
    )
    app.state.model_service = model_service

    @app.middleware("http")
    async def request_logging(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        started = time.perf_counter()
        response = None
        status_code = 500
        try:
            if model_service.settings.experimental_failures_enabled and model_service.settings.experimental_latency_ms:
                await asyncio.sleep(model_service.settings.experimental_latency_ms / 1_000)
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as error:
            LOGGER.error(json.dumps({"event": "request_error", "request_id": request_id, "error_type": type(error).__name__}))
            raise
        finally:
            latency_seconds = time.perf_counter() - started
            latency_ms = latency_seconds * 1_000
            METRICS.inc("sentimentops_http_requests_total", {"method": request.method, "endpoint": request.url.path, "status": str(status_code)})
            METRICS.observe("sentimentops_http_request_duration_seconds", latency_seconds, {"method": request.method, "endpoint": request.url.path})
            if status_code >= 500:
                METRICS.inc("sentimentops_http_errors_total", {"method": request.method, "endpoint": request.url.path, "status": str(status_code)})
            if response is not None:
                response.headers["X-Request-ID"] = request_id
            LOGGER.info(
                json.dumps(
                    {
                        "timestamp_utc": __import__("datetime").datetime.now(__import__("datetime").UTC).isoformat(),
                        "event": "http_request",
                        "request_id": request_id,
                        "endpoint": request.url.path,
                        "status_code": status_code,
                        "latency_ms": round(latency_ms, 3),
                        "model_version": model_service.model_info.get("version"),
                        "artifact_sha256": model_service.model_info.get("artifact_sha256"),
                    }
                )
            )

    def model_error() -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "model is not ready"})

    def response_for(text: str, request_id: str) -> PredictionResponse:
        started = time.perf_counter()
        result = model_service.predict_one(text)
        METRICS.observe("sentimentops_inference_duration_seconds", time.perf_counter() - started, {"endpoint": "/predict"})
        METRICS.inc("sentimentops_predictions_total", {"label": str(result["predicted_label"])})
        drift_monitor.observe(text, float(result["predicted_probability"]))
        return PredictionResponse(**result, model_version=model_service.settings.model_version, request_id=request_id)

    def batch_response_for(texts: list[str], request_id: str) -> list[PredictionResponse]:
        started = time.perf_counter()
        results = model_service.predict_many(texts)
        METRICS.observe("sentimentops_inference_duration_seconds", time.perf_counter() - started, {"endpoint": "/predict/batch"})
        responses = []
        for text, result in zip(texts, results, strict=True):
            METRICS.inc("sentimentops_predictions_total", {"label": str(result["predicted_label"])})
            drift_monitor.observe(text, float(result["predicted_probability"]))
            responses.append(PredictionResponse(**result, model_version=model_service.settings.model_version, request_id=request_id))
        return responses

    def experimental_failure() -> None:
        if model_service.settings.experimental_failures_enabled and model_service.settings.experimental_error_mode == "http_500":
            raise HTTPException(status_code=500, detail="controlled observability failure")

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Any:
        from fastapi.responses import PlainTextResponse

        return PlainTextResponse(METRICS.render(), media_type="text/plain; version=0.0.4")

    @app.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["system"])
    async def ready() -> Any:
        if not model_service.ready:
            return model_error()
        return {"status": "ready", "model_version": model_service.settings.model_version}

    @app.get("/model/info", tags=["system"])
    async def model_info() -> Any:
        if not model_service.ready:
            return model_error()
        return model_service.model_info

    @app.post("/predict", response_model=PredictionResponse, tags=["inference"])
    async def predict(payload: PredictionRequest, request: Request) -> Any:
        if not model_service.ready:
            return model_error()
        experimental_failure()
        if len(payload.text) > model_service.settings.max_text_length:
            raise HTTPException(status_code=422, detail="text exceeds configured maximum length")
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        return response_for(payload.text.strip(), request_id)

    @app.post("/predict/batch", response_model=BatchPredictionResponse, tags=["inference"])
    async def predict_batch(payload: BatchPredictionRequest, request: Request) -> Any:
        if not model_service.ready:
            return model_error()
        experimental_failure()
        if any(len(text) > model_service.settings.max_text_length for text in payload.texts):
            raise HTTPException(status_code=422, detail="text exceeds configured maximum length")
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        texts = [text.strip() for text in payload.texts]
        return BatchPredictionResponse(
            predictions=batch_response_for(texts, request_id),
            model_version=model_service.settings.model_version,
            request_id=request_id,
        )

    return app


app = create_app()
