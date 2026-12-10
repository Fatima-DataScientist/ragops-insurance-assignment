import os
import json
import time
import logging
import argparse
from prometheus_client import CollectorRegistry, Gauge, push_to_gateway
from pathlib import Path

import httpx
import numpy as np

from qdrant_client import QdrantClient
from qdrant_client.models import (
    VectorParams,
    Distance,
    PointStruct
)

# Configuration

BASE_DIR = Path(__file__).resolve().parents[2]

QDRANT_URL = os.getenv(
    "QDRANT_URL",
    "http://127.0.0.1:6333"
)

EMBEDDING_URL = os.getenv(
    "EMBEDDING_URL",
    "http://127.0.0.1:8001"
)

MODEL_NAME = "nomic-ai/nomic-embed-text-v1.5-Q"

VECTOR_SIZE = 768
BATCH_SIZE = 4
MAX_RETRIES = 3

# Logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | ingestion | %(message)s"
)

logger = logging.getLogger("ingestion")

# Connect to Qdrant

client = QdrantClient(
    url=QDRANT_URL,
    timeout=30
)

def create_collection(collection_name):

    if not client.collection_exists(collection_name):

        client.create_collection(
            collection_name=collection_name,
            shard_number=int(os.getenv("QDRANT_SHARDS", "1")),
            replication_factor=int(os.getenv("QDRANT_REPLICAS", "1")),
            vectors_config=VectorParams(
                size=VECTOR_SIZE,
                distance=Distance.COSINE
            )
        )

        logger.info(
            "Created collection: %s",
            collection_name
        )

    else:

        logger.info(
            "Collection already exists: %s",
            collection_name
        )

    config = client.get_collection(
        collection_name
    ).config.params.vectors

    if (
        not isinstance(config, VectorParams)
        or config.size != VECTOR_SIZE
        or config.distance != Distance.COSINE
    ):
        raise ValueError(
            "Incompatible collection configuration."
        )

def load_chunks(chunk_size, overlap):

    file_path = (
        BASE_DIR
        / "data"
        / "processed"
        / f"chunks_{chunk_size}_{overlap}.json"
    )

    if not file_path.exists():
        raise FileNotFoundError(
            f"Chunk file not found: {file_path}"
        )

    with open(
        file_path,
        "r",
        encoding="utf-8"
    ) as file:

        chunks = json.load(file)

    if not isinstance(chunks, list):
        raise ValueError("Expected a list of chunks.")

    logger.info(
        "Loaded %d chunks",
        len(chunks)
    )

    return chunks

def get_embeddings(texts):

    for attempt in range(1, MAX_RETRIES + 1):

        try:

            response = httpx.post(
                f"{EMBEDDING_URL}/embed",
                json={
                    "texts": texts,
                    "input_type": "document"
                },
                timeout=120.0
            )

            response.raise_for_status()

            data = response.json()
            vectors = data["embeddings"]

            if data["model"] != MODEL_NAME:
                raise ValueError("Unexpected embedding model.")

            if len(vectors) != len(texts):
                raise ValueError("Embedding count mismatch.")

            for vector in vectors:

                if len(vector) != VECTOR_SIZE:
                    raise ValueError(
                        "Invalid vector dimensions."
                    )

                if not np.isfinite(vector).all():
                    raise ValueError(
                        "Vector contains invalid values."
                    )

            return vectors

        except (
            httpx.HTTPError,
            ValueError,
            KeyError
        ) as error:

            logger.warning(
                "Embedding attempt %d/%d failed: %s",
                attempt,
                MAX_RETRIES,
                type(error).__name__
            )

            if attempt == MAX_RETRIES:
                raise

            time.sleep(2 ** (attempt - 1))

def index_chunks(chunks, collection_name):

    indexed = 0
    skipped = 0
    failed = 0

    start_time = time.perf_counter()

    for start in range(0, len(chunks), BATCH_SIZE):

        batch = chunks[start:start + BATCH_SIZE]

        try:

            # Check which chunks already exist.

            existing_points = client.retrieve(
                collection_name=collection_name,
                ids=[
                    chunk["chunk_id"]
                    for chunk in batch
                ],
                with_payload=False,
                with_vectors=False
            )

            existing_ids = {
                str(point.id)
                for point in existing_points
            }

            new_chunks = [
                chunk for chunk in batch
                if chunk["chunk_id"] not in existing_ids
            ]

            skipped += len(batch) - len(new_chunks)

            if not new_chunks:
                continue

            # Request embeddings from the separate API.

            texts = [
                chunk["text"]
                for chunk in new_chunks
            ]

            vectors = get_embeddings(texts)

            points = []

            for chunk, vector in zip(new_chunks, vectors):

                payload = {
                    **chunk,
                    "embedding_model": MODEL_NAME
                }

                points.append(
                    PointStruct(
                        id=chunk["chunk_id"],
                        vector=vector,
                        payload=payload
                    )
                )

            # Store vectors and metadata in Qdrant.

            client.upsert(
                collection_name=collection_name,
                points=points,
                wait=True
            )

            indexed += len(points)

            logger.info(
                "Processed %d/%d | Indexed: %d | Skipped: %d",
                min(start + BATCH_SIZE, len(chunks)),
                len(chunks),
                indexed,
                skipped
            )

        except Exception as error:

            failed += len(batch)

            logger.error(
                "Batch starting at %d failed: %s",
                start,
                type(error).__name__
            )

    elapsed = time.perf_counter() - start_time

    total_vectors = client.count(
        collection_name=collection_name,
        exact=True
    ).count

    print("\n" + "=" * 50)
    print("INDEXING SUMMARY")
    print("=" * 50)

    print(f"Collection: {collection_name}")
    print(f"Input chunks: {len(chunks)}")
    print(f"Newly indexed: {indexed}")
    print(f"Duplicate chunks skipped: {skipped}")
    print(f"Failed chunks: {failed}")
    print(f"Total stored vectors: {total_vectors}")
    print(f"Processing time: {elapsed:.2f} seconds")

    if elapsed > 0:

        print(
            f"Ingestion throughput: "
            f"{indexed / elapsed:.2f} chunks/second"
        )

    print("=" * 50)

    summary = dict(indexed=indexed, skipped=skipped, failed=failed, duration_seconds=elapsed, throughput=indexed/max(elapsed, 1e-9), stored_vectors=total_vectors)
    logger.info(json.dumps({"service":"ingestion","event":"indexing_summary","collection":collection_name,**summary}))
    if os.getenv("PUSHGATEWAY_URL"):
        registry = CollectorRegistry()
        for key, value in summary.items():
            Gauge("rag_ingestion_" + key, "Last ingestion job " + key, registry=registry).set(value)
        try:
            push_to_gateway(os.environ["PUSHGATEWAY_URL"], job="ingestion", grouping_key={"collection":collection_name}, registry=registry, timeout=5)
        except Exception:
            logger.warning("Ingestion metrics push failed")
    if failed:
        raise SystemExit(1)

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--chunk-size",
        type=int,
        default=512
    )

    parser.add_argument(
        "--overlap",
        type=int,
        default=10
    )

    args = parser.parse_args()

    collection_name = (
        f"insurance_{args.chunk_size}_{args.overlap}"
    )

    chunks = load_chunks(
        args.chunk_size,
        args.overlap
    )

    create_collection(collection_name)

    index_chunks(
        chunks,
        collection_name
    )

if __name__ == "__main__":
    main()