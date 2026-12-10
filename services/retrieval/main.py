import os
import re
import time
import uuid
import json
import socket
import logging

import httpx
import numpy as np

from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel, Field

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Filter,
    FieldCondition,
    MatchAny
)

from prometheus_client import (
    Counter,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST
)


# ==================================================
# CONFIGURATION
# ==================================================

QDRANT_URL = os.getenv(
    "QDRANT_URL",
    "http://127.0.0.1:6333"
)

EMBEDDING_URL = os.getenv(
    "EMBEDDING_URL",
    "http://127.0.0.1:8001"
)

DEFAULT_COLLECTION = "insurance_512_10"

MODEL_NAME = "nomic-ai/nomic-embed-text-v1.5-Q"

INSTANCE_ID = socket.gethostname()

ALLOWED_COLLECTIONS = {
    "insurance_256_10",
    "insurance_512_10",
    "insurance_1024_10",
    "insurance_512_0",
    "insurance_512_20"
}


# ==================================================
# LOGGING
# ==================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s"
)

logger = logging.getLogger("retrieval")

logging.getLogger("httpx").setLevel(logging.WARNING)


def log_event(event, level="info", **fields):

    record = {
        "timestamp": time.strftime(
            "%Y-%m-%dT%H:%M:%SZ",
            time.gmtime()
        ),
        "service": "retrieval",
        "instance_id": INSTANCE_ID,
        "event": event,
        **fields
    }

    getattr(logger, level)(json.dumps(record))


# ==================================================
# PROMETHEUS METRICS
# ==================================================

REQUEST_COUNT = Counter(
    "retrieval_requests_total",
    "Total retrieval requests",
    ["status"]
)

REQUEST_DURATION = Histogram(
    "retrieval_duration_seconds",
    "Total retrieval processing time"
)

EMBEDDING_DURATION = Histogram(
    "retrieval_embedding_duration_seconds",
    "Query embedding latency"
)

QDRANT_DURATION = Histogram(
    "retrieval_qdrant_duration_seconds",
    "Qdrant search latency"
)

RETRIEVED_CHUNKS = Counter(
    "retrieval_chunks_total",
    "Total retrieved chunks"
)

FILTERED_REQUESTS = Counter(
    "retrieval_filtered_requests_total",
    "Requests using document metadata filtering"
)


# ==================================================
# FASTAPI APPLICATION
# ==================================================

app = FastAPI(
    title="Insurance RAG Retrieval Service",
    version="1.0.0"
)

client = QdrantClient(
    url=QDRANT_URL,
    timeout=10
)

http_client = httpx.Client(
    timeout=30.0
)


# ==================================================
# REQUEST SCHEMA
# ==================================================

class RetrievalRequest(BaseModel):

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

    request_id: str | None = None


# ==================================================
# POLICY CATEGORY DETECTION
# ==================================================

def detect_documents(question):

    question = question.lower()

    documents = []

    patterns = {
        "motor_insurance.pdf": [
            r"\bmotor\b",
            r"\bcar\b",
            r"\bvehicle\b",
            r"\bautomobile\b"
        ],

        "home_insurance.pdf": [
            r"\bhome\b",
            r"\bhouse\b",
            r"\bhousehold\b"
        ],

        "domestic_travel.pdf": [
            r"\bdomestic\b",
            r"\blocal travel\b"
        ],

        "international_travel.pdf": [
            r"\binternational\b",
            r"\boverseas\b",
            r"\bforeign travel\b"
        ],

        "personal_accident.pdf": [
            r"\bpersonal accident\b"
        ]
    }

    for document_name, keywords in patterns.items():

        if any(
            re.search(keyword, question)
            for keyword in keywords
        ):
            documents.append(document_name)

    # Generic travel questions search both travel policies.

    if (
        re.search(r"\btravel\b", question)
        and "domestic_travel.pdf" not in documents
        and "international_travel.pdf" not in documents
    ):

        documents.extend([
            "domestic_travel.pdf",
            "international_travel.pdf"
        ])

    # Remove duplicates.

    return list(dict.fromkeys(documents))


# ==================================================
# EMBEDDING API COMMUNICATION
# ==================================================

def embed_question(question, request_id=None):

    start = time.perf_counter()

    try:

        response = http_client.post(
            f"{EMBEDDING_URL}/embed",
            json={
                "texts": [question],
                "input_type": "query",
                "request_id": request_id
            }
        )

        response.raise_for_status()

        data = response.json()

        if data["model"] != MODEL_NAME:
            raise ValueError("Unexpected embedding model")

        vector = data["embeddings"][0]

        if len(vector) != 768:
            raise ValueError("Invalid embedding dimension")

        if not np.isfinite(vector).all():
            raise ValueError("Invalid embedding values")

        return vector

    finally:

        EMBEDDING_DURATION.observe(
            time.perf_counter() - start
        )


# ==================================================
# API ENDPOINTS
# ==================================================

@app.get("/")
def root():

    return {
        "service": "retrieval",
        "status": "running",
        "instance_id": INSTANCE_ID
    }


