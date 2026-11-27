# ResolveAI – Agentic AI IT Support System

ResolveAI is a two-day MVP project for AI-assisted employee IT support. The planned product will combine retrieval-augmented generation, a LangGraph agent, and ticket management. Phase 1 currently provides the working full-stack foundation only: a React frontend, a FastAPI backend, CORS, and a connected health check.

## Prerequisites (Windows)

- Python 3.11+
- Node.js 20+
- Git
- VS Code (recommended)

## Setup

From PowerShell at the repository root:

```powershell
Copy-Item .env.example .env

py -3.11 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt

cd frontend
npm install
cd ..
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` for the current terminal session, then activate again.

## Run the application

Open two PowerShell terminals.

Terminal 1 — backend:

```powershell
.\backend\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --app-dir backend
```

Terminal 2 — frontend:

```powershell
cd frontend
npm run dev
```

Open the Vite URL shown in the terminal, usually `http://localhost:5173`. The page displays “Backend connected” when the browser successfully calls `GET http://127.0.0.1:8000/api/health`.

Useful URLs:

- API health: `http://127.0.0.1:8000/api/health`
- Swagger docs: `http://127.0.0.1:8000/docs`
- Frontend: `http://localhost:5173`

## Current structure

```text
ResolveAI/
├── backend/
│   ├── app/
│   │   ├── api/routes.py
│   │   └── main.py
│   ├── requirements.txt
│   └── .venv/                 # local, ignored
├── frontend/
│   ├── src/App.jsx
│   ├── src/App.css
│   ├── package.json
│   └── tailwind.config.js
├── .env.example
├── .gitignore
├── AGENTS.md
└── README.md
```

## Implementation decisions

- Tailwind 3.4 is used for a predictable Vite setup and beginner-friendly configuration.
- The backend uses a small `app.api.routes` module so future routes can be added without making `main.py` a monolith.
- CORS allows both common local Vite origins (`localhost` and `127.0.0.1`) and can be overridden with `FRONTEND_ORIGINS`.
- Only dependencies required by this foundation phase are installed. AI/RAG dependencies will be added when their phases begin to keep the two-day MVP setup fast and reliable.
- Gemini keys are represented only as placeholders; no API key is required to run Phase 1.

## Not implemented yet

RAG ingestion, PDF parsing, embeddings, ChromaDB, Gemini calls, LangChain/LangGraph workflows, authentication, SQLite tickets, and production deployment are intentionally deferred to later phases.

