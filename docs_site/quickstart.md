# Quickstart & Cloud Deploy

## 1. Local Docker Compose (PostgreSQL 15 + Redis 7 + FastAPI + Next.js 16)

```bash
cp .env.example .env
# Set strong values for POSTGRES_PASSWORD, REDIS_PASSWORD, JWT_SECRET, INTERNAL_API_KEY
docker compose up -d --build
```

- Web Console: `http://localhost:3000`
- Backend API & OpenAPI (development mode): `http://localhost:8000/docs`
- Health Probe: `http://localhost:8000/health` (`features_count: 20`, `version: 3.0.0`)

## 2. Scale Workers & Resource Caps

```bash
UVICORN_WORKERS=4 BACKEND_MEM_LIMIT=1536m BACKEND_PIDS_LIMIT=256 docker compose up -d backend
```

## 3. One-Click Cloud Deploy (Render Blueprint)

The repository ships a zero-hardcoded-secret [`render.yaml`](https://github.com/minhdong-04/realtime-fraud-risk-ai/blob/main/render.yaml) blueprint provisioning:

- Managed PostgreSQL (`sentinelrisk-db`)
- Managed Redis/KeyValue (`sentinelrisk-redis`)
- Hardened FastAPI Docker service (`sentinelrisk-api`) with auto-generated `JWT_SECRET` and `INTERNAL_API_KEY`
- Next.js 16 standalone frontend (`sentinelrisk-web`)

## 4. Install the Standalone Python Toolkit

```bash
pip install sentinelrisk-core
sentinelrisk audit data.csv --time-col TransactionDT --target-col isFraud --json
```