@app.get("/health")
def health():

    try:

        response = http_client.get(
            f"{EMBEDDING_URL}/health",
            timeout=5.0
        )

        response.raise_for_status()

        if not client.collection_exists(DEFAULT_COLLECTION):
            raise ValueError("Default collection unavailable")

        return {
            "status": "healthy",
            "service": "retrieval",
            "embedding": "available",
            "qdrant": "available",
            "instance_id": INSTANCE_ID
        }

    except Exception:

        raise HTTPException(
            status_code=503,
            detail="Retrieval dependency unavailable"
        )


@app.get("/metrics")
def metrics():

    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


@app.post("/retrieve")
def retrieve(request: RetrievalRequest):

    start_time = time.perf_counter()

    request_id = request.request_id or str(uuid.uuid4())

    question = request.question.strip()

    if not question:

        REQUEST_COUNT.labels(status="error").inc()

        raise HTTPException(
            status_code=422,
            detail="Question cannot be empty"
        )

    if request.collection_name not in ALLOWED_COLLECTIONS:

        REQUEST_COUNT.labels(status="error").inc()

        raise HTTPException(
            status_code=400,
            detail="Invalid collection name"
        )

    try:

        if not client.collection_exists(
            request.collection_name
        ):

            raise HTTPException(
                status_code=404,
                detail="Collection has not been indexed"
            )

        # Step 1: Generate query embedding.

        embedding_start = time.perf_counter()

        query_vector = embed_question(question, request_id)

        embedding_time = (
            time.perf_counter() - embedding_start
        )

        # Step 2: Detect relevant policy documents.

        selected_documents = []

        query_filter = None

        if request.use_metadata_filter:

            selected_documents = detect_documents(question)

            if selected_documents:

                query_filter = Filter(
                    must=[
                        FieldCondition(
                            key="document_name",
                            match=MatchAny(
                                any=selected_documents
                            )
                        )
                    ]
                )

                FILTERED_REQUESTS.inc()

        # Step 3: Retrieve relevant chunks.

        retrieval_start = time.perf_counter()

        try:

            results = client.query_points(
                collection_name=request.collection_name,
                query=query_vector,
                query_filter=query_filter,
                limit=request.top_k,
                with_payload=True,
                with_vectors=False
            ).points

        finally:

            QDRANT_DURATION.observe(
                time.perf_counter() - retrieval_start
            )

        retrieval_time = (
            time.perf_counter() - retrieval_start
        )

        # Step 4: Construct the retrieved context.

        chunks = []

        for rank, result in enumerate(results, start=1):

            payload = result.payload or {}

            chunks.append({
                "rank": rank,
                "chunk_id": str(result.id),
                "score": round(float(result.score), 4),
                "document_id": payload.get("document_id"),
                "document_name": payload.get("document_name"),
                "page_number": payload.get("page_number"),
                "section": payload.get("section"),
                "text": payload.get("text", ""),
                "extraction_method": payload.get(
                    "extraction_method"
                )
            })

        RETRIEVED_CHUNKS.inc(len(chunks))

        total_time = time.perf_counter() - start_time

        REQUEST_COUNT.labels(status="success").inc()

        # Step 5: Generate structured log.

        log_event(
            "retrieval_completed",
            request_id=request_id,
            collection=request.collection_name,
            selected_documents=selected_documents,
            retrieved_count=len(chunks),
            retrieved_document_ids=list({
                chunk["document_id"]
                for chunk in chunks
                if chunk["document_id"]
            }),
            top_score=chunks[0]["score"] if chunks else None,
            processing_time_seconds=round(total_time, 4)
        )

        return {
            "request_id": request_id,
            "question": question,
            "collection": request.collection_name,
            "top_k": request.top_k,
            "metadata_filter_applied": bool(
                selected_documents
            ),
            "selected_documents": selected_documents,
            "retrieved_count": len(chunks),
            "chunks": chunks,
            "timings": {
                "embedding_seconds": round(
                    embedding_time, 4
                ),
                "retrieval_seconds": round(
                    retrieval_time, 4
                ),
                "total_seconds": round(
                    total_time, 4
                )
            },
            "instance_id": INSTANCE_ID
        }

    except HTTPException:

        REQUEST_COUNT.labels(status="error").inc()

        raise

    except httpx.HTTPStatusError as error:

        REQUEST_COUNT.labels(status="error").inc()

        if error.response.status_code == 429:
            log_event(
                "embedding_overloaded",
                level="warning",
                request_id=request_id
            )
            raise HTTPException(
                status_code=429,
                detail="Embedding capacity is saturated; retry with backoff"
            )

        log_event(
            "retrieval_failed",
            level="error",
            request_id=request_id,
            error_type=type(error).__name__
        )

        raise HTTPException(
            status_code=503,
            detail="Retrieval temporarily unavailable"
        )

    except Exception as error:

        REQUEST_COUNT.labels(status="error").inc()

        log_event(
            "retrieval_failed",
            level="error",
            request_id=request_id,
            error_type=type(error).__name__
        )

        raise HTTPException(
            status_code=503,
            detail="Retrieval temporarily unavailable"
        )

    finally:

        REQUEST_DURATION.observe(
            time.perf_counter() - start_time
        )
