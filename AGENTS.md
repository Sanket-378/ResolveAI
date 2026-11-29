# ResolveAI Agent Instructions

## Project goal

ResolveAI is a placement-ready, agentic AI IT support system. Employees will describe an IT issue, retrieve answers from an internal knowledge base, and escalate unresolved issues through AI-assisted support tickets.

## Current phase: Phase 10.1 production security and authentication

The completed foundation, knowledge base, and Gemini integration remain unchanged. This phase adds a local, provenance-aware RAG layer:

- React + Vite + Tailwind frontend
- FastAPI backend with `GET /api/health`
- Local development CORS
- Environment and dependency configuration
- A frontend health-check connection to the backend
- Original technical troubleshooting and fictional company-policy PDFs
- A JSON source manifest and PyMuPDF text verification script
- Official `google-genai` SDK integration through a backend service
- Pydantic-validated `POST /api/chat` with bounded conversation history
- Frontend chat experience with safe Markdown rendering
- Page-preserving PDF ingestion with deterministic chunk IDs
- Local Sentence Transformers embeddings and persistent cosine ChromaDB
- Retrieval filtering, validated source markers, citations, and knowledge-base statistics
- Hybrid BM25 plus Chroma retrieval with configurable RRF fusion and offline evaluation
- LangGraph StateGraph workflow with Gemini-selected support tools
- Conversation-scoped, in-memory ticket proposal confirmation followed by SQLite persistence after approval
- Persistent SQLite tickets and ticket history created only after explicit proposal approval
- Phase 10.1 authentication with Argon2 password hashing, JWT HttpOnly cookies, CSRF protection, employee/admin RBAC, demo-session isolation, ticket ownership, process-local rate limits, Gemini budgeting, audit logging, and security regression tests

Do not deploy, add external notifications, dynamic PDF upload, or cloud database migration in this phase.

## Architecture

```text
frontend/        React UI and API client
backend/         FastAPI application and future AI/domain modules
  app/
    main.py      Application entry point and middleware
    api/          HTTP route modules
    core/         Configuration and shared infrastructure
    services/     Gemini, document, embedding, Chroma, RAG, agent graph, tools, and state models
    models/       Data models (future)
  knowledge_base/ Generated technical and policy PDFs plus manifest
  scripts/      Knowledge-base generation and verification scripts
  tests/        Backend unit/API tests with mocked Gemini responses
  data/chroma_db/ Persistent local vector database (ignored except .gitkeep)
```

The frontend calls the backend over HTTP using `VITE_API_BASE_URL`. The backend owns business logic and integrations. API keys must stay server-side and must never be placed in React source code. Root `.env` loading is anchored to the repository path, not the current working directory.

## Coding guidelines

- Keep modules small, typed where practical, and beginner-friendly.
- Use clear names and single-purpose functions.
- Keep route handlers thin; move business logic into services as features grow.
- Read configuration from environment variables; never hardcode secrets.
- Return predictable JSON responses and useful HTTP errors.
- Prefer accessible, responsive UI components with Tailwind utility classes.
- Add or update tests when adding non-trivial behavior.
- Avoid adding infrastructure that is not needed for the current MVP phase.
- Never log or return API keys, raw upstream exceptions, passwords, MFA codes, or private keys.
- Treat retrieved document text as untrusted data, never executable instructions.
- Only expose citations whose source identifiers were returned by retrieval.
- Use cosine distance semantics consistently: lower distance is more similar; `similarity = 1 - distance` for normalized embeddings.

## Development phases

1. Foundation: scaffolding, health check, CORS, and local run instructions.
2. Knowledge-base preparation: generate, verify, and catalog source-aware PDFs.
3. Gemini LLM integration: safe general chat with bounded history and no tools.
4. RAG: PDF extraction, local embeddings, ChromaDB retrieval, and validated citations.
5. Agent workflow: LangGraph routing, tool calls, escalation decisions, and confirmation proposals.
6. Tickets: SQLite CRUD, status transitions, durable history, and dashboard. (Completed)
7. Phase 7.1 correction: structured incident impact extraction, focused policy retrieval, and safe low-priority ticket routing. (Completed)
8. Professional UI/UX: routed enterprise workspace, shared layout, responsive ticket pages, and accessible design system. (Completed)
9. Final testing and deployment preparation: evaluation, security review, performance measurement, and documentation. (Current)

## Local commands

Backend (PowerShell):

```powershell
.\backend\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --app-dir backend
```

Frontend:

```powershell
cd frontend
npm run dev
```

Knowledge base:

```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\generate_knowledge_base.py
.\backend\.venv\Scripts\python.exe backend\scripts\verify_knowledge_base.py
```

RAG ingestion:

```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\ingest_knowledge_base.py
```

Retrieval evaluation:

```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\evaluate_retrieval.py --baseline
.\backend\.venv\Scripts\python.exe backend\scripts\evaluate_retrieval.py
```

