import os
import json
import time
import uuid
import socket
import logging

from pathlib import Path
from contextlib import asynccontextmanager

import httpx

from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST
)


# ==================================================
# CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parents[2]

load_dotenv(BASE_DIR / ".env")

RETRIEVAL_URL = os.getenv(
    "RETRIEVAL_URL",
    "http://127.0.0.1:8002"
)

GENERATION_URL = os.getenv(
    "GENERATION_URL",
    "http://127.0.0.1:8003"
)

INSTANCE_ID = socket.gethostname()

DEFAULT_COLLECTION = "insurance_512_10"

ALLOWED_COLLECTIONS = {
    "insurance_256_10",
    "insurance_512_10",
    "insurance_1024_10",
    "insurance_512_0",
    "insurance_512_20"
}


# ==================================================
# STRUCTURED LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s"
)

logger = logging.getLogger("gateway")

logging.getLogger("httpx").setLevel(logging.WARNING)


def log_event(event, level="info", **fields):

    record = {
        "timestamp": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime()
        ),
        "service": "gateway",
        "instance_id": INSTANCE_ID,
        "event": event,
        **fields
    }

    getattr(logger, level)(json.dumps(record))


# ==================================================
# PROMETHEUS METRICS
# ==================================================

REQUEST_COUNT = Counter(
    "gateway_requests_total",
    "Total RAG query requests",
    ["status"]
)

REQUEST_DURATION = Histogram(
    "gateway_duration_seconds",
    "End-to-end RAG processing latency",
    buckets=(
        0.1, 0.25, 0.5, 1, 2, 3, 5,
        10, 20, 30, 60, 120, 240
    )
)

SERVICE_DURATION = Histogram(
    "gateway_service_duration_seconds",
    "Downstream service processing latency",
    ["service"],
    buckets=(
        0.1, 0.25, 0.5, 1, 2, 3, 5,
        10, 20, 30, 60, 120, 240
    )
)

ACTIVE_REQUESTS = Gauge(
    "gateway_active_requests",
    "Number of currently active queries"
)

ABSTENTION_COUNT = Counter(
    "gateway_abstentions_total",
    "Number of abstained RAG responses"
)

DEPENDENCY_ERRORS = Counter(
    "gateway_dependency_errors_total",
    "Downstream service failures",
    ["service"]
)


# ==================================================
# HTTP CLIENT LIFECYCLE
# ==================================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    app.state.http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(
            150.0,
            connect=5.0
        ),
        limits=httpx.Limits(
            max_connections=100,
            max_keepalive_connections=20
        )
    )

    yield

    await app.state.http_client.aclose()


# ==================================================
# FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="Insurance RAGOps API Gateway",
    description=(
        "Scalable insurance policy question-answering "
        "system using retrieval-augmented generation."
    ),
    version="1.0.0",
    lifespan=lifespan
)


# ==================================================
# REQUEST SCHEMA
# ==================================================

class QueryRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=2000
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=20
    )

    collection_name: str = DEFAULT_COLLECTION

    use_metadata_filter: bool = True

    include_context: bool = False


# ==================================================
# DOWNSTREAM SERVICE COMMUNICATION
# ==================================================

async def call_service(
    service_name,
    url,
    payload,
    request_id
):

    start = time.perf_counter()

    try:

        response = await app.state.http_client.post(
            url,
            json=payload
        )

        if response.status_code in (400, 404, 422):

            raise HTTPException(
                status_code=response.status_code,
                detail=f"{service_name} rejected the request"
            )

        response.raise_for_status()

        return response.json()

    except HTTPException:

        raise

    except httpx.TimeoutException:

        DEPENDENCY_ERRORS.labels(
            service=service_name
        ).inc()

        log_event(
            "dependency_timeout",
            level="error",
            request_id=request_id,
            dependency=service_name
        )

        raise HTTPException(
            status_code=504,
            detail=f"{service_name} service timed out"
        )

    except (httpx.HTTPError, ValueError) as error:

        DEPENDENCY_ERRORS.labels(
            service=service_name
        ).inc()

        log_event(
            "dependency_failed",
            level="error",
            request_id=request_id,
            dependency=service_name,
            error_type=type(error).__name__
        )

        raise HTTPException(
            status_code=503,
            detail=f"{service_name} service unavailable"
        )

    finally:

        SERVICE_DURATION.labels(
            service=service_name
        ).observe(
            time.perf_counter() - start
        )


# ==================================================
# SERVICE INFORMATION
# ==================================================

@app.get("/")
def root():

    return {
        "service": "gateway",
        "status": "running",
        "system": "Insurance Policy RAGOps",
        "version": "1.0.0",
        "query_endpoint": "/query",
        "documentation": "/docs",
        "instance_id": INSTANCE_ID
    }


# ==================================================
# HEALTH CHECK
# ==================================================

