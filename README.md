# Vault

**A closed enterprise knowledge assistant.** Employees ask questions in chat and get answers grounded only in their own organization's approved documents — the knowledge base itself is never browsable. Multi-tenant, self-hostable, Hebrew-first with full RTL support.

Built as an internal alternative to Microsoft Copilot Notebooks, with four properties Copilot does not offer: users can query but never see or edit the knowledge base, every question is logged for analytics, permissions are role-based with complete isolation between organizations, and the whole stack runs inside the customer's own infrastructure so no data leaves.

---

## What makes it interesting

Four design decisions worth reading the code for:

**Organization isolation goes through a single seam.** Every org-scoped request derives `org_id` from the caller's JWT via one dependency ([`get_current_org_id`](backend/app/deps.py)) — never from a request body or query string, so an endpoint physically cannot forget to scope itself. It also re-checks that the organization is still active on every request, because an access token issued before a suspension would otherwise keep working until it expired. Enforcement was verified across all 16 role × endpoint combinations.

**A missing answer is a feature, not an error.** When the best vector match scores below 0.35, the assistant replies `לא מצאתי תשובה לכך בנהלים` and the message is still logged with its real confidence — no model call is made at all. Those rows feed the "failed questions" report, which is how an organization discovers what its documentation does not cover.

**Pairing a failed answer back to its question needs `LAG`, not timestamps.** A question and its answer are written in one transaction, and PostgreSQL's `now()` returns transaction start time — so both rows carry an *identical* `created_at`. The analytics query walks `LAG(content) OVER (PARTITION BY conversation_id ORDER BY id)` instead ([`analytics.py`](backend/app/api/analytics.py)).

**Cross-organization access returns 404, not 403.** Asking for a document or user belonging to another organization reports "not found" rather than "forbidden", so the response never confirms that the id exists at all.

---

## Architecture

```mermaid
flowchart LR
    B[Browser<br/>React + Vite] --> N[nginx<br/>static + /api proxy]
    N --> A[FastAPI]
    A --> P[(PostgreSQL 16<br/>orgs · users · docs<br/>messages · audit log)]
    A --> Q[(Qdrant<br/>one collection<br/>filtered by org_id)]
    A --> O[OpenAI<br/>embeddings + chat]
```

**Ingestion:** PDF/DOCX → text → ~600-token chunks with 100-token overlap on paragraph boundaries → `text-embedding-3-large` → Qdrant, tagged with `org_id`. Runs as a background task so the upload returns immediately with a `processing` status.

**Query:** embed the question → Qdrant top-6 filtered by `org_id` → below threshold, answer "not found"; otherwise `gpt-4.1-mini` answers strictly from the retrieved context and cites document titles. Every message is stored with its retrieved chunk ids, confidence and latency.

---

## Roles

| Role | Scope | Can do |
|---|---|---|
| `super_admin` | Global (`org_id IS NULL`) | Create/suspend organizations, manage users in any organization |
| `org_admin` | Own organization | Manage users, assign roles up to editor, view analytics |
| `editor` | Own organization | Upload/replace/delete documents, chat, view analytics |
| `viewer` | Own organization | Chat only — cannot see the document list or analytics |

There is no self-signup anywhere; accounts are created by administrators. Every administrative action and document change is written to an audit log, which is also why deleting a user with history returns `409` and directs you to deactivate instead — removing the actor would break the accountability chain.

---

## Running it

Requires Docker and an OpenAI API key.

```bash
cp .env.example .env      # fill in OPENAI_API_KEY, JWT_SECRET, POSTGRES_PASSWORD, SUPER_ADMIN_*
docker compose up -d --build
```

The app is at **http://localhost:8080**. Migrations and the initial `super_admin` are applied automatically on backend startup.

Load the demo organization — eight fictional Hebrew import procedures, one user per role, and a sample chat history so the analytics screen has data:

```bash
docker compose exec backend python scripts/seed_demo.py
```

| Demo account | Password | Sees |
|---|---|---|
| `admin@globallogistics.demo` | `DemoAdmin123` | Chat, users, analytics |
| `editor@globallogistics.demo` | `DemoEditor123` | Chat, documents, analytics |
| `viewer@globallogistics.demo` | `DemoViewer123` | Chat only |

---

## Code map

| Path | What lives there |
|---|---|
| `backend/app/api/` | Route handlers — one module per resource |
| `backend/app/deps.py` | Auth and the org-isolation dependency |
| `backend/app/services/` | Parsing, chunking, embeddings, vector store, LLM, ingestion, audit |
| `backend/app/models.py` | SQLAlchemy models for all seven tables |
| `backend/scripts/` | Demo document generator and demo org seeder |
| `frontend/src/pages/` | Login, Chat, Documents, Users, Organizations, Analytics |
| `frontend/src/lib/nav.ts` | Single source of truth for navigation *and* route guards |
| `demo_docs/` | Eight fictional Hebrew procedures (invented content) |

---

## Design language

"Dark Vault" — near-black surfaces (`#050507` / `#0C0C10`), a single electric-lime accent (`#CCFF00`) spent only on the primary action, the active nav item and the answer-card confidence bar, and Heebo for Hebrew display type. The signature element is the chat answer card: source chips plus a thin lime bar whose length reflects retrieval confidence. Everything else stays quiet.

---

## Local development

```bash
cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
cd frontend && npm install && npm run dev     # http://localhost:5190
```

The frontend calls a relative `/api/v1`, proxied by Vite in development and by nginx in the image — same-origin in both, so CORS never enters the picture.

> Host ports are offset from the defaults (`5433` for Postgres, `6335/6336` for Qdrant, `5190` for Vite) to avoid colliding with other services on the development machine. Inside the compose network the standard ports are used.

---

## Not built (deliberately)

SSO/Azure AD, Teams and WhatsApp bots, billing, SharePoint sync, streaming responses, a document version history UI, and a multi-language UI toggle — the model already answers in the language it was asked in.

## License

MIT — see [LICENSE](LICENSE).
