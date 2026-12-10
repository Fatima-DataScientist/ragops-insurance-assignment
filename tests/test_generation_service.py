import httpx
import time
import uuid

RETRIEVAL_URL = "http://127.0.0.1:8002"
GENERATION_URL = "http://127.0.0.1:8003"


def test_question(question, top_k=5, empty_context=False):

    start = time.perf_counter()

    request_id = str(uuid.uuid4())

    if empty_context:

        chunks = []

    else:

        retrieval_response = httpx.post(
            f"{RETRIEVAL_URL}/retrieve",
            json={
                "request_id": request_id,
                "question": question,
                "top_k": top_k,
                "collection_name": "insurance_512_10",
                "use_metadata_filter": True
            },
            timeout=90.0
        )

        retrieval_response.raise_for_status()

        retrieval_data = retrieval_response.json()

        chunks = retrieval_data["chunks"]

    generation_response = httpx.post(
        f"{GENERATION_URL}/generate",
        json={
            "request_id": request_id,
            "question": question,
            "chunks": chunks
        },
        timeout=150.0
    )

    generation_response.raise_for_status()

    result = generation_response.json()

    total_time = time.perf_counter() - start

    print("\n" + "=" * 65)
    print("RAG GENERATION TEST")
    print("=" * 65)

    print(f"Question: {question}")
    print(f"Retrieved chunks: {len(chunks)}")

    print("\nAnswer:")
    print(result["answer"])

    print("\nAbstained:", result["abstained"])

    print("\nSources:")

    for source in result["sources"]:

        print(
            f"- [{source['source_id']}] "
            f"{source['document_name']}, "
            f"Page {source['page_number']}"
        )

    print("\nToken usage:")

    print(
        "Input tokens:",
        result["usage"]["input_tokens"]
    )

    print(
        "Output tokens:",
        result["usage"]["output_tokens"]
    )

    print(
        "Total tokens:",
        result["usage"]["total_tokens"]
    )

    print(
        "\nEstimated cost: $",
        result["estimated_cost_usd"]
    )

    print(
        "LLM latency:",
        result["timings"]["llm_seconds"],
        "seconds"
    )

    print(
        f"End-to-end latency: "
        f"{total_time:.4f} seconds"
    )

    return result


# TEST 1: ANSWERABLE QUESTION

result = test_question(
    "What risks are covered under "
    "the motor insurance policy?"
)

assert not result["abstained"], (
    "Expected an answer to the insurance question"
)

assert result["sources"], (
    "Expected source citations"
)


# TEST 2: IRRELEVANT QUESTION

result = test_question(
    "What is the price of Bitcoin today?"
)

assert result["abstained"], (
    "Irrelevant question should be rejected"
)


# TEST 3: EMPTY CONTEXT

result = test_question(
    "What does home insurance cover?",
    empty_context=True
)

assert result["abstained"]
assert result["usage"]["total_tokens"] == 0

print("\nAll generation and abstention checks: PASSED")