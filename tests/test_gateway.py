import json
import httpx
from pathlib import Path

GATEWAY_URL = "http://127.0.0.1:8000"

BASE_DIR = Path(__file__).resolve().parents[1]

RESULTS_DIR = BASE_DIR / "results"

RESULTS_DIR.mkdir(exist_ok=True)

questions = [
    {
        "question": (
            "What risks are covered under "
            "the motor insurance policy?"
        ),
        "expected_abstained": False
    },
    {
        "question": (
            "What are the exclusions "
            "of motor insurance?"
        ),
        "expected_abstained": False
    },
    {
        "question": (
            "What is the price of Bitcoin today?"
        ),
        "expected_abstained": True
    },
    {
        "question": (
            "Who won the FIFA World Cup in 2022?"
        ),
        "expected_abstained": True
    }
]

results = []

passed = 0

with httpx.Client(timeout=320.0) as client:

    health = client.get(
        f"{GATEWAY_URL}/health"
    )

    health.raise_for_status()

    print("GATEWAY HEALTH CHECK: PASSED")

    for test in questions:

        print("\n" + "=" * 65)

        print("Question:", test["question"])

        try:

            response = client.post(
                f"{GATEWAY_URL}/query",
                json={
                    "question": test["question"],
                    "top_k": 5,
                    "collection_name": "insurance_512_10",
                    "use_metadata_filter": True,
                    "include_context": True
                }
            )

            response.raise_for_status()

            data = response.json()

            test_passed = (
                data["abstained"]
                == test["expected_abstained"]
                and (
                    data["abstained"]
                    or bool(data["sources"])
                )
            )

            if test_passed:

                passed += 1

            print("\nAnswer:")
            print(data["answer"])

            print("\nAbstained:", data["abstained"])

            print(
                "\nSources:",
                [
                    f"{s['document_name']}, "
                    f"Page {s['page_number']}"
                    for s in data["sources"]
                ]
            )

            print(
                "Total tokens:",
                data["usage"]["total_tokens"]
            )

            print(
                "End-to-end latency:",
                data["timings"]["end_to_end_seconds"]
            )

            print(
                "Estimated cost:",
                data["estimated_cost_usd"]
            )

            print(
                "Test:",
                "PASSED" if test_passed else "FAILED"
            )

            results.append({
                "test_passed": test_passed,
                "expected_abstained": (
                    test["expected_abstained"]
                ),
                **data
            })

        except httpx.HTTPError as error:

            print("Test: FAILED")
            print("Error:", str(error))

            results.append({
                "question": test["question"],
                "test_passed": False,
                "error": str(error)
            })

output_file = RESULTS_DIR / "gateway_test_results.json"

with output_file.open(
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        results,
        file,
        indent=2,
        ensure_ascii=False
    )

print("\n" + "=" * 65)

print("GATEWAY TEST SUMMARY")

print("=" * 65)

print(f"Total tests: {len(questions)}")
print(f"Passed: {passed}")
print(f"Failed: {len(questions) - passed}")

print(f"Results saved to: {output_file}")

if passed != len(questions):

    raise SystemExit(1)