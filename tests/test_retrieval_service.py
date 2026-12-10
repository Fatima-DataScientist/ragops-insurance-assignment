import httpx

RETRIEVAL_URL = "http://127.0.0.1:8002"

question = (
    "What risks are covered under "
    "the motor insurance policy?"
)


def run_test(use_filter):

    response = httpx.post(
        f"{RETRIEVAL_URL}/retrieve",
        json={
            "question": question,
            "top_k": 5,
            "collection_name": "insurance_512_10",
            "use_metadata_filter": use_filter
        },
        timeout=60.0
    )

    response.raise_for_status()

    data = response.json()

    print("\n" + "=" * 60)

    print(
        "METADATA FILTER:",
        "ENABLED" if use_filter else "DISABLED"
    )

    print("=" * 60)

    print("Retrieved:", data["retrieved_count"])

    print(
        "Selected documents:",
        data["selected_documents"]
    )

    correct_documents = 0

    for chunk in data["chunks"]:

        if chunk["document_name"] == "motor_insurance.pdf":
            correct_documents += 1

        print(
            f"\nRank: {chunk['rank']}"
            f" | Score: {chunk['score']:.4f}"
            f" | Document: {chunk['document_name']}"
            f" | Page: {chunk['page_number']}"
        )

        print(chunk["text"][:300])

    total = data["retrieved_count"]

    accuracy = (
        correct_documents / total * 100
        if total else 0
    )

    print(f"\nDocument Match Rate: {accuracy:.2f}%")

    print(
        "Embedding latency:",
        data["timings"]["embedding_seconds"]
    )

    print(
        "Retrieval latency:",
        data["timings"]["retrieval_seconds"]
    )

    print(
        "Total latency:",
        data["timings"]["total_seconds"]
    )

    return accuracy


without_filter = run_test(False)

with_filter = run_test(True)

print("\n" + "=" * 60)
print("COMPARISON SUMMARY")
print("=" * 60)

print(f"Without filtering: {without_filter:.2f}%")
print(f"With filtering: {with_filter:.2f}%")

print(
    f"Improvement: "
    f"{with_filter - without_filter:.2f} percentage points"
)