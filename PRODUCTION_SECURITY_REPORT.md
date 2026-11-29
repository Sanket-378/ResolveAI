# ResolveAI Phase 10.1 Security Report

Phase 10.1 adds local authentication and authorization for a secure public portfolio demonstration. Deployment is intentionally not performed in this phase, and the implementation is not described as enterprise-grade production security.

## Phase 10.1.1 session-fix investigation

The observed local 401 sequence had two contributing causes:

1. The browser was opened at `http://localhost:5173`, while the frontend defaulted to direct API requests at `http://127.0.0.1:8000`. Although the backend allowed both CORS origins, the browser treated the localhost-to-loopback request as a cross-site credentialed XHR. With local `SameSite=Lax` cookies, authentication was not reliably available to subsequent protected requests.
2. `AuthContext` started an initial `/api/auth/me` request during app startup. A slow unauthenticated response could complete after a successful login and clear the newly populated user state, which triggered the misleading session-expired banner and knowledge-base 401s.

The fix keeps local browser traffic same-origin: Vite now proxies `/api` from `http://localhost:5173` to the backend, and the frontend API base defaults to relative `/api` paths. The backend also explicitly permits `X-CSRF-Token` in credentialed CORS requests. Auth responses and `/api/auth/me` return the non-secret CSRF token so split-domain HTTPS deployments can hydrate it in memory without localStorage; the access JWT remains HttpOnly. Auth initialization now ignores stale responses after a newer login/register action. No authentication or CSRF protection was disabled.

Direct HTTP verification confirmed `Set-Cookie` includes `HttpOnly`, `Path=/`, and `SameSite=lax` for the access cookie, both direct and proxied clients retained cookies, `/api/auth/me` returned 200, and knowledge-base stats/documents returned 200 using the same session. CORS preflight returned the explicit localhost origin, credentials enabled, and the protected CSRF header allowed.

## Authentication architecture

- Employee registration, login, logout, current-user lookup, and controlled demo-session creation are available under `/api/auth/*`.
- Passwords are hashed with Argon2 through `pwdlib`; plaintext passwords and password hashes are never returned by an API.
- JWT access sessions are stored in an HttpOnly cookie. The frontend does not use `localStorage` for authentication tokens.
- A separate readable CSRF cookie is copied into `X-CSRF-Token` for state-changing authenticated requests.
- Tokens have expiration claims. Disabled, expired, malformed, and unknown-user sessions return HTTP 401.
- Production requires a strong `JWT_SECRET_KEY`. Production cookies default to `Secure` and `SameSite=None` for separately hosted frontend/backend domains; local development defaults to non-secure `SameSite=Lax` cookies.

## Authorization rules

`EMPLOYEE` accounts can use the assistant, knowledge base, proposals, profile, and their own tickets. `ADMIN` accounts can view all tickets, global statistics, ticket history, status transitions, and basic user information. Status updates, reindexing, and `/api/admin/users` are administrator-only. Registration cannot select a role.

Authorization is enforced on the backend for every protected endpoint. Employee ticket queries include `owner_user_id`; another user's guessed ticket ID returns 404. Existing ownerless tickets are not assigned automatically and are visible only to administrators.

Agent conversations are bound to the first authenticated user that uses the conversation ID in the current process. Proposals carry the authenticated owner ID, and confirmation validates both conversation and user ownership. Ticket creation remains outside Gemini and occurs only after explicit proposal approval.

## Demo-session design

`POST /api/auth/demo` creates a unique temporary employee identity instead of using a shared account. Demo identities have no administrator privileges, receive the same ownership isolation as employees, use stricter AI limits, and expire according to `DEMO_SESSION_EXPIRE_MINUTES`. Cleanup removes only expired demo users and tickets owned by those demo users. Registered-user accounts and legacy ownerless tickets are never selected by demo cleanup.

## Rate-limit configuration

The limiter is intentionally process-local and should run with one backend worker until a shared store is introduced. It ignores untrusted `X-Forwarded-For` headers and uses the direct socket IP for public endpoint limits.

