# Free deployment

This portfolio deployment keeps the existing FastAPI, Gemini, hybrid BM25 + Chroma RAG, LangGraph agent, SQLite tickets, and 15-PDF knowledge base. It uses one free Render web service and GitHub Pages. No local database or Chroma data is uploaded.

## 1. Deploy the backend to Render

In Render, choose **New → Blueprint** and select the `Sanket-378/ResolveAI` repository. The checked-in `render.yaml` supplies the free service configuration. If configuring the service manually, use:

| Setting | Value |
|---|---|
| Runtime | Python 3 |
| Plan | Free |
| Root directory | `backend` |
| Build command | `pip install -r requirements.txt && python scripts/download_embedding_model.py && python scripts/ingest_knowledge_base.py --quiet` |
| Start command | `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1` |
| Health check path | `/api/health` |

The build command installs dependencies and creates the Chroma index from the committed PDFs. The backend also checks for an empty index during startup and rebuilds it from the committed PDFs, so a Render restart can recover the knowledge base without rebuilding on every chat request. Render's filesystem is ephemeral, so a restart or redeploy can still lose SQLite users/tickets and generated Chroma data; the next build or startup recovery recreates the knowledge index, while users and tickets must be registered again for a demo.

Set these Render environment variables:

| Variable | Required value |
|---|---|
| `APP_ENV` | `production` |
| `GOOGLE_API_KEY` | Your Gemini API key; enter it in Render only |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` |
| `JWT_SECRET_KEY` | A unique random secret of at least 32 characters; Render can generate it |
| `CORS_ALLOWED_ORIGINS` | `https://sanket-378.github.io` |
| `COOKIE_SECURE` | `true` |
| `COOKIE_SAMESITE` | `none` |
| `DEMO_ENABLED` | `true` |

The exact optional overrides currently read by the backend are `JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60`, `ACCESS_COOKIE_NAME=resolveai_access`, `CSRF_COOKIE_NAME=resolveai_csrf`, `DEMO_SESSION_EXPIRE_MINUTES=60`, `REGISTRATION_RATE_LIMIT=3`, `REGISTRATION_RATE_WINDOW_SECONDS=3600`, `LOGIN_RATE_LIMIT=5`, `LOGIN_RATE_WINDOW_SECONDS=60`, `DEMO_RATE_LIMIT=3`, `DEMO_RATE_WINDOW_SECONDS=3600`, `EMPLOYEE_AI_PER_MINUTE=10`, `EMPLOYEE_AI_PER_DAY=30`, `DEMO_AI_PER_MINUTE=3`, `DEMO_AI_PER_DAY=10`, `GLOBAL_GEMINI_DAILY_BUDGET=100`, `GEMINI_CONCURRENCY_LIMIT=2`, `GEMINI_TIMEOUT_MS=15000`, `GEMINI_RETRY_ATTEMPTS=2`, and `GEMINI_RETRY_BASE_MS=250`. The RAG defaults are `EMBEDDING_MODEL=models/all-MiniLM-L6-v2-int8`, `EMBEDDING_MODEL_REPO=Xenova/all-MiniLM-L6-v2`, `RAG_CHUNK_SIZE=800`, `RAG_CHUNK_OVERLAP=150`, `RAG_RETRIEVAL_K=5`, `RAG_MAX_DISTANCE=0.65`, `RAG_SEMANTIC_CANDIDATES=15`, `RAG_BM25_CANDIDATES=15`, `RAG_RRF_K=60`, `RAG_BM25_WEIGHT=1.0`, `RAG_SEMANTIC_WEIGHT=1.0`, and `AGENT_MAX_ITERATIONS=3`. The default `TICKET_DB_PATH` and `CHROMA_DB_PATH` are repository-anchored and need no Render override. Do not set `VITE_*`, `GOOGLE_API_KEY`, JWT secrets, or administrator passwords in GitHub Actions variables.

After the first successful deploy, verify:

```text
https://YOUR-RENDER-SERVICE.onrender.com/api/health
```

## 2. Configure GitHub Pages

In the GitHub repository:

1. Open **Settings → Secrets and variables → Actions → Variables**.
2. Add the repository variable `VITE_API_BASE_URL` with the Render origin only, for example:
   `https://resolveai-backend.onrender.com`
3. Do not append `/api`; the frontend normalizes either form safely.
4. Open **Settings → Pages** and set the source to **GitHub Actions**.
5. Push the workflow to the `main` branch or run **Actions → Deploy ResolveAI frontend → Run workflow**.

The workflow runs `npm ci`, requires the production API variable, builds with Vite base `/ResolveAI/`, uploads only `frontend/dist`, and deploys through the official Pages actions. The deployed router uses hash URLs, so use:

```text
https://sanket-378.github.io/ResolveAI/
```

## 3. Authentication behavior across the two hosts

The backend keeps HttpOnly Secure cookies and CSRF protection. For browsers that block cross-site cookies between GitHub Pages and Render, login responses also provide the same short-lived JWT as an in-memory bearer fallback. The frontend never stores it in `localStorage` or session storage. State-changing bearer requests still require the CSRF header, and backend authorization, ownership checks, rate limits, and ticket approval remain active.

Because the fallback is memory-only, a browser refresh may require signing in again if the cross-site cookie was blocked. This is expected for a free portfolio demo.

## 4. Live smoke test

1. Open the Pages URL and register a new employee or choose **Try Demo**.
2. Confirm the backend indicator and 15 knowledge-base documents are visible.
3. Ask a password-policy question and check citations.
4. Ask about a VPN problem and check agent activity.
5. Submit a company-wide outage description and confirm a Critical proposal with a 15-minute target.
6. Approve only if you want to demonstrate ticket persistence; remember the free filesystem is temporary.
7. Test logout and refresh behavior.

## 5. Free-tier limitations and troubleshooting

- Render free services sleep when idle, so the first request can be slow.
- Render's free filesystem is ephemeral; SQLite data and generated Chroma data are not durable cloud storage.
- One Uvicorn worker is intentional because the limiter and proposal state are process-local.
- Production uses one CPU-only INT8 ONNX MiniLM session with the lightweight `tokenizers` package; PyTorch, Transformers, and Sentence Transformers are not installed. Chroma and BM25 remain in-process and cached once per worker. No compatible Linux/RAM measurement was available in this Windows workspace; Render's 512 MB memory compatibility remains unverified.
- If the build fails during ingestion, inspect the model-download and Chroma lines in the Render build log and rerun the deploy; the PDFs remain in the repository.
- If the browser reports CORS errors, confirm `CORS_ALLOWED_ORIGINS` is exactly `https://sanket-378.github.io` with no path or trailing slash.
- If the frontend reports a missing API URL, create the repository variable `VITE_API_BASE_URL` and rerun the workflow.
- If Gemini fails, check the Render environment key and provider/model availability; never put the key in frontend variables.
