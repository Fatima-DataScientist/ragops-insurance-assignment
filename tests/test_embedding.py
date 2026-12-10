
import time
import numpy as np

from fastembed import TextEmbedding


MODEL_NAME = "nomic-ai/nomic-embed-text-v1.5-Q"

print("Loading embedding model...")

start_time = time.perf_counter()

model = TextEmbedding(
    model_name=MODEL_NAME,
    threads=2
)

print(
    f"Model loaded in "
    f"{time.perf_counter() - start_time:.2f} seconds"
)

documents = [
    "Motor insurance provides coverage for vehicle damage.",
    "Travel insurance provides coverage for medical emergencies.",
    "A banana is a yellow fruit."
]

question = "What insurance covers vehicle damage?"

start_time = time.perf_counter()

document_vectors = list(
    model.embed(
        ["search_document: " + text for text in documents],
        batch_size=1
    )
)

query_vector = list(
    model.embed(["search_query: " + question])
)[0]

elapsed = time.perf_counter() - start_time

print("\n" + "=" * 50)
print("EMBEDDING TEST RESULTS")
print("=" * 50)

print(f"Model: {MODEL_NAME}")
print(f"Documents embedded: {len(document_vectors)}")
print(f"Embedding dimensions: {len(query_vector)}")
print(f"Processing time: {elapsed:.2f} seconds")

print("\nFirst 10 vector values:")
print(query_vector[:10])

print("\nSemantic similarity results:")

for text, vector in zip(documents, document_vectors):

    similarity = np.dot(query_vector, vector) / (
        np.linalg.norm(query_vector)
        * np.linalg.norm(vector)
    )

    print(f"\nText: {text}")
    print(f"Similarity: {similarity:.4f}")

assert len(query_vector) == 768
assert np.isfinite(query_vector).all()

print("\nEmbedding validation: PASSED")