| Setting | Default |
|---|---:|
| `LOGIN_RATE_LIMIT` / window | 5 / 60 seconds per IP |
| `REGISTRATION_RATE_LIMIT` / window | 3 / 3600 seconds per IP |
| `DEMO_RATE_LIMIT` / window | 3 / 3600 seconds per IP |
| Employee AI | 10/minute and 30/day per user |
| Demo AI | 3/minute and 10/day per session |
| `GLOBAL_GEMINI_DAILY_BUDGET` | 100 calls per UTC day |
| `GEMINI_CONCURRENCY_LIMIT` | 2 concurrent calls |

The Gemini budget is checked around every actual Gemini content request, including tool selection and final response generation. HTTP 429 responses include `Retry-After` where the limiter has a retry estimate.

## Database migration and ownership model

The database initializer creates a `users` table and idempotently adds nullable `tickets.owner_user_id` plus an index. The migration does not reset, rewrite, or delete existing ticket rows or history. Existing ticket ownership remains `NULL` and therefore cannot be exposed to arbitrary employees. New tickets persist the authenticated owner ID in the same transaction as ticket creation and its creation history event.

The SQLite service continues to use parameterized queries, foreign keys, a busy timeout, and atomic transactions. `ON DELETE SET NULL` protects historical ticket rows if a user record is removed; expired demo cleanup explicitly deletes only demo-owned ticket history and tickets before deleting demo accounts.

## API surface

Public endpoints: `GET /api/health`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, and `POST /api/auth/demo` when enabled.

Authenticated endpoints: `GET /api/auth/me`, `POST /api/chat`, `POST /api/agent/chat`, `POST /api/agent/confirm`, ticket listing/statistics/details/history/status, and knowledge-base documents/statistics.

Administrator-only endpoints: `POST /api/knowledge-base/reindex`, `GET /api/admin/users`.

Production disables FastAPI Swagger and ReDoc by default. Error responses are intentionally generic and do not expose stack traces, prompts, API keys, password hashes, or full retrieved evidence.

## Environment variables

See `.env.example` for placeholders. Important Phase 10.1 variables include `APP_ENV`, `JWT_SECRET_KEY`, `JWT_ACCESS_TOKEN_EXPIRE_MINUTES`, `CORS_ALLOWED_ORIGINS`, `COOKIE_SECURE`, `COOKIE_SAMESITE`, `DEMO_ENABLED`, `DEMO_SESSION_EXPIRE_MINUTES`, the registration/login/demo limits, employee/demo AI limits, `GLOBAL_GEMINI_DAILY_BUDGET`, `GEMINI_CONCURRENCY_LIMIT`, and `MAX_REQUEST_BYTES`.

`GOOGLE_API_KEY` remains backend-only. Never put it in Vite variables or commit `.env`.

## Local testing

```powershell
.\backend\.venv\Scripts\Activate.ps1
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -q
cd frontend
npm.cmd run build
npm.cmd run lint
```

To create an administrator without hardcoding credentials:

```powershell
$env:ADMIN_FULL_NAME = "ResolveAI Administrator"
$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_PASSWORD = "use-a-long-random-password"
.\backend\.venv\Scripts\python.exe backend\scripts\create_admin.py
```

## Actual verification

- Backend: **36 passed, 0 failed**, including the previous 33 regression tests and new authentication/ownership coverage.
- Frontend production build: passed.
- Frontend lint: completed with non-blocking Fast Refresh/effect warnings in existing and new context/page code; no lint errors.
- No real Gemini quota was consumed by the security tests; Gemini calls were mocked or bypassed.
- Existing knowledge-base PDFs, ChromaDB contents, and ticket records were not reset.

## Security limitations and remaining deployment requirements

- The rate limiter and in-memory agent proposal store are process-local. A multi-worker deployment needs a shared limiter and durable conversation/proposal store.
- SQLite is retained for this phase; a managed database and migration review are required before scaling.
- HTTPS, trusted proxy configuration, deployment secret management, monitoring, backup/restore, and account recovery are not implemented here.
- Browser-based responsive, accessibility, and cross-domain cookie verification still require manual testing on the eventual hosting domains.
- Demo cleanup runs during demo-session creation rather than as a separate scheduled worker.
- Real Gemini availability and provider quota behavior remain external dependencies.

