# RAGOps technical report — evidence and completion status

## Executive summary

This project implements an insurance-policy RAG system as independently deployable ingestion, embedding, retrieval, generation, and gateway services. HAProxy provides health-checked routing, Qdrant provides persistent vector search and clustered experiment collections, and Prometheus/Grafana/Loki provide metrics, dashboards, and central logs.

The architecture and operational tooling are complete. The remaining submission gap is experimental evidence: the real evaluation is partial, full 2/4-replica tests are constrained by local capacity, and dashboard/log screenshots plus any instructor-required live URL still need to be added. Results are reported below without treating partial runs as complete.

## Design
The system separates offline indexing from an independently replicated online pipeline. HAProxy balances gateway, embedding, retrieval and generation requests using health checks and Docker DNS. The same open-source quantized Nomic embedding model produces 768-dimensional vectors for documents and questions. Qdrant stores metadata including document, page and text; deterministic chunk identifiers make repeat ingestion idempotent. Groq produces grounded answers with validated source identifiers, or abstains when information is insufficient.

## Observations from original measured results
- 5 insurance PDFs, 62 extracted pages (42 native text, 20 OCR).
- Baseline collection: 98 unique points, duplicate ingestion before=98 and after=98 (results/duplicate_prevention_docker.json).
- Local Docker baseline gateway smoke test: 4/4 passed (results/gateway_baseline_docker.json).
- Initial scaled gateway test: 2/4 passed; subsequent all-two-replica smoke test 4/4 passed (results/all_2_replicas_final_test.json). These are smoke tests, not load benchmarks. The initial errors included inconsistent citation metadata and shared provider rate limiting.
- Service snapshot confirms two instances each of embedding, gateway, generation and retrieval. Gateway distribution sample recorded 10 requests on each of two instances.
- Migration: 98 source points, 98 target points, matching IDs, 3 shards and replication factor 2, write consistency 1, 5.2612 seconds (results/qdrant_cluster_migration.json). Six physical shard copies hold 196 points. Each node reports 98 logical points.
- All nodes share one host. Redundancy protects against individual node/container failures, not loss of the laptop.

## Changes in this revision
Corrected services/volumes indentation in cluster override; routes retrieval and ingestion through HAProxy. Added Prometheus, Grafana dashboard, Loki/Alloy logs, cAdvisor and ingestion Pushgateway. Added high latency, high error-rate and unavailability alerts; added mock and real benchmark modes, reliability runner, 50 reference questions and automated quality evaluator. Local service deployment and provider-dependent tests must still be performed on the user's host.

## Required measured experiments (partially complete)

The real baseline evaluation currently has 25 successful answerable records, 8 provider/HTTP errors, and no completed abstention records. Its partial metrics are faithfulness 0.9768, relevancy 0.9960, correctness 0.9940, page-level precision 0.2960, recall 1.0000, and mean latency 4.2474 seconds. These are not final 50-question results and must be labeled as partial. Provider rate limiting blocked question 26 during the final submission window; raw error records are retained.
Run scripts in README. Insert actual quality scores (faithfulness, relevancy, correctness, page-level retrieval precision/recall, separate abstention, latency, cost, error counts) for all seven one-factor-at-a-time settings. Include measured throughput, average/P95/P99 latency, error rate, CPU/memory graphs for 1/2/4 replicas and 1/10/25/50/100 concurrent users. Keep simulations separate from provider results. Report capacity limits and rate limits instead of hiding failures. Include recovery outcome and timing for node outage and provider failure, logs for invalid input, evidence of online ingestion and deduplication, plus working Grafana dashboard screenshots and assessor-accessible URL.

## Limitations and improvements
Metadata filtering can overrestrict ambiguous or cross-policy queries. OCR can introduce errors; reference answers require visual review. Citation IDs verify provenance, not factual correctness. LLM-as-judge is an approximate evaluation and may share biases with the generator. A model's actual token window may truncate long chunks. External inference is constrained by quota and network variability. A single Docker Desktop host is not physical high availability. Future work includes independent judges, hybrid retrieval, reranking, persistent ingestion queue, request throttling, multi-host deployment, authenticated observability, and continuous regression tests.

## Latest local capacity evidence

A 30-second mock run exercised the one-replica workload at 1, 10, 25, 50, and 100 users and wrote Locust CSV, Docker CPU/memory samples, a normalized benchmark summary, and seven comparison graphs. It exposed a bottleneck in the serial embedding model: before admission control, concurrent embedding requests queued for tens of seconds and retrieval requests returned 503. The embedding service now uses a bounded request-admission limit (`EMBEDDING_MAX_QUEUED_REQUESTS=8`) so saturation can be observed and handled with retry/backoff instead of accumulating an unbounded queue.

The local four-replica attempt exceeded Docker Desktop capacity: generation containers exited with code 137 (out of memory). This is recorded as the laptop capacity limit, not claimed as successful four-replica scaling. A larger host or lower per-service memory footprint is required for the complete 4-replica matrix.

## Final evidence checklist

### Screenshot evidence

The `results/screenshots/` folder contains local captures of the Grafana dashboard, Prometheus alert state, HAProxy statistics, and the FastAPI Swagger/API interface (`Screenshot (482).png` through `Screenshot (485).png`).

- [x] 50 questions meet the required 15/10/10/5/5/5 distribution, including 10 abstention cases.
- [x] Qdrant migration, deduplication, alerts, node-failure, and provider-failure evidence exists.
- [x] One-replica mock benchmark CSV, resource samples, summary, and graphs exist.
- [ ] Complete all 50 questions for each of the seven evaluation configurations.
- [ ] Capture Grafana, Loki, alert, HAProxy, and API screenshots.
- [ ] Complete the achievable 2/4-replica benchmark matrix or report the resource limit with raw failure evidence.
- [ ] Add the GitHub repository URL and, if required, an assessor-accessible HTTPS URL.
