# HR Employee Support Assistant

Multi-agent HR support assistant (Phase 0 foundation). See [design.md](./design.md) for the full architecture.

## Prerequisites

- Docker Desktop (recommended for full stack)
- Python 3.12+ (native backend development)
- Node.js 20+ (optional, frontend dev without Docker)

## Quick start (Docker)

From the project root:

```bash
cp .env.example .env
docker compose up -d --build
```

Wait 10–15 seconds, then open:

| URL | Purpose |
|-----|---------|
| http://localhost:8080 | Frontend status page |
| http://localhost:8080/api/health | API liveness |
| http://localhost:8080/api/health/ready | Readiness (DB + LangSmith) |

### Stop

```bash
docker compose down
```

Remove Postgres data as well:

```bash
docker compose down -v
```

## Environment variables

Copy `.env.example` to `.env` and adjust as needed.

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | PostgreSQL connection string |
| `REDIS_URL` | Redis connection string |
| `LANGSMITH_TRACING` | Set `true` to enable tracing |
| `LANGSMITH_API_KEY` | LangSmith API key from [smith.langchain.com](https://smith.langchain.com) |
| `LANGSMITH_PROJECT` | LangSmith project name |
| `LANGSMITH_ENDPOINT` | LangSmith API URL (default: `https://api.smith.langchain.com`; use regional URL if needed) |

When running via Docker Compose, `DATABASE_URL` and `REDIS_URL` are overridden to use the `postgres` and `redis` service hostnames.

## Verify the application

### Health checks

```bash
curl -s http://localhost:8080/api/health | python3 -m json.tool
curl -s http://localhost:8080/api/health/ready | python3 -m json.tool
```

Expected readiness response:

```json
{
  "status": "ok",
  "checks": {
    "database": { "ok": true, "message": "connected" },
    "langsmith_tracing": {
      "enabled": true,
      "project": "ainomads",
      "endpoint": "https://api.smith.langchain.com",
      "api_key_configured": true
    }
  }
}
```

### Mock employee API

```bash
curl -s http://localhost:8080/api/employees | python3 -m json.tool
curl -s http://localhost:8080/api/employees/emp-001 | python3 -m json.tool
```

### Chat (LangGraph passthrough)

```bash
curl -s -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"What is my leave balance?","employee_id":"emp-001"}' \
  | python3 -m json.tool
```

Expected: `agent_path` lists all seven agents (`query` through `feedback`).

### Unit tests

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

Expected: 4 tests passed.

## Native development (without app container)

### 1. Start dependencies

```bash
docker compose up -d postgres redis
```

### 2. Run backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

export DATABASE_URL=postgresql+psycopg://hr_user:hr_password@localhost:5432/hr_support
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Use `localhost` (not `postgres`) in `DATABASE_URL` when running the backend outside Docker.

Verify:

```bash
curl http://localhost:8000/api/health
curl http://localhost:8000/api/health/ready
```

### 3. Run frontend (optional)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 — Vite proxies `/api` requests to port 8000.

## Docker services

| Service | Port | Purpose |
|---------|------|---------|
| `app` | 8080 → 80 | nginx + FastAPI |
| `postgres` | 5432 | App database |
| `redis` | 6379 | Job queue (future phases) |

## Logs

```bash
docker compose logs -f app
docker compose logs -f postgres
```

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `404` on `/api/*` via Docker | Rebuild: `docker compose up -d --build app` |
| Database not connected | Check `docker compose logs postgres app` |
| Port 8080 in use | Change the host port in `docker-compose.yml` or stop the conflicting process |
| LangSmith not tracing | Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` in `.env`, then restart the app |

## Project layout

```
backend/          FastAPI + LangGraph agents
frontend/         Vite + React UI
docker/           nginx config
scripts/          Container startup scripts
design.md         System design document
```

## Phase 0 scope

Currently implemented:

- Health and readiness endpoints
- PostgreSQL session storage
- Mock employee (HRIS) service
- LangGraph passthrough agent workflow
- LangSmith tracing configuration
- Docker packaging (frontend + backend)

Not yet implemented (later phases): RAG, AWS Textract/Bedrock, MongoDB Atlas Vector Search, automated HR flows.
