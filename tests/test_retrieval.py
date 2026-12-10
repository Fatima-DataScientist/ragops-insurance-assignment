import httpx
import time
from qdrant_client import QdrantClient

QDRANT_URL = "http://127.0.0.1:6333"
EMBEDDING_URL = "http://127.0.0.1:8001"
COLLECTION_NAME = "insurance_512_10"

client = QdrantClient(url=QDRANT_URL)

question = "What risks are covered under the motor insurance policy?"

start_time = time.perf_counter()

# Convert question to an embedding.

response = httpx.post(
    f"{EMBEDDING_URL}/embed",
    json={
        "texts": [question],
        "input_type": "query"
    },
    timeout=60.0
)

response.raise_for_status()

query_vector = response.json()["embeddings"][0]

embedding_time = time.perf_counter() - start_time

# Search Qdrant for relevant chunks.

retrieval_start = time.perf_counter()

results = client.query_points(
    collection_name=COLLECTION_NAME,
    query=query_vector,
    limit=5,
    with_payload=True
).points

retrieval_time = time.perf_counter() - retrieval_start

print("\n" + "=" * 60)
print("SEMANTIC RETRIEVAL TEST")
print("=" * 60)

print(f"\nQuestion: {question}")
print(f"Retrieved chunks: {len(results)}")

for rank, result in enumerate(results, start=1):

    payload = result.payload

    print("\n" + "-" * 60)
    print(f"Rank: {rank}")
    print(f"Similarity score: {result.score:.4f}")
    print(f"Document: {payload.get('document_name')}")
    print(f"Page: {payload.get('page_number')}")
    print(f"Section: {payload.get('section')}")

    print("\nRetrieved text:")
    print(payload.get("text", "")[:500])

print("\n" + "=" * 60)
print(f"Embedding latency: {embedding_time:.4f} seconds")
print(f"Retrieval latency: {retrieval_time:.4f} seconds")
print(
    f"Total latency: "
    f"{time.perf_counter() - start_time:.4f} seconds"
)
print("=" * 60)