## Phase 10.1.2 Gemini and agent-tool reliability investigation

The reported HTTP 503 during agent tool selection was not reproducible in the current environment after the authentication/session corrections. The current root-cause evidence points to an intermittent upstream or network availability problem rather than invalid credentials or an invalid local tool schema: the configured key was present (only a boolean presence check was recorded), the configured model was `gemini-3.5-flash-lite`, the installed official `google-genai` SDK was 3.6.1, and the minimal function-call diagnostic succeeded with the `parameters_json_schema` declarations used by the application. A first diagnostic attempt was blocked by the local sandbox's Windows socket restriction; the escalated diagnostic reached Gemini successfully. This restriction was not reported as a Gemini API failure.

The five isolated checks completed as follows:

- A: direct text generation succeeded.
- B: minimal function selection succeeded and returned `search_knowledge_base` with a valid argument object.
- C: local Chroma retrieval succeeded and returned five chunks.
- D: direct agent execution succeeded with grounded knowledge-base evidence and no error.
- E: authenticated `/api/agent/chat` succeeded with the same grounded response path.

The reliability corrections add bounded exponential backoff with jitter and support for `Retry-After` on transient Gemini failures. Each retry consumes the shared Gemini concurrency and daily-budget controls, and invalid credentials, invalid requests/tool declarations, provider quota, and locally exhausted budget are not retried. Safe error codes now distinguish missing configuration, invalid credentials, unavailable model, provider quota, local quota, invalid request/schema, malformed provider response, timeout, network failure, transient upstream unavailability, and generic API failure. The agent preserves the existing deterministic safety checks and falls back to local grounded RAG when tool selection is temporarily unavailable but text generation remains usable. Ticket proposals still require the existing policy/evidence checks and explicit user confirmation; no fallback can create or submit a ticket.

The frontend retry action retries only the failed assistant request and does not append a duplicate user message or log the user out after an AI 503. Existing authentication, CSRF, authorization, citation validation, and ticket-confirmation protections remain unchanged.

Phase 10.1.2 regression coverage includes the local-RAG fallback path. The current verification suite reports **37 passed, 0 failed** after this addition; frontend production build and lint also pass, with only the existing non-blocking warnings. Real Gemini availability, provider quota, and future model retirement remain external dependencies and must be monitored in deployment.

Phase 10.1 is ready for local verification, not for automatic deployment or a claim of production readiness.

## Phase 10.1.3 persistent 503 and proxy investigation

The reported response body, `The AI service could not select a support tool.`, is not present in the current repository source, including the current agent route, Gemini service, and generated Python source cache. Authenticated requests reproduced that exact legacy response on the already-running `127.0.0.1:8000` listener through both direct HTTP and the Vite proxy. Both health checks returned 200, and the proxy target is correctly configured as `http://127.0.0.1:8000`; therefore Vite was forwarding the request correctly and was not generating the 503.

Process inspection identified the port-8000 backend process group as started at 16:43, with a child Python executable from `backend\\.venv`. It was serving an older loaded application that predates the current error handling and fallback code. The exact failure cannot be recovered from that stale process because its source is not the current checkout. Restarting the backend from the repository with the command documented below is required; the Vite proxy does not need to change.

Safe diagnostic logging was added for request IDs, route start/completion, agent start/failure, Gemini purpose/model/attempt, upstream status, exception type, sanitized exception text, and traceback for internal failures. Secrets, cookies, JWTs, passwords, API keys, and user messages are not logged. Responses retain generic browser-safe errors.