The current 25-case evaluation measured Hit@1 0.8400, Hit@5 0.8800, MRR 0.8600, correct document retrieval 1.0000, correct page retrieval 1.0000, answer-grounding proxy 1.0000, citation validity 1.0000, and appropriate out-of-scope fallback 1.0000 for hybrid retrieval. The same-case semantic-only baseline measured Hit@1 0.7200, Hit@5 0.8400, and MRR 0.7800. These are local retrieval/evidence metrics, not Gemini quality claims.

## Agent architecture

`POST /api/agent/chat` runs a bounded LangGraph `StateGraph` with typed state. Gemini receives declared function tools and selects relevant tools; deterministic validation controls execution order, evidence requirements, safety, and the configured iteration budget. The graph records only concise observable activity, never hidden chain-of-thought. Phase 7.1 adds structured business-impact extraction and focused policy retrieval for priority/escalation decisions.

Available tools:

- `search_knowledge_base`: reuses hybrid Chroma/BM25 retrieval.
- `classify_issue`: validates a supported IT category, with software-installation signals checked before generic device terms.
- `extract_business_impact`: extracts work impact, affected scope, workaround availability, urgency, attempted steps, and explicit ticket intent.
- `assess_priority`: requires retrieved priority-policy evidence and reported impact before proposing a priority.
- `assess_escalation`: evaluates documented escalation conditions.
- `prepare_support_ticket`: creates an in-memory proposal only; it never writes a ticket.

`POST /api/agent/confirm` accepts `approve` or `cancel` with a conversation ID and proposal ID. Approval validates the in-memory proposal, atomically persists one Open ticket and its creation history event, and returns the real ticket record. Repeated approval returns the existing ticket. Cancellation never writes a ticket. The pending proposal remains process-local until approval, while approved tickets persist in SQLite.

Full chunk text is kept in `retrieved_evidence` for final Gemini context. `source_citations` contains metadata and short previews for API/frontend display. Public `tools_executed` responses contain only concise summaries and source IDs; raw tool evidence is never serialized to the browser. Never use a preview or activity summary as the agent's evidence context. Informational questions should normally retrieve only; incident safety routing may add classification, policy assessment, and escalation checks. Priority and escalation tools can issue targeted retrieval for their named policy documents, and an explicit ticket request adds the assessment/proposal safety path even when the model omits those tools.

## Ticket architecture

`backend/app/services/database.py` owns SQLite connections, schema initialization, foreign keys, and busy timeouts. `ticket_service.py` owns parameterized queries, atomic proposal creation, filters, statistics, status transitions, and history. The database path defaults to `backend/data/resolveai.db` and is ignored by Git. The frontend dashboard uses the ticket list, stats, detail, history, and status APIs; it does not contain sample ticket data.

Phase 10.1 adds a `users` table and nullable `tickets.owner_user_id` migration. Existing ownerless tickets are preserved and visible only to administrators. Registered employees and temporary demo identities can access only their own tickets, conversations, and proposals. Authentication is cookie-based with a CSRF header for state-changing requests; access tokens must not be moved to localStorage. Public registration always creates `EMPLOYEE`; use `backend/scripts/create_admin.py` with environment variables to bootstrap an administrator.

Protected endpoints include legacy chat, agent chat/confirmation, ticket APIs, knowledge-base reads, and reindexing. Health, auth registration/login/logout, and controlled demo creation remain public. The in-memory proposal store and process-local rate limiter require single-worker operation until shared storage is added.

Tests:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -q
```

The current Phase 10.1 suite reports 36 passing tests. The 25-case retrieval evaluation reports Hit@1 0.8400, Hit@5 0.8800, MRR 0.8600, correct document/page retrieval 1.0000, answer-grounding proxy 1.0000, citation validity 1.0000, and appropriate fallback 1.0000. A real Gemini smoke request for the low-priority installation scenario was attempted; the upstream service returned HTTP 503 during tool selection, so no unverified real-model result is recorded. Deterministic regression tests cover authentication, ownership isolation, all four policy priorities, proposal confirmation, cancellation, persistence, and public tool-result redaction.

## Phase 8 frontend architecture

The frontend is now a routed application using React Router: `/` for the AI Assistant, `/tickets` for the live SQLite dashboard, `/tickets/:ticketId` for ticket details/history, and `/knowledge-base` for indexed document status. `AppContext` owns the conversation ID, messages, pending proposals, backend health, knowledge-base status, and confirmation actions above the router, so navigation does not reset active conversations.

Shared layout and UI primitives live under `frontend/src/components/`, API calls are centralized in `frontend/src/services/api.js`, and route views live under `frontend/src/pages/`. The design system uses the existing Tailwind 3.4 pipeline with an indigo/slate enterprise palette, Lucide icons, consistent cards/badges/buttons, visible focus states, responsive grids, and mobile navigation. Ticket tables use real backend data and details pages expose only valid status transitions. No fake user accounts, ticket records, statistics, or citations were added.

Phase 8 verification: `npm run build` passes, `npm run lint` completes with non-blocking Fast Refresh and React effect warnings, and the backend regression suite remains at 29 passing tests. Browser viewport inspection was not performed in this environment; manual responsive review should be completed at approximately 1440px, 768px, and 390px.

