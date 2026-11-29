# ResolveAI – Agentic AI-Powered Enterprise IT Support System

ResolveAI is a local demonstration application for employee IT support. An employee can describe an IT problem, receive troubleshooting guidance grounded in a local knowledge base, and prepare a support ticket when human help is needed.

Unlike a traditional chatbot, ResolveAI combines document retrieval, Gemini, LangGraph tools, policy-based priority assessment, human approval, and persistent SQLite tickets. It is a placement portfolio project, not a production enterprise helpdesk.

> The TechNova Solutions company policies in this repository are fictional demonstration documents. They are not official policies.

## Table of contents

- [Overview](#overview)
- [Problem statement](#problem-statement)
- [Proposed solution](#proposed-solution)
- [How it works](#how-it-works)
- [Technology stack](#technology-stack)
- [AI concepts used](#ai-concepts-used)
- [Features](#features)
- [Application pages](#application-pages)
- [RAG implementation](#rag-implementation)
- [Agentic AI implementation](#agentic-ai-implementation)
- [Knowledge base](#knowledge-base)
- [Ticket management system](#ticket-management-system)
- [Project structure](#project-structure)
- [Installation and setup](#installation-and-setup)
- [API endpoints](#api-endpoints)
- [Phase 10.1 security](#phase-101-security)
- [Application Screenshots](#application-screenshots)
- [Testing and evaluation](#testing-and-evaluation)
- [Advantages](#advantages)
- [Current limitations](#current-limitations)
- [Future enhancements](#future-enhancements)
- [Conclusion](#conclusion)

## Overview

IT support requests often require repeated troubleshooting questions, document searches, and manual priority decisions. ResolveAI puts these activities into one simple workspace.

Users can ask about VPN, Wi-Fi, printers, email, browsers, operating systems, and software. They can also ask about the fictional policies included in the knowledge base. If an issue needs human support, the system prepares a structured ticket proposal and saves it only after explicit user approval.

The knowledge base contains 15 PDFs: 10 technical documents and 5 fictional TechNova Solutions policy documents. The current index contains 78 chunks and 384-dimensional embeddings.

## Problem statement

Employees often need help with everyday IT problems but may not know which troubleshooting guide to use or how urgent their issue is. Support teams then spend time collecting the same information, checking policies, and creating tickets manually.

Traditional chatbots can answer questions, but they may not use the organization’s documents, explain where an answer came from, assess business impact, or safely manage the next support action.

## Proposed solution

ResolveAI gives employees one guided support workspace. It searches a local knowledge base, asks Gemini to explain relevant evidence in simple language, uses LangGraph tools for structured support decisions, and creates a ticket proposal only after enough impact information is available.

The backend keeps important actions controlled: retrieved documents are treated as untrusted evidence, ticket creation is outside the language model, and a user must explicitly approve a proposal before SQLite persistence.

## How it works

### Retrieval-Augmented Generation

RAG means Retrieval-Augmented Generation. Before Gemini writes a grounded answer, ResolveAI searches the local PDF collection. It uses semantic search, BM25 keyword search, and Reciprocal Rank Fusion (RRF) to select relevant evidence. Gemini receives the evidence and may cite only valid retrieved source identifiers.

### Agent workflow

The bounded LangGraph workflow can select these validated tools:

1. Search the knowledge base.
2. Classify the issue.
3. Extract business impact and affected scope.
4. Assess priority from retrieved policy evidence.
5. Assess escalation from retrieved policy evidence.
6. Prepare a ticket proposal awaiting confirmation.

The model cannot directly create a ticket. The backend validates the proposal and the approval request before writing to SQLite.

### Illustrative outage workflow

For the request:

> “Our company VPN is down for all employees, and nobody can access internal applications.”

ResolveAI is designed to understand the issue, retrieve technical and policy evidence, classify it as network/connectivity, assess Critical priority, identify the 15-minute response target, recommend escalation, prepare a proposal, request approval, and save the approved ticket.

The priority, proposal, and SQLite parts are covered by automated tests. A successful real Gemini end-to-end run was unavailable during final testing because the upstream tool-selection request returned HTTP 503.

```mermaid
flowchart LR
  User[Employee] --> UI[React frontend]
  UI --> API[FastAPI]
  API --> Agent[LangGraph agent]
  Agent --> Gemini[Google Gemini]
  Agent --> RAG[Hybrid RAG]
  RAG --> Chroma[(ChromaDB)]
  RAG --> BM25[BM25]
  RAG --> PDFs[15 PDFs]
  Agent --> Proposal[Ticket proposal]
  Proposal --> Confirm{Human approval}
  Confirm -->|Approved| SQLite[(SQLite)]
  Confirm -->|Cancelled| End[No ticket]
```

## Technology stack

| Technology | Purpose |
|---|---|
| React, Vite | Interactive frontend and fast local development. |
| Tailwind CSS | Responsive styling and consistent design utilities. |
| React Router | Separate Assistant, Tickets, Details, and Knowledge Base pages. |
| Lucide React | Accessible interface icons. |
| Python 3.11, FastAPI | Typed backend APIs and Swagger documentation. |
| Google Gemini | Natural-language responses and agent tool selection. |
| LangChain, LangGraph | Document splitting/integration and bounded agent workflow. |
| ChromaDB | Persistent local vector storage. |
| Sentence Transformers | Local `all-MiniLM-L6-v2` embeddings. |
| PyMuPDF, ReportLab | PDF extraction, verification, and generation. |
| BM25, RRF | Keyword retrieval and semantic/lexical ranking fusion. |
| SQLite | Persistent approved tickets and ticket history. |

## AI concepts used

| Concept | Simple meaning | Use in ResolveAI |
|---|---|---|
| Generative AI | AI that creates new text or other content from instructions. | Generates troubleshooting explanations and support responses. |
| Large Language Model (LLM) | A model trained to understand and produce human language. | Gemini understands the employee’s request and writes the final response. |
| Prompt engineering | Writing clear instructions and context for an AI model. | System instructions define safe IT-support behavior, citations, and confirmation rules. |
| RAG | Giving an LLM relevant external information before it answers. | Retrieves text from the local PDF knowledge base before Gemini responds. |
| Text embeddings | Numeric representations of text meaning. | Converts PDF chunks and user questions into vectors for similarity search. |
| Vector database | A database that stores and searches vectors. | ChromaDB persists the local document embeddings. |
| Semantic search | Search based on meaning, not only exact words. | Finds related troubleshooting text even when wording differs. |
| BM25 keyword search | A classic search method that scores matching words. | Finds exact terms such as product names, priority names, and response times. |
| Hybrid search | Combining more than one search method. | Combines Chroma semantic results with BM25 results. |
| Reciprocal Rank Fusion (RRF) | A method for combining ranked result lists. | Produces one ranking from semantic and keyword candidate rankings. |
| Agentic AI | AI that can decide which approved actions or tools are useful. | The LangGraph workflow selects retrieval, classification, priority, escalation, and proposal tools. |
| LLM tool calling | Letting an LLM request a named function with structured arguments. | Gemini can select declared support tools; the backend validates and executes them. |
| LangChain | A library with components for LLM and document workflows. | Provides text splitting and integrations used by the RAG services. |
| LangGraph | A library for stateful, conditional LLM workflows. | Controls agent state, tool execution, iteration limits, and final responses. |
| Human-in-the-loop | Keeping a person responsible for an important decision. | A user must approve a ticket proposal before it is saved. |

## Features

- Document-grounded troubleshooting with source titles and page numbers.
- Technical and fictional policy retrieval.
- Hybrid semantic and keyword search.
- LangGraph agent activity and validated tool execution.
- Business-impact extraction and four policy priorities.
- Human approval or cancellation before ticket creation.
- Persistent SQLite tickets with duplicate prevention and history.
- Search, filters, statistics, status transitions, and ticket details.
- Responsive routed frontend with loading, error, and empty states.

## Application pages

| Page | Route | Purpose |
|---|---|---|
| AI Assistant | `/` | Chat, citations, activity, and ticket proposals. |
| Support Tickets | `/tickets` | Live ticket statistics, search, filters, and table. |
| Ticket Details | `/tickets/:ticketId` | Full ticket, citations, history, and status updates. |
| Knowledge Base | `/knowledge-base` | Indexed document and embedding information. |

Conversation state is stored above the router so navigation preserves the current session and pending proposal.

## RAG implementation

ResolveAI’s RAG pipeline prepares evidence before asking Gemini to answer:

1. **Collect PDFs:** The 15 repository PDFs are divided into technical and fictional policy folders.
2. **Extract text:** PyMuPDF reads each PDF page separately, preserving page numbers.
3. **Clean and split:** Text is cleaned and split with `RecursiveCharacterTextSplitter` using an 800-character chunk size and 150-character overlap.
4. **Create embeddings:** `sentence-transformers/all-MiniLM-L6-v2` creates normalized 384-dimensional vectors locally.
5. **Store data:** ChromaDB stores chunk text, embeddings, and metadata in `backend/data/chroma_db/` using cosine distance.
6. **Build keyword search:** BM25 indexes document titles, categories, headings, and chunk text.
7. **Retrieve candidates:** ResolveAI retrieves up to 15 semantic candidates and 15 BM25 candidates, then uses RRF with `RRF_K=60`.
8. **Filter evidence:** The default final retrieval count is 5 and the configurable cosine distance threshold is `RAG_MAX_DISTANCE=0.65`.
9. **Build context:** Full chunk text is sent internally to Gemini. Short previews are used only for frontend source cards.
10. **Generate and cite:** Gemini answers from relevant evidence and citations are validated against actual source IDs and page metadata.

Current implementation values:

| Setting | Value |
|---|---|
| Documents | 15 PDFs |
| Indexed chunks | 78 |
| Embedding model | `sentence-transformers/all-MiniLM-L6-v2` |
| Embedding dimensions | 384 |
| Chunk size | 800 characters |
| Chunk overlap | 150 characters |
| Final retrieval count | 5 |
| Semantic/BM25 candidate limit | 15 each |
| RRF constant | 60 |
| Distance metric | Cosine |

```mermaid
flowchart LR
  PDFs[Technical and policy PDFs] --> Extract[PyMuPDF page extraction]
  Extract --> Split[800-char chunks, 150-char overlap]
  Split --> Embed[MiniLM embeddings, 384 dimensions]
  Embed --> Store[(Persistent ChromaDB)]
  Split --> Lexical[BM25 index]
  Question[User question] --> Query[Question embedding and tokens]
  Query --> Store
  Query --> Lexical
  Store --> RRF[Reciprocal Rank Fusion]
  Lexical --> RRF
  RRF --> Evidence[Top 5 evidence chunks]
  Evidence --> Gemini[Gemini response with validated citations]
```

## Agentic AI implementation

Gemini and LangGraph have different responsibilities. Gemini interprets the request and selects from declared tools. LangGraph stores the workflow state, routes execution, applies iteration limits, and sends tool arguments to validated backend functions. The backend—not Gemini—controls authorization and ticket persistence.

### Actual agent tools

| Tool | Purpose |
|---|---|
| `search_knowledge_base` | Retrieves technical and policy evidence using the existing hybrid RAG service. |
| `classify_issue` | Assigns a supported category such as network, software, account, hardware, or email. |
| `extract_business_impact` | Extracts affected users, work blockage, workaround availability, urgency, and ticket intent. |
| `assess_priority` | Uses retrieved Ticket Priority Guidelines evidence and reported impact. |
| `assess_escalation` | Uses retrieved Ticket Escalation Policy evidence to decide whether support escalation is needed. |
| `prepare_support_ticket` | Creates an in-memory proposal awaiting explicit user confirmation. |

The agent can use only the declared tools, continues within a configured maximum iteration count, and should retrieve task-specific policy evidence when the initial results do not include the required policy. Informational questions normally use retrieval without unnecessary ticket tools. Incident reports can use classification, impact, priority, escalation, and proposal tools.

```mermaid
flowchart TD
  Start[User request] --> Decide[Gemini tool selection]
  Decide --> Search[Search knowledge base]
  Search --> Incident{Actual incident?}
  Incident -->|No| Answer[Grounded or general response]
  Incident -->|Yes| Classify[Classify issue]
  Classify --> Impact[Extract business impact]
  Impact --> Priority[Assess policy-based priority]
  Priority --> Escalate[Assess escalation]
  Escalate --> Proposal[Prepare ticket proposal]
  Proposal --> Confirm{Explicit user approval?}
  Confirm -->|Cancel| Cancel[Cancel proposal]
  Confirm -->|Approve| Persist[Controlled SQLite creation]
  Persist --> Answer
```

## Knowledge base

The knowledge base is a local demonstration collection. The technical PDFs are original generated summaries and are **not official vendor documentation**. The fictional policy PDFs are clearly labeled as TechNova Solutions demonstration policies.

### Technical troubleshooting documents

| PDF | Purpose |
|---|---|
| `Windows_Troubleshooting.pdf` | Common Windows work, startup, update, and application problems. |
| `WiFi_Connectivity.pdf` | Wi-Fi connection, authentication, and network diagnosis. |
| `VPN_Troubleshooting.pdf` | VPN sign-in, tunnel, network, and escalation checks. |
| `Slow_Computer_Fixes.pdf` | Safe performance checks for slow computers. |
| `Printer_Troubleshooting.pdf` | Printer connection, queue, driver, and workaround checks. |
| `Outlook_Email_Issues.pdf` | Outlook send/receive, sync, profile, and mailbox checks. |
| `Microsoft_Teams_Issues.pdf` | Teams sign-in, calling, meeting, and connectivity checks. |
| `Software_Installation.pdf` | Approved software installation, permissions, licensing, and escalation guidance. |
| `Linux_Troubleshooting.pdf` | Beginner-friendly Linux workstation troubleshooting. |
| `Browser_Troubleshooting.pdf` | Browser page errors, login loops, cache, extensions, and safety checks. |

### Fictional company policy documents

| PDF | Purpose |
|---|---|
| `Company_IT_Policy.pdf` | Fictional IT support scope, safe handling, and confirmation expectations. |
| `Password_Reset_Policy.pdf` | Fictional identity verification, password recovery, and security escalation rules. |
| `Ticket_Escalation_Policy.pdf` | Fictional rules for escalation and support-team routing. |
| `Ticket_Priority_Guidelines.pdf` | Fictional definitions and initial response targets for four priorities. |
| `Employee_IT_Onboarding.pdf` | Fictional onboarding access, equipment, and support guidance. |

The source manifest records document IDs, categories, source references, and the fictional-policy indicator.

## Ticket management system

Tickets are not created merely because Gemini suggests them. The workflow is:

1. The agent prepares a proposal with the issue, category, impact, priority, target, escalation, troubleshooting, and citations.
2. The frontend displays the proposal and asks the user to approve or cancel it.
3. The backend validates the conversation ID and proposal ID outside the LLM.
4. Approval performs an atomic SQLite transaction, generates a unique ID such as `RES-0001`, inserts an Open ticket, and records a history event.
5. Repeated approval returns the existing ticket instead of creating a duplicate.
6. Cancellation does not insert a ticket and prevents later approval of that proposal.

The dashboard supports search, priority/status/category filters, pagination, statistics, ticket details, status updates, and chronological history.

### Ticket priorities

| Priority | Meaning | Initial response target |
|---|---|---|
| Critical | Company-wide service outage | 15 minutes |
| High | Employee cannot perform essential work | 1 hour |
| Medium | Partial disruption with a workaround | 4 hours |
| Low | General request or non-urgent issue | 24 hours |

### Ticket statuses and transitions

The five statuses are **Open**, **In Progress**, **Pending**, **Resolved**, and **Closed**. Closed is terminal in the current implementation.

```mermaid
stateDiagram-v2
  [*] --> Open
  Open --> InProgress: assign/start work
  InProgress --> Pending: waiting for information
  InProgress --> Resolved: fix completed
  Pending --> InProgress: work resumes
  Pending --> Resolved: fix completed
  Resolved --> Closed: close ticket
  Resolved --> InProgress: reopen work
```

## Project structure

```text
ResolveAI/
├── backend/
│   ├── app/
│   │   ├── api/routes.py
│   │   ├── core/config.py
│   │   ├── services/          # Gemini, RAG, agent, Chroma, SQLite services
│   │   └── main.py
│   ├── knowledge_base/        # technical PDFs, policy PDFs, manifest
│   ├── scripts/               # generation, ingestion, verification, evaluation
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   ├── src/components/       # layout, chat, and reusable UI
│   ├── src/context/           # shared conversation/application state
│   ├── src/pages/             # routed pages
│   ├── src/services/api.js    # centralized API client
│   ├── package.json
│   └── tailwind.config.js
├── .env.example
├── .gitignore
├── AGENTS.md
├── FINAL_TEST_REPORT.md
└── README.md
```

Generated databases, caches, virtual environments, `node_modules`, build output, and secrets are excluded from this tree.

## Installation and setup

### Requirements

- Python 3.11 or newer.
- Node.js 20 or newer with npm.
- Git.
- A Google Gemini API key for live AI responses.
- VS Code is recommended.

### Clone and configure

```powershell
git clone https://github.com/Sanket-378/ResolveAI.git
cd ResolveAI
Copy-Item .env.example .env
```

Edit `.env` and set your own `GOOGLE_API_KEY`. Choose an account-supported `GEMINI_MODEL`. Never commit `.env` or place the key in frontend code.

### Backend setup

```powershell
py -3.11 -m venv backend\.venv
.\backend\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in the current terminal.

### Frontend setup

```powershell
cd frontend
npm install
cd ..
```

For local development, `VITE_API_BASE_URL` is intentionally empty so Vite proxies same-origin `/api` requests from `http://localhost:5173` to `http://127.0.0.1:8000`. Set it to the HTTPS backend origin only when the frontend and backend are hosted separately.

Important environment variables include:

| Variable | Purpose | Example/default |
|---|---|---|
| `GOOGLE_API_KEY` | Server-side Gemini credential; keep it secret. | Required for live Gemini calls |
| `GEMINI_MODEL` | Configurable Gemini model name. | `gemini-3.5-flash-lite` in `.env.example` |
| `FRONTEND_ORIGINS` | Allowed local frontend origins. | `http://localhost:5173,http://127.0.0.1:5173` |
| `VITE_API_BASE_URL` | Optional backend URL; leave blank for the local Vite proxy. | blank locally; `https://api.example.com` when split |
| `EMBEDDING_MODEL` | Local embedding model. | `sentence-transformers/all-MiniLM-L6-v2` |
| `RAG_CHUNK_SIZE` / `RAG_CHUNK_OVERLAP` | Text splitting configuration. | `800` / `150` |
| `RAG_RETRIEVAL_K` | Final retrieval count. | `5` |
| `RAG_MAX_DISTANCE` | Maximum cosine distance. | `0.65` |
| `CHROMA_DB_PATH` | Persistent vector database location. | `backend/data/chroma_db` |
| `TICKET_DB_PATH` | SQLite ticket database location. | `backend/data/resolveai.db` |

### Knowledge base setup

The 15 PDFs are included. To verify or regenerate them:

```powershell
.\backend\.venv\Scripts\python.exe backend\scripts\generate_knowledge_base.py
.\backend\.venv\Scripts\python.exe backend\scripts\verify_knowledge_base.py
.\backend\.venv\Scripts\python.exe backend\scripts\ingest_knowledge_base.py
```

Ingestion is idempotent. ChromaDB is stored in `backend/data/chroma_db/` and should not be rebuilt for every chat request.

### Run the application

Backend terminal, from the repository root:

```powershell
.\backend\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --app-dir backend
```

Frontend terminal:

```powershell
cd frontend
npm.cmd run dev -- --host localhost
```

Open `http://localhost:5173`. The local Vite proxy keeps browser authentication same-origin. Swagger UI is available at `http://127.0.0.1:8000/docs` in development.

### Free deployment

Deployment preparation for GitHub Pages and a free Render backend is documented in [DEPLOYMENT.md](DEPLOYMENT.md). The intended public frontend URL is `https://sanket-378.github.io/ResolveAI/`; configure the Render HTTPS origin as the GitHub Actions repository variable `VITE_API_BASE_URL`. The cloud demo uses one backend worker, an automatically built Chroma index, and ephemeral SQLite/Chroma storage, so cloud users and tickets can be lost after a free-service restart.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Backend health check. |
| POST | `/api/chat` | Legacy RAG chat endpoint. |
| POST | `/api/agent/chat` | LangGraph chat with sources, activity, priority, and proposal data. |
| POST | `/api/agent/confirm` | Approve or cancel a proposal; approval persists a ticket. |
| GET | `/api/knowledge-base/documents` | List indexed documents. |
| GET | `/api/knowledge-base/stats` | Return index status, counts, model, and dimensions. |
| POST | `/api/knowledge-base/reindex` | Local development reindex; protect before public use. |
| GET | `/api/tickets` | List tickets with search, filters, pagination, and sorting. |
| GET | `/api/tickets/stats` | Ticket dashboard statistics. |
| GET | `/api/tickets/{ticket_id}` | Ticket details. |
| PATCH | `/api/tickets/{ticket_id}/status` | Validated status update and optional note. |
| GET | `/api/tickets/{ticket_id}/history` | Ticket activity history. |

## Phase 10.1 security

ResolveAI now uses lightweight authentication suitable for a free portfolio deployment: Argon2 password hashing through `pwdlib`, short-lived JWT access sessions in HttpOnly cookies, a separate CSRF cookie/header check for state-changing requests, normalized unique emails, and server-side role checks. Authentication is required for chat, agent, ticket, knowledge-base, and administrative endpoints; `/api/health`, registration, login, logout, and controlled demo-session creation remain public.

Public registration always creates an `EMPLOYEE`. Administrators are created locally with the environment-backed management script, so credentials are never hardcoded:

```powershell
$env:ADMIN_FULL_NAME = "ResolveAI Administrator"
$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_PASSWORD = "use-a-long-random-password"
.\backend\.venv\Scripts\python.exe backend\scripts\create_admin.py
```

Existing tickets are preserved during the idempotent migration. A nullable `owner_user_id` is added to the existing `tickets` table; legacy ownerless tickets remain visible to administrators only and are hidden from registered employees. New approved tickets are owned by the authenticated user. Demo cleanup deletes only expired demo users and their tickets.

The process-local rate limiter uses conservative configurable defaults for registration, login, demo sessions, employee/demo AI calls, and the global Gemini budget. It intentionally ignores untrusted forwarding headers for IP identity. Run one backend worker until a shared rate-limit store is introduced.

See [PRODUCTION_SECURITY_REPORT.md](PRODUCTION_SECURITY_REPORT.md) for the authentication architecture, ownership model, migration behavior, configuration, testing results, and remaining deployment limitations.

## Application Screenshots

### AI Support Assistant

The main assistant workspace answers employee questions using the indexed knowledge base and provides guided prompts for common IT issues.

![ResolveAI AI Support Assistant](docs/screenshots/assistant.png)

### Agent Activity and Sources

The assistant exposes a concise activity trail showing the support tools used and the retrieved evidence behind its response.

![ResolveAI agent activity and retrieved sources](docs/screenshots/agent-activity-sources.png)

### Support Ticket Dashboard

The ticket dashboard gives support teams a filterable view of approved tickets, priorities, statuses, and response targets.

![ResolveAI support ticket dashboard](docs/screenshots/tickets-dashboard.png)

### Ticket Details and Activity History

The ticket details view combines issue context, business impact, supporting sources, status updates, and the durable activity history.

![ResolveAI ticket details and activity history](docs/screenshots/ticket-details.png)

### Knowledge Base Status

The knowledge-base view shows indexing status, embedding dimensions, chunk totals, and the technical and policy documents available for retrieval.

![ResolveAI knowledge base status](docs/screenshots/knowledge-base.png)

## Testing and evaluation

For the complete command log, test tables, security review, performance measurements, and known limitations, see the [detailed final test report](FINAL_TEST_REPORT.md).

### Commands

From the repository root:

```powershell
.\backend\.venv\Scripts\pytest.exe backend/tests -q
.\backend\.venv\Scripts\python.exe -m pip check
git diff --check
$env:HF_HUB_OFFLINE="1"
.\backend\.venv\Scripts\python.exe backend\scripts\evaluate_retrieval.py --baseline
.\backend\.venv\Scripts\python.exe backend\scripts\evaluate_retrieval.py
```

From `frontend`:

```powershell
npm.cmd run lint
npm.cmd run build
```

### Actual results

- Backend: **33 passed, 0 failed, 0 skipped**.
- `pip check`: passed.
- Frontend production build: passed.
- Frontend lint: completed with non-blocking React Fast Refresh/effect warnings.
- Health, knowledge-base, ticket, validation, and CORS checks: passed.
- Existing SQLite records `RES-0001`, `RES-0002`, and `RES-0003` were preserved.

### RAG metrics

| Metric | Semantic-only baseline | Hybrid BM25 + Chroma + RRF |
|---|---:|---:|
| Questions | 25 | 25 |
| Hit@1 | 0.7200 | 0.8400 |
| Hit@5 | 0.8400 | 0.8800 |
| MRR | 0.7800 | 0.8600 |
| Correct document retrieval | 0.9600 | 1.0000 |
| Correct page retrieval | 0.8333 | 1.0000 |
| Answer grounding proxy | 0.9600 | 1.0000 |
| Citation validity | 1.0000 | 1.0000 |
| Appropriate fallback | 1.0000 | 1.0000 |

Hit@1 means the correct document was first. Hit@5 means it appeared in the first five results. MRR rewards correct results appearing near the top. These are retrieval metrics, not guarantees about Gemini prose.

The evaluation script calculates these values from the actual returned chunks:

- **Hit@1:** the first retrieved result matches one of the expected document titles.
- **Hit@5:** the expected document appears anywhere in the retrieved result list, which is limited to five results by the configured retrieval count.
- **MRR:** the average of `1 / rank` for the first correct result; a first-place result scores 1.0, second place 0.5, and a missing result scores 0.
- **Correct document retrieval:** the expected title appears in the retrieved chunks. For an intentionally unknown policy question, returning no chunks is counted as correct fallback behavior.
- **Correct page retrieval:** when an expected page is defined, the expected document appears on that page.
- **Answer grounding proxy:** expected evidence terms, such as policy response times, are present in retrieved text. This is not an LLM answer-accuracy score.
- **Citation validity:** retrieved chunks have non-empty source IDs and valid positive page numbers.

Hybrid Hit@5 is 88% while correct document retrieval is 100% because they count different cases. Hit@5 requires an expected document to be found and therefore counts the three intentionally out-of-knowledge-base questions as misses. Correct document retrieval treats those same cases as correct when no chunks are returned, because the expected behavior is to avoid unrelated evidence. The evaluation does not claim 100% Gemini answer accuracy.

Automated tests cover all four priorities, proposal approval/cancellation, duplicate prevention, persistence, status transitions, history, and conversation isolation. Real Gemini tool-selection accuracy was not measured because the smoke request returned HTTP 503. Browser visual/accessibility testing was not executed.

## Advantages

- Reduces repetitive first-response IT support work.
- Provides document-grounded assistance.
- Improves consistency of classification and priority assessment.
- Speeds up issue reporting through structured proposals.
- Keeps human control over ticket creation.
- Centralizes tickets, statuses, filters, and history.

These are design benefits; no business productivity improvement has been measured.

## Current limitations

- Company policies are fictional demonstration documents.
- Results depend on the available knowledge base.
- Gemini requires a valid API key, network access, and an available model.
- AI responses and priorities require human review.
- This is a local single-user demonstration.
- Authentication and authorization are implemented for the portfolio demo, with short-lived sessions, CSRF checks, role checks, and owner-scoped tickets.
- Production deployment needs rate limiting, monitoring, audit identity, secret rotation, persistent shared storage, and stronger operational controls.
- Browser-based responsive and accessibility verification is still required.

## Future enhancements

These are future features, not current functionality:

- Employee/admin authentication and role-based access control.
- Email notifications and real helpdesk integration.
- Approved dynamic knowledge-base uploads.
- Multilingual support.
- Cloud deployment with managed storage.
- Advanced ticket analytics and service-level reporting.

## Conclusion

ResolveAI combines Generative AI, Gemini, RAG, LangGraph, and SQLite into an intelligent IT-support workflow. It can explain technical issues using local evidence, apply fictional policy guidance to support decisions, and prepare durable tickets while keeping ticket creation under explicit human control.

The project is prepared for a free portfolio deployment using GitHub Pages and Render. It remains a demonstration application: free-tier storage is temporary, cold starts are expected, and it is not an enterprise production helpdesk.