The current checkout was tested in isolation on a fresh backend instance. Without external network access, the original exception was `google.genai`/HTTP client `ConnectError: [WinError 10013] An attempt was made to access a socket in a way forbidden by its access permissions`; the deterministic tool-selection fallback continued to local RAG and returned HTTP 200. With network access enabled, the independent diagnostics succeeded: text generation returned `OK`, minimal function calling returned `search_knowledge_base` with a valid query argument, and an authenticated `/api/agent/chat` returned HTTP 200 with a real Gemini response and seven citations. This confirms the configured key, model, SDK, tool schema, budget, concurrency guard, LangGraph path, and API authentication path are valid.

The direct/proxy comparison was:

- `http://127.0.0.1:8000/api/health`: 200.
- `http://localhost:5173/api/health`: 200.
- Authenticated direct and proxied `/api/agent/chat` against the stale port-8000 process: legacy 503.
- Authenticated chat against the freshly loaded current application: 200, with real Gemini when network access was allowed.

No API key, model, authentication, authorization, CSRF, rate-limit, or proxy security setting was weakened.

## Live deployment CORS/authentication diagnosis

The deployed Render service was tested at `https://resolveai-wmpx.onrender.com` with the GitHub Pages origin `https://sanket-378.github.io`. The configured origin itself is correct: an unauthenticated health preflight returned 200 with the exact allowed origin and credentials enabled. Preflights requesting `authorization,content-type,x-csrf-token` returned HTTP 400 `Disallowed CORS headers` because the deployed CORS allow-list omitted `Authorization`.

The frontend had a second integration defect. Its request builder always sent `Content-Type: application/json`, including public GET requests, and its non-GET header branch replaced the original headers object, dropping the in-memory bearer `Authorization` header from POST requests. This explained why public health worked before login while protected browser requests failed after login. The backend already issued and validated the short-lived bearer token; Gemini and the authentication secret were not the cause.

The correction adds `Authorization` to FastAPI's explicit CORS headers, omits JSON headers from GET requests, omits bearer authentication from public health/auth calls, and merges bearer plus CSRF headers correctly for protected requests. Cookie-authenticated mutations still require the CSRF cookie/header pair; bearer mutations still require the CSRF header. No endpoint was made public and no wildcard credentialed CORS was introduced.

## Render knowledge-base diagnosis

The live authenticated knowledge-base API returned `status=empty`, `document_count=0`, `chunk_count=0`, `embedding_dimensions=null`, and an empty document list. The repository contains all 15 committed PDFs, and the local Chroma metadata remains `document_count=15`, `chunk_count=78`, `embedding_dimensions=384`. The failure was therefore missing generated Chroma state in the Render runtime, not missing PDFs, a Windows path, frontend rendering, or changed RAG configuration.

The existing Render build command still performs deterministic ingestion. A startup recovery now checks the current Chroma stats and rebuilds only when the index is empty, using the existing PDF processor, Sentence Transformers model, Chroma cosine collection, BM25 corpus, and RRF retrieval path. It is idempotent for a usable index and does not modify SQLite or ticket records. Render environment variables do not need to change.

Before the correction is deployed, live direct diagnostics showed demo login and bearer `/api/auth/me`, knowledge-base stats/documents, and agent chat can work when CORS is bypassed by a non-browser client. The deployed knowledge-base stats currently reported zero indexed documents, so live citations cannot be claimed until the service is redeployed with the configured build-time ingestion and verified again. Local RAG evaluation and regression tests remain passing.

Final Phase 10.1.3 end-to-end verification against the current backend completed with one temporary employee account and no ticket approval: password-policy question 200 with `search_knowledge_base` and citations; VPN troubleshooting 200 with retrieval, classification, and business-impact tools; critical-response question 200 with citations; company-wide VPN outage 200 with retrieval, classification, impact, priority, escalation, and proposal tools, priority `Critical`, target `15 minutes`, and a pending proposal. The temporary account was removed afterward and the existing ticket count remained 3. The same authenticated current application also returned a real Gemini-generated response during the independent API test.

The currently running Vite process continues to proxy `/api` to port 8000 correctly, as confirmed by direct/proxy health checks and authenticated requests reaching the stale listener. After the stale port owner is released, restart the backend on port 8000; no frontend configuration change is required.
