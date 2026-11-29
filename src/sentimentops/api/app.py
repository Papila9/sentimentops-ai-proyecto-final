"""HTTP application for sentiment inference."""

from __future__ import annotations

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

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        model_service.load()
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
        response = await call_next(request)
        latency_ms = (time.perf_counter() - started) * 1_000
        response.headers["X-Request-ID"] = request_id
        LOGGER.info(
            json.dumps(
                {
                    "timestamp_utc": __import__("datetime").datetime.now(__import__("datetime").UTC).isoformat(),
                    "request_id": request_id,
                    "endpoint": request.url.path,
                    "status_code": response.status_code,
                    "latency_ms": round(latency_ms, 3),
                    "model_version": model_service.model_info.get("version"),
                }
            )
        )
        return response

    def model_error() -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "model is not ready"})

    def response_for(text: str, request_id: str) -> PredictionResponse:
        result = model_service.predict_one(text)
        return PredictionResponse(**result, model_version=model_service.settings.model_version, request_id=request_id)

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
        if len(payload.text) > model_service.settings.max_text_length:
            raise HTTPException(status_code=422, detail="text exceeds configured maximum length")
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        return response_for(payload.text.strip(), request_id)

    @app.post("/predict/batch", response_model=BatchPredictionResponse, tags=["inference"])
    async def predict_batch(payload: BatchPredictionRequest, request: Request) -> Any:
        if not model_service.ready:
            return model_error()
        if any(len(text) > model_service.settings.max_text_length for text in payload.texts):
            raise HTTPException(status_code=422, detail="text exceeds configured maximum length")
        request_id = request.headers.get("X-Request-ID", str(uuid4()))
        texts = [text.strip() for text in payload.texts]
        return BatchPredictionResponse(
            predictions=[response_for(text, request_id) for text in texts],
            model_version=model_service.settings.model_version,
            request_id=request_id,
        )

    return app


app = create_app()
