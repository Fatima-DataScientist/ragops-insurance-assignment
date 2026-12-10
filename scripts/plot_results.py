"""Turn one Locust benchmark directory into graphs and a transparent summary CSV."""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt


RUN_PATTERN = re.compile(r"r(?P<replicas>\d+)_u(?P<users>\d+)_stats$")


def as_float(value: str) -> float:
    if not value or value.strip().upper() in {"N/A", "NA", "-"}:
        return 0.0
    return float(value.strip().rstrip("%"))


def memory_mib(value: str) -> float:
    """Read Docker's 'used / limit' memory field as MiB."""
    used = value.split("/")[0].strip()
    match = re.match(r"([\d.]+)\s*(B|KiB|MiB|GiB)", used)
    if not match:
        return 0.0
    amount, unit = float(match.group(1)), match.group(2)
    return amount * {"B": 1 / 1024**2, "KiB": 1 / 1024, "MiB": 1, "GiB": 1024}[unit]


def resource_means(path: Path) -> tuple[float, float]:
    cpu, memory = [], []
    if not path.exists():
        return 0.0, 0.0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            row = json.loads(line)
            cpu.append(as_float(row.get("CPUPerc", "")))
            memory.append(memory_mib(row.get("MemUsage", "")))
        except (json.JSONDecodeError, ValueError):
            continue
    return (sum(cpu) / len(cpu) if cpu else 0.0, sum(memory) / len(memory) if memory else 0.0)


def graph(rows: list[dict], column: str, label: str, output: Path) -> None:
    for replicas in sorted({int(row["replicas"]) for row in rows}):
        subset = sorted((int(row["users"]), float(row[column])) for row in rows if int(row["replicas"]) == replicas)
        if subset:
            plt.plot(*zip(*subset), marker="o", label=f"{replicas} replicas")
    plt.xlabel("Concurrent users")
    plt.ylabel(label)
    plt.legend()
    plt.tight_layout()
    plt.savefig(output)
    plt.close()


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/plot_results.py results/load_mock_YYYYMMDD_HHMMSS")
    root = Path(sys.argv[1])
    rows: list[dict] = []
    for path in root.glob("r*_u*_stats.csv"):
        match = RUN_PATTERN.match(path.stem)
        if not match:
            continue
        for raw in csv.DictReader(path.open(encoding="utf-8-sig", newline="")):
            if raw.get("Name") != "Aggregated":
                continue
            replicas, users = match.group("replicas"), match.group("users")
            cpu, memory = resource_means(root / f"r{replicas}_u{users}_resources.jsonl")
            requests = as_float(raw.get("Request Count", ""))
            failures = as_float(raw.get("Failure Count", ""))
            rows.append({
                "replicas": replicas,
                "users": users,
                "requests_per_second": as_float(raw.get("Requests/s", "")),
                "average_latency_ms": as_float(raw.get("Average Response Time", "")),
                "p95_latency_ms": as_float(raw.get("95%", "")),
                "p99_latency_ms": as_float(raw.get("99%", "")),
                "failure_rate_percent": 100 * failures / requests if requests else 0.0,
                "mean_cpu_percent": cpu,
                "mean_memory_mib": memory,
            })
    if not rows:
        raise SystemExit(f"No aggregated Locust statistics found in {root}")

    rows.sort(key=lambda row: (int(row["replicas"]), int(row["users"])))
    with (root / "benchmark_summary.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    for column, label in [
        ("requests_per_second", "Requests / second"),
        ("average_latency_ms", "Average latency (ms)"),
        ("p95_latency_ms", "P95 latency (ms)"),
        ("p99_latency_ms", "P99 latency (ms)"),
        ("failure_rate_percent", "Failure rate (%)"),
        ("mean_cpu_percent", "Mean CPU (%)"),
        ("mean_memory_mib", "Mean memory (MiB)"),
    ]:
        graph(rows, column, label, root / f"{column}.png")
    print(f"Wrote {len(rows)} benchmark rows and seven graphs to {root}")


if __name__ == "__main__":
    main()
