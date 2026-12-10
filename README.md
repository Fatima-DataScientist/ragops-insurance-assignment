# Name: Fatima tu Zahra & Aiman Asif
# Roll no: BSDSF23M020 & BSDSF22M035

# Insurance RAGOps — scalable retrieval augmented generation

Existing project extended with cluster routing, observability and experiment tooling. All original policy documents, cleaned pages, chunk files and measured results are retained. This package does not contain the original .env, virtual environment or Docker volumes.

## Apply to existing Windows folder
Extract this ZIP into a separate directory first. Copy its contents over your original RAGOps-Assignment folder, keeping your local .env and Docker volumes. Do not use docker compose down -v or delete the qdrant_storage or qdrant_node volumes. Rotate the Groq key because an earlier archive included it; set the new key in .env. Set GRAFANA_ADMIN_PASSWORD to a strong local password. Use .env.example as a template only.

From the existing project root with venv active:

    python -m pip install -r scripts/requirements-ops.txt
    powershell -ExecutionPolicy Bypass -File scripts/start.ps1

This starts the full cluster, observability stack and one replica per online service. Docker Desktop needs enough free RAM/disk; cAdvisor may require Linux VM cgroup access. If it fails on Docker Desktop, use docker stats CSV/JSON samples for resource evidence and document the limitation.

On a fresh machine, create .env from .env.example and run the same script; if the baseline collection is missing, index it:
    
    docker compose -f docker-compose.yml -f docker-compose.cluster.yml -f docker-compose.monitoring.yml run --rm ingestion

The existing migration already stored 98 points on the three-node cluster. Existing single-node Qdrant remains available solely as a migration/rollback source. Cluster ingestion creates new collections with three shards, two replicas. All host bindings are loopback. The local cluster has three logical nodes but shares one physical Windows/WSL host; host failure is not tolerated. Do not expose Qdrant, Docker socket, Prometheus, HAProxy or Grafana directly to the internet. Docker socket access is privileged even with a read-only bind; only use trusted local Alloy configuration.

## Architecture
```mermaid
flowchart TD
  U[Client / Locust] --> LB[HAProxy]
  LB --> G[Gateway replicas]
  G --> LB2[Internal HAProxy routes]
  LB2 --> R[Retrieval replicas]
  R --> E[Embedding replicas]
  R --> Q[Qdrant load-balanced cluster]
  LB2 --> L[Generation replicas]
  L --> API[Groq API]
  PDF[Approved policy PDFs] --> ING[OCR / cleaning / chunking / ingestion]
  ING --> E
  ING --> Q
  Q --> N[3 nodes; 3 shards; RF 2]
  G --> MON[Prometheus / Grafana]
  R --> MON
  E --> MON
  L --> MON
  ING --> PG[Pushgateway] --> MON
```
Alloy collects container logs into Loki; Grafana queries both Loki and Prometheus. Metrics discover replica IPs via Docker DNS rather than randomly scraping a single HAProxy endpoint.

## API and demonstration
- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health
- HAProxy statistics: http://127.0.0.1:8404/stats
- Cluster proxy: http://127.0.0.1:6339/collections/insurance_512_10
- Prometheus targets and alerts: http://127.0.0.1:9090/targets and /alerts
- Grafana: http://127.0.0.1:3000/d/ragops-ops (admin, configured password)
- Grafana Explore Loki query: {service="gateway"} | json | event="query_completed"
- POST /query JSON: {"question":"What risks are covered under the motor insurance policy?","top_k":5,"collection_name":"insurance_512_10","include_context":true}
- Validate: python tests/test_gateway.py

For a live URL accessible to assessor, deploy on instructor-approved host and secure Grafana with authentication and HTTPS; no public deployment was performed here.

## Evaluation
questions.json contains exactly 50 questions with reference answers and source pages drafted from extracted documents. Confirm against original PDF scans (especially OCR) before final submission. Automated equivalent evaluation uses source-page hit precision and recall, and an LLM rubric for faithfulness, answer relevancy and correctness. These are not Ragas implementation scores, and page-level retrieval metrics are proxies; report accordingly. Judge errors are counted and not silently treated as successful metrics. Abstention is evaluated separately for the 10 unsupported/irrelevant questions.

    python evaluation/evaluate.py --wait 15
    powershell -ExecutionPolicy Bypass -File scripts/evaluate_all.ps1

Full experiment evaluates three parameter axes independently: chunk size 256/512/1024, overlap 0/10/20%, top-k 3/5/10. Same 50 questions; baseline 512/10/k5. Check embedding token capacity before interpreting long chunks; if truncated, document effective window and limitation. Groq rate limits are shared across replicas. Adjust wait and budget before running the full experiment (350 query requests plus judge requests). No scores are fabricated.

## Load testing
    python scripts/benchmark.py --mode mock --duration 60s
    python scripts/plot_results.py results/load_mock_TIMESTAMP
    python scripts/benchmark.py --mode real --replicas 1 --users 1 --duration 30s

Mock mode uses the real gateway, embeddings, retrieval and Qdrant with explicitly labeled simulated generation. All 15 combinations run by default, and raw Locust CSVs and resource samples are written to a timestamped directory. Real mode can be run with all combinations if API quota permits; quota failures are measured. Never mix real and mock results. The laptop may not support four heavy embedding replicas: report an OOM or startup failure, and run in a larger environment if required. Runner returns to one replica and attempts to restore real generation.

## Reliability
    python scripts/test_qdrant_availability.py
    python scripts/test_faults.py

These stop/restart individual containers, record outcomes and restore them in finally blocks. Do not run simultaneously with benchmarks. Existing duplicate test confirms 98 before/after. Repeat ingestion while issuing queries for availability evidence. For invalid PDFs, use a disposable non-policy test file and confirm parser failure logging; do not add it to approved dataset. For source absence, query irrelevant questions and test /generate with empty chunks. Capture dashboards/screenshots and alert state during controlled tests. Alerts are Prometheus rules (not external notifications).

## Pre-submission evidence check

Run this after collecting experiments and screenshots. It verifies the exact evaluation-question distribution, the seven required evaluation configurations, the 1/2/4 replica by 1/10/25/50/100 user load-test matrix, screenshots, and core submission files. It intentionally reports missing evidence as blockers.

    python scripts/validate_submission.py --write --live-url https://YOUR-APPROVED-URL

The command exits non-zero while blockers remain. Do not claim a complete real-mode benchmark if provider rate limits prevented it: keep the raw failed run, record the limit, and distinguish it from mock infrastructure results.

## Submission
See docs/technical-report.md. Collect real experiment outputs, review source references, include your live URL and screenshots, and push to your own GitHub after checking git status and excluding secrets.
