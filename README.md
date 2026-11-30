# Webhook Hub: Event-Driven Data Ingestion & ETL Pipeline

An asynchronous, fault-tolerant webhook ingestion and ETL pipeline built with **Python, Django REST Framework, Celery, Redis, PostgreSQL, and Docker**.

## Architecture & Data Flow
1. **Ingestion & Security (`POST /api/webhooks/ingest/`):** Verifies incoming payloads using constant-time **HMAC-SHA256** signatures (`X-Hub-Signature-256`) and enforces deduplication via `X-Idempotency-Key`.
2. **Immediate Acknowledgement:** Persists raw semi-structured JSON payloads into PostgreSQL and returns an immediate `HTTP 202 Accepted` response.
3. **Async ETL Processing:** Dispatches tasks via **Redis** to **Celery** workers that normalize, validate, and transform raw events into structured analytics-ready records.
4. **Fault Tolerance & Auditing:** Implements exponential-backoff retries (`2s -> 4s -> 8s`) and exposes `GET /api/webhooks/failed/` for dead-letter auditing.

## Quick Start (Docker)
```bash
docker-compose up --build
docker-compose exec web python manage.py test
```
