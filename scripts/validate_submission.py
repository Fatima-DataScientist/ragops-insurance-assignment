"""Create a transparent readiness report for the RAGOps assignment submission.

This script intentionally reports missing evidence instead of treating a configured
feature as a completed experiment. It can be used before every submission or demo.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
EXPECTED_CATEGORIES = {
    "simple factual": 15,
    "complex conditional": 10,
    "cross-document reasoning": 10,
    "exclusions and limitations": 5,
    "unanswerable": 5,
    "irrelevant": 5,
}
EXPECTED_EVALUATIONS = {
    "insurance_256_10_k5", "insurance_512_10_k3", "insurance_512_10_k5",
    "insurance_512_10_k10", "insurance_512_0_k5", "insurance_512_20_k5",
    "insurance_1024_10_k5",
}
EXPECTED_LOAD_COMBINATIONS = {
    f"r{replicas}_u{users}" for replicas in (1, 2, 4)
    for users in (1, 10, 25, 50, 100)
}


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return None


def evaluation_status() -> dict:
    found, complete, incomplete = set(), [], []
    for path in RESULTS.glob("eval_*_summary.json"):
        configuration = path.stem.removeprefix("eval_").removesuffix("_summary")
        found.add(configuration)
        rows = read_json(RESULTS / f"eval_{configuration}.json") or []
        successes = [row for row in rows if "error" not in row]
        abstentions = [row for row in successes if "correct_abstention" in row]
        if len(successes) == 50 and len(abstentions) == 10:
            complete.append(configuration)
        else:
            incomplete.append({
                "configuration": configuration,
                "successful_questions": len(successes),
                "abstention_questions": len(abstentions),
                "errors": sum("error" in row for row in rows),
            })
    return {
        "required": sorted(EXPECTED_EVALUATIONS),
        "missing": sorted(EXPECTED_EVALUATIONS - found),
        "complete": sorted(complete),
        "incomplete": incomplete,
    }


def load_status(mode: str) -> dict:
    runs = sorted(RESULTS.glob(f"load_{mode}_*"))
    coverage_by_run: dict[str, set[str]] = {}
    for run in runs:
        coverage_by_run[run.name] = {
            path.stem.removesuffix("_stats") for path in run.glob("r*_u*_stats.csv")
        }
    best_run, covered = max(
        coverage_by_run.items(), key=lambda item: len(item[1]), default=(None, set())
    )
    return {
        "runs": [run.name for run in runs],
        "best_run": best_run,
        "covered_combinations": sorted(covered),
        "missing_combinations": sorted(EXPECTED_LOAD_COMBINATIONS - covered),
        "complete": EXPECTED_LOAD_COMBINATIONS <= covered,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-url", help="Authenticated assessor-accessible URL, if deployed")
    parser.add_argument("--write", action="store_true", help="Write JSON and Markdown reports under results/")
    args = parser.parse_args()

    questions = read_json(ROOT / "evaluation" / "questions.json") or []
    category_counts = Counter(question.get("category") for question in questions)
    expected_abstentions = sum(bool(question.get("expected_abstained")) for question in questions)
    screenshot_dir = RESULTS / "screenshots"
    screenshots = [path.name for path in screenshot_dir.glob("*") if path.is_file()] if screenshot_dir.exists() else []
    required_files = ["README.md", "docker-compose.yml", "docker-compose.cluster.yml", "docker-compose.monitoring.yml", "docs/technical-report.md"]

    report = {
        "question_dataset": {
            "count": len(questions), "categories": dict(category_counts),
            "matches_required_distribution": dict(category_counts) == EXPECTED_CATEGORIES,
            "expected_abstentions": expected_abstentions,
        },
        "evaluation": evaluation_status(),
        "load_testing": {"mock": load_status("mock"), "real": load_status("real")},
        "submission_evidence": {
            "screenshots": screenshots, "live_url": args.live_url or None,
            "required_files_present": {name: (ROOT / name).is_file() for name in required_files},
        },
    }
    blockers = []
    if not report["question_dataset"]["matches_required_distribution"]:
        blockers.append("Evaluation dataset does not meet the required category distribution.")
    if report["question_dataset"]["expected_abstentions"] != 10:
        blockers.append("Evaluation dataset must contain ten abstention cases.")
    if report["evaluation"]["missing"] or report["evaluation"]["incomplete"]:
        blockers.append("Evaluation evidence is incomplete.")
    if not report["load_testing"]["mock"]["complete"]:
        blockers.append("Complete mock load-test matrix is missing.")
    if not report["load_testing"]["real"]["complete"]:
        blockers.append("Complete real load-test matrix is missing or not documented as rate-limited.")
    if not screenshots:
        blockers.append("Monitoring and logging screenshots are missing.")
    if not args.live_url:
        blockers.append("Assessor-accessible live URL was not supplied.")
    report["submission_ready"] = not blockers
    report["blockers"] = blockers

    print(json.dumps(report, indent=2))
    if args.write:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / "submission_readiness.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        markdown = "# Submission readiness\n\n**Ready:** " + ("Yes" if report["submission_ready"] else "No") + "\n\n## Blockers\n\n"
        markdown += "\n".join(f"- {item}" for item in blockers) + "\n"
        (RESULTS / "submission_readiness.md").write_text(markdown, encoding="utf-8")
    return 0 if report["submission_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
