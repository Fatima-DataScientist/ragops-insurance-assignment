import json
import time
from pathlib import Path
from datetime import datetime, timezone

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
)


SOURCE_URL = "http://127.0.0.1:6333"
TARGET_URL = "http://127.0.0.1:6336"

COLLECTION_NAME = "insurance_512_10"

VECTOR_SIZE = 768
SHARD_NUMBER = 3
REPLICATION_FACTOR = 2
WRITE_CONSISTENCY_FACTOR = 1
BATCH_SIZE = 32


def migrate():

    start_time = time.perf_counter()

    source = QdrantClient(
        url=SOURCE_URL,
        timeout=30
    )

    target = QdrantClient(
        url=TARGET_URL,
        timeout=60
    )

    print("=" * 65)
    print("QDRANT DISTRIBUTED COLLECTION MIGRATION")
    print("=" * 65)

    if not source.collection_exists(COLLECTION_NAME):
        raise RuntimeError("Source collection does not exist.")

    source_count = source.count(
        collection_name=COLLECTION_NAME,
        exact=True
    ).count

    source_info = source.get_collection(COLLECTION_NAME)
    source_vectors = source_info.config.params.vectors

    if (
        not isinstance(source_vectors, VectorParams)
        or source_vectors.size != VECTOR_SIZE
        or source_vectors.distance != Distance.COSINE
    ):
        raise RuntimeError("Unexpected source vector configuration.")

    print(f"Source collection: {COLLECTION_NAME}")
    print(f"Source vectors: {source_count}")

    # Create the distributed collection.

    if not target.collection_exists(COLLECTION_NAME):

        target.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(
                size=VECTOR_SIZE,
                distance=Distance.COSINE
            ),
            shard_number=SHARD_NUMBER,
            replication_factor=REPLICATION_FACTOR,
            write_consistency_factor=WRITE_CONSISTENCY_FACTOR
        )

        print("Distributed collection created.")

    else:
        print("Target collection already exists.")

    # Verify the destination configuration.

    target_info = target.get_collection(COLLECTION_NAME)
    params = target_info.config.params
    target_vectors = params.vectors

    if (
        params.shard_number != SHARD_NUMBER
        or params.replication_factor != REPLICATION_FACTOR
        or params.write_consistency_factor != WRITE_CONSISTENCY_FACTOR
        or not isinstance(target_vectors, VectorParams)
        or target_vectors.size != VECTOR_SIZE
        or target_vectors.distance != Distance.COSINE
    ):
        raise RuntimeError("Target collection configuration is incorrect.")

    print(f"Shards: {params.shard_number}")
    print(f"Replication factor: {params.replication_factor}")

    # Copy existing vectors, IDs and payloads.

    offset = None
    migrated_count = 0
    source_ids = set()

    while True:

        records, next_offset = source.scroll(
            collection_name=COLLECTION_NAME,
            limit=BATCH_SIZE,
            offset=offset,
            with_payload=True,
            with_vectors=True
        )

        if not records:
            break

        points = [
            PointStruct(
                id=record.id,
                vector=record.vector,
                payload=record.payload
            )
            for record in records
        ]

        target.upsert(
            collection_name=COLLECTION_NAME,
            points=points,
            wait=True
        )

        source_ids.update(str(record.id) for record in records)

        migrated_count += len(points)

        print(
            f"Migrated {migrated_count}/{source_count} points"
        )

        if next_offset is None:
            break

        offset = next_offset

    # Verify destination point IDs and count.

    target_ids = set()
    offset = None

    while True:

        records, next_offset = target.scroll(
            collection_name=COLLECTION_NAME,
            limit=BATCH_SIZE,
            offset=offset,
            with_payload=False,
            with_vectors=False
        )

        target_ids.update(str(record.id) for record in records)

        if next_offset is None:
            break

        offset = next_offset

    target_count = target.count(
        collection_name=COLLECTION_NAME,
        exact=True
    ).count

    processing_time = time.perf_counter() - start_time

    migration_passed = (
        source_count == target_count
        and migrated_count == source_count
        and source_ids == target_ids
    )

    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_url": SOURCE_URL,
        "target_url": TARGET_URL,
        "collection": COLLECTION_NAME,
        "source_count": source_count,
        "migrated_count": migrated_count,
        "target_count": target_count,
        "point_ids_match": source_ids == target_ids,
        "shard_number": SHARD_NUMBER,
        "replication_factor": REPLICATION_FACTOR,
        "write_consistency_factor": WRITE_CONSISTENCY_FACTOR,
        "vector_dimensions": VECTOR_SIZE,
        "processing_time_seconds": round(processing_time, 4),
        "migration_passed": migration_passed
    }

    results_dir = Path("results")
    results_dir.mkdir(exist_ok=True)

    output_file = results_dir / "qdrant_cluster_migration.json"

    output_file.write_text(
        json.dumps(result, indent=4),
        encoding="utf-8"
    )

    print("\n" + "=" * 65)
    print("MIGRATION SUMMARY")
    print("=" * 65)

    print(f"Source vectors: {source_count}")
    print(f"Migrated vectors: {migrated_count}")
    print(f"Target vectors: {target_count}")
    print(f"Point IDs match: {source_ids == target_ids}")
    print(f"Shard count: {SHARD_NUMBER}")
    print(f"Replication factor: {REPLICATION_FACTOR}")
    print(f"Processing time: {processing_time:.4f} seconds")

    print(
        "Migration:",
        "PASSED" if migration_passed else "FAILED"
    )

    print(f"Results saved to: {output_file}")

    if not migration_passed:
        raise RuntimeError("Migration verification failed.")


if __name__ == "__main__":
    migrate()