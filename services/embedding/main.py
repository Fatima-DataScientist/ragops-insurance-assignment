
import os
import json
import uuid
from datetime import datetime, timezone
import time
import socket
import logging
from contextlib import asynccontextmanager
from threading import BoundedSemaphore, Lock
from typing import Literal

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field
from fastembed import TextEmbedding
from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST
)


MODEL_NAME = "nomic-ai/nomic-embed-text-v1.5-Q"

MODEL_THREADS = int(os.getenv("MODEL_THREADS", "2"))

# One model instance performs inference serially. Bound waiting requests so a
# traffic spike gets a prompt, observable overload response instead of causing
# multi-minute queues and downstream timeouts.
MAX_QUEUED_REQUESTS = int(os.getenv("EMBEDDING_MAX_QUEUED_REQUESTS", "8"))

VECTOR_SIZE = 768

INSTANCE_ID = socket.gethostname()

model = None

model_lock = Lock()

request_slots = BoundedSemaphore(MAX_QUEUED_REQUESTS)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | embedding | %(message)s"
)

logger = logging.getLogger(__name__)


# Prometheus metrics
REQUEST_COUNT = Counter(
    "embedding_requests_total",
    "Total embedding requests",
    ["status"]
)

EMBEDDING_LATENCY = Histogram(
    "embedding_duration_seconds",
    "Embedding request duration in seconds"
)

TEXT_COUNT = Counter(
    "embedding_texts_total",
    "Total texts successfully embedded"
)


@asynccontextmanager
async def lifespan(app: FastAPI):

    global model

    logger.info(f"Loading model: {MODEL_NAME}")

    model = TextEmbedding(
        model_name=MODEL_NAME,
        threads=MODEL_THREADS
    )

    logger.info("Embedding model loaded successfully")

    yield

    model = None


app = FastAPI(
    title="Insurance RAG Embedding Service",
    version="1.0.0",
    lifespan=lifespan
)


class EmbeddingRequest(BaseModel):

    texts: list[str] = Field(
        min_length=1,
        max_length=16
    )

    input_type: Literal["document", "query"] = "document"
    request_id: str | None = None


@app.get("/")
def root():

    return {
        "service": "embedding",
        "model": MODEL_NAME,
        "instance_id": INSTANCE_ID
    }


@app.get("/health")
def health():

    if model is None:
        raise HTTPException(
            status_code=503,
            detail="Model is not ready"
        )

    return {
        "status": "healthy",
        "service": "embedding",
        "model": MODEL_NAME,
        "dimensions": VECTOR_SIZE,
        "instance_id": INSTANCE_ID
    }


@app.post("/embed")
def generate_embeddings(request: EmbeddingRequest):

    if model is None:

        REQUEST_COUNT.labels(status="error").inc()

        raise HTTPException(
            status_code=503,
            detail="Embedding model is unavailable"
        )

    if any(
        not text.strip() or len(text) > 16000
        for text in request.texts
    ):

        REQUEST_COUNT.labels(status="invalid").inc()

        raise HTTPException(
            status_code=422,
            detail="Invalid or excessively long text"
        )

    request_id = request.request_id or str(uuid.uuid4())
    start_time = time.perf_counter()

    if not request_slots.acquire(blocking=False):
        REQUEST_COUNT.labels(status="overloaded").inc()
        logger.warning(json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(), service="embedding", instance_id=INSTANCE_ID, request_id=request_id, event="embedding_overloaded", max_queued_requests=MAX_QUEUED_REQUESTS)))
        raise HTTPException(
            status_code=429,
            detail="Embedding capacity is saturated; retry with backoff"
        )

    try:

        prefix = (
            "search_query: "
            if request.input_type == "query"
            else "search_document: "
        )

        prepared_texts = [
            prefix + text
            for text in request.texts
        ]

        # Limit concurrent inference on each replica
        with model_lock:

            embeddings = [
                vector.tolist()
                for vector in model.embed(
                    prepared_texts,
                    batch_size=2
                )
            ]

        elapsed = time.perf_counter() - start_time

        REQUEST_COUNT.labels(status="success").inc()

        TEXT_COUNT.inc(len(embeddings))

        logger.info(json.dumps(dict(timestamp=datetime.now(timezone.utc).isoformat(), service="embedding", instance_id=INSTANCE_ID, request_id=request_id, event="embedding_completed", texts=len(embeddings), seconds=elapsed)))

        return {
            "model": MODEL_NAME,
            "dimensions": VECTOR_SIZE,
            "count": len(embeddings),
            "embeddings": embeddings,
            "processing_time_seconds": round(elapsed, 4),
            "instance_id": INSTANCE_ID
        }

    except Exception:

        REQUEST_COUNT.labels(status="error").inc()

        logger.exception("Embedding generation failed")

        raise HTTPException(
            status_code=500,
            detail="Embedding generation failed"
        )

    finally:

        request_slots.release()

        EMBEDDING_LATENCY.observe(
            time.perf_counter() - start_time
        )


@app.get("/metrics")
def metrics():

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )
