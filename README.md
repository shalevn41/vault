# Vault

Closed enterprise knowledge assistant. Employees ask questions in chat and get answers grounded only in their organization's approved documents — the knowledge base itself stays hidden. Multi-tenant, self-hostable, Hebrew-first with full RTL support.

## Stack

FastAPI (Python 3.11) · PostgreSQL 16 · Qdrant · OpenAI (`gpt-4.1-mini` + `text-embedding-3-large`) · React 18 + Vite + Tailwind · Docker Compose

## Getting started

```bash
cp .env.example .env   # then fill in the values
docker compose up -d
```

Verify:

```bash
docker compose ps                       # both services should be "healthy"
curl http://localhost:6335/healthz      # Qdrant health
```

Qdrant dashboard: http://localhost:6335/dashboard

## Backend (dev)

```bash
cd backend
.venv/bin/alembic upgrade head        # apply migrations
.venv/bin/python -m app.seed          # create super_admin from .env
.venv/bin/uvicorn app.main:app --reload --port 8000
```

API docs (Swagger): http://localhost:8000/api/docs

Generate the 8 fictional Hebrew demo documents (invented content, no real UPS material):

```bash
.venv/bin/python scripts/generate_demo_docs.py   # writes into ../demo_docs/
```

> Note: Qdrant is exposed on host ports 6335 (REST) / 6336 (gRPC) because 6333/6334 are used by another local project. Inside the compose network it is still `qdrant:6333`.

## Frontend (dev)

```bash
cd frontend
npm install
npm run dev
```

Opens on http://localhost:5190 (fixed port — 5173 is taken by another local project). The dev server proxies `/api` to the backend on 8000, so the frontend uses relative API paths in both dev and Docker.

## Full stack (Docker)

```bash
docker compose up -d --build
```

- App: http://localhost:8080
- API (direct): http://localhost:8000/api/docs

Migrations and the super_admin seed run automatically on backend startup.

Load the demo organization (needs `OPENAI_API_KEY` — ingests documents and generates sample answers):

```bash
docker compose exec backend python scripts/seed_demo.py
```

## Build status

| Phase | Scope | Status |
|---|---|---|
| 0 | Repo init, docker-compose (postgres + qdrant), .env.example | ✅ |
| 1 | Backend core: FastAPI, models, migrations, auth | ✅ |
| 2 | Orgs & users CRUD, audit log, org isolation | ✅ |
| 3 | Document pipeline: upload → parse → chunk → embed | ✅ |
| 4 | Chat: RAG query, conversations, low-confidence handling | ✅ |
| 5 | Frontend: login, chat, documents, analytics, users, orgs | ✅ |
| 6 | Analytics, feedback, demo seed, full compose | ✅ |
