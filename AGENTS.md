# ResolveAI Agent Instructions

## Project goal

ResolveAI is a placement-ready, agentic AI IT support system. Employees will describe an IT issue, retrieve answers from an internal knowledge base, and escalate unresolved issues through AI-assisted support tickets.

## Current phase: foundation MVP

This phase intentionally includes only the project foundation:

- React + Vite + Tailwind frontend
- FastAPI backend with `GET /api/health`
- Local development CORS
- Environment and dependency configuration
- A frontend health-check connection to the backend

Do not implement RAG, agentic workflows, authentication, or ticket management until their planned phases begin.

## Architecture

```text
frontend/        React UI and API client
backend/         FastAPI application and future AI/domain modules
  app/
    main.py      Application entry point and middleware
    api/          HTTP route modules
    core/         Configuration and shared infrastructure
    services/     Business services (future)
    models/       Data models (future)
  data/          Local development data (future)
```

The frontend calls the backend over HTTP using `VITE_API_BASE_URL`. The backend owns business logic and integrations. API keys must stay server-side and must never be placed in React source code.

## Coding guidelines

- Keep modules small, typed where practical, and beginner-friendly.
- Use clear names and single-purpose functions.
- Keep route handlers thin; move business logic into services as features grow.
- Read configuration from environment variables; never hardcode secrets.
- Return predictable JSON responses and useful HTTP errors.
- Prefer accessible, responsive UI components with Tailwind utility classes.
- Add or update tests when adding non-trivial behavior.
- Avoid adding infrastructure that is not needed for the current MVP phase.

## Development phases

1. Foundation: scaffolding, health check, CORS, and local run instructions.
2. Knowledge ingestion: PDF extraction with PyMuPDF, chunking, embeddings, and ChromaDB.
3. RAG chat: grounded answers using LangChain and Gemini.
4. Agent workflow: LangGraph routing, tool calls, and escalation decisions.
5. Tickets: SQLite CRUD, ticket status updates, and agent tools.
6. Product polish: validation, observability, tests, security review, and deployment notes.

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