@app.get("/health")
async def health():

    dependencies = {}

    for name, url in {
        "retrieval": RETRIEVAL_URL,
        "generation": GENERATION_URL
    }.items():

        try:

            response = await app.state.http_client.get(
                f"{url}/health",
                timeout=5.0
            )

            dependencies[name] = (
                "healthy"
                if response.status_code == 200
                else "unavailable"
            )

        except httpx.HTTPError:

            dependencies[name] = "unavailable"

    healthy = all(
        status == "healthy"
        for status in dependencies.values()
    )

    result = {
        "status": "healthy" if healthy else "degraded",
        "service": "gateway",
        "dependencies": dependencies,
        "instance_id": INSTANCE_ID
    }

    if not healthy:

        raise HTTPException(
            status_code=503,
            detail=result
        )

    return result


# ==================================================
# PROMETHEUS ENDPOINT
# ==================================================

@app.get("/metrics")
def metrics():

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


# ==================================================
# MAIN RAG QUERY ENDPOINT
# ==================================================

@app.post("/query")
async def query(request: QueryRequest):

    start = time.perf_counter()

    request_id = str(uuid.uuid4())

    ACTIVE_REQUESTS.inc()

    try:

        question = request.question.strip()

        if not question:

            raise HTTPException(
                status_code=422,
                detail="Question cannot be empty"
            )

        if request.collection_name not in ALLOWED_COLLECTIONS:

            raise HTTPException(
                status_code=400,
                detail="Invalid collection name"
            )

        # STEP 1: Retrieve relevant insurance chunks.

        retrieval_start = time.perf_counter()

        retrieval = await call_service(
            "retrieval",
            f"{RETRIEVAL_URL}/retrieve",
            {
                "request_id": request_id,
                "question": question,
                "top_k": request.top_k,
                "collection_name": request.collection_name,
                "use_metadata_filter": (
                    request.use_metadata_filter
                )
            },
            request_id
        )

        retrieval_time = (
            time.perf_counter() - retrieval_start
        )

        chunks = retrieval["chunks"]

        # STEP 2: Generate an answer.

        generation_start = time.perf_counter()

        generation = await call_service(
            "generation",
            f"{GENERATION_URL}/generate",
            {
                "request_id": request_id,
                "question": question,
                "chunks": chunks
            },
            request_id
        )

        generation_time = (
            time.perf_counter() - generation_start
        )

        total_time = time.perf_counter() - start

        abstained = generation["abstained"]

        if abstained:

            ABSTENTION_COUNT.inc()

        REQUEST_COUNT.labels(status="success").inc()

        # STEP 3: Build final response.

        result = {
            "request_id": request_id,
            "question": question,
            "answer": generation["answer"],
            "abstained": abstained,
            "sources": generation["sources"],
            "model": generation["model"],
            "retrieval": {
                "collection": request.collection_name,
                "top_k": request.top_k,
                "retrieved_count": len(chunks),
                "metadata_filter_applied": (
                    retrieval["metadata_filter_applied"]
                ),
                "selected_documents": (
                    retrieval["selected_documents"]
                )
            },
            "usage": generation["usage"],
            "estimated_cost_usd": (
                generation["estimated_cost_usd"]
            ),
            "timings": {
                "embedding_seconds": (
                    retrieval["timings"]["embedding_seconds"]
                ),
                "qdrant_seconds": (
                    retrieval["timings"]["retrieval_seconds"]
                ),
                "retrieval_service_seconds": round(
                    retrieval_time, 4
                ),
                "llm_seconds": (
                    generation["timings"]["llm_seconds"]
                ),
                "generation_service_seconds": round(
                    generation_time, 4
                ),
                "end_to_end_seconds": round(
                    total_time, 4
                )
            },
            "instances": {
                "gateway": INSTANCE_ID,
                "retrieval": retrieval["instance_id"],
                "generation": generation["instance_id"]
            }
        }

        # Include context when running RAG evaluation.

        if request.include_context:

            result["retrieved_chunks"] = chunks

        log_event(
            "query_completed",
            request_id=request_id,
            abstained=abstained,
            retrieved_count=len(chunks),
            total_tokens=(
                generation["usage"]["total_tokens"]
            ),
            estimated_cost_usd=(
                generation["estimated_cost_usd"]
            ),
            end_to_end_seconds=round(total_time, 4)
        )

        return result

    except HTTPException:

        REQUEST_COUNT.labels(status="error").inc()

        raise

    except Exception as error:

        REQUEST_COUNT.labels(status="error").inc()

        log_event(
            "query_failed",
            level="error",
            request_id=request_id,
            error_type=type(error).__name__
        )

        raise HTTPException(
            status_code=500,
            detail="RAG query processing failed"
        )

    finally:

        ACTIVE_REQUESTS.dec()

        REQUEST_DURATION.observe(
            time.perf_counter() - start
        )