# ResolveAI Final Testing and Evaluation Report

**Report date:** 2026-11-28  
**Scope:** Phase 9 final testing, evaluation, security review, performance measurement, and deployment preparation.

## 1. Executive Summary

ResolveAI is ready for a local software-development portfolio demonstration. The implemented system includes React/Vite/Tailwind, FastAPI, Gemini integration, hybrid RAG, LangGraph agent routing, human confirmation, SQLite tickets, and routed frontend pages.

Final backend automation: **33 passed, 0 failed, 0 skipped**. The frontend production build passed. The deterministic 25-question hybrid RAG evaluation passed document, page, grounding-proxy, citation, and fallback checks.

Outstanding issues are deployment and verification limitations: authentication/authorization is not implemented, browser automation was unavailable, the real Gemini smoke request returned HTTP 503, and frontend lint reports non-blocking React warnings.

## 2. Backend Testing

| Test | Expected result | Actual result | Status |
|---|---|---|---|
| Backend unit/API suite | All tests pass | 33 passed, 0 failed, 0 skipped | PASS |
| Dependency consistency | No broken requirements | `pip check`: no broken requirements | PASS |
| Patch whitespace | No whitespace errors | `git diff --check` passed | PASS |

Coverage includes chat validation and error mapping, RAG regressions, agent tools, priority assessment, proposal confirmation/cancellation, SQLite persistence, concurrency, filters, status transitions, ticket history, and public tool-result redaction.

### API endpoint testing

| Endpoint/check | Expected result | Actual result | Status |
|---|---|---|---|
| `GET /api/health` | HTTP 200 without Gemini | HTTP 200 | PASS |
| `GET /api/knowledge-base/stats` | Real index statistics | HTTP 200; 15 PDFs, 78 chunks, 384 dimensions | PASS |
| `GET /api/knowledge-base/documents` | Real indexed documents | HTTP 200; 15 documents | PASS |
| `GET /api/tickets` | Live SQLite list | HTTP 200 | PASS |
| `GET /api/tickets/stats` | Live SQLite statistics | HTTP 200 | PASS |
| Invalid ticket ID | Safe error | HTTP 404 | PASS |
| Empty chat message | Validation error | HTTP 422 | PASS |
| Local CORS origins | Allowed | Both local Vite origins allowed | PASS |
| Unapproved CORS origin | Rejected | HTTP 400; no allow-origin header | PASS |

Error handling was verified for empty input, missing Gemini configuration, mocked rate limits, invalid credentials, upstream failures, invalid ticket IDs, invalid status transitions, and unavailable proposals.

## 3. RAG Evaluation

The deterministic evaluation contains **25 questions** covering Windows, VPN, Wi-Fi, printer, Outlook, Teams, software installation, Linux, browser troubleshooting, policies, priorities, escalation, topic changes, and unknown policies. It does not call Gemini.

| Metric | Semantic-only baseline | Hybrid BM25 + Chroma + RRF | Status |
|---|---:|---:|---|
| Questions | 25 | 25 | PASS |
| Hit@1 | 0.7200 | 0.8400 | PASS |
| Hit@5 | 0.8400 | 0.8800 | PASS |
| MRR | 0.7800 | 0.8600 | PASS |
| Correct document retrieval | 0.9600 | 1.0000 | PASS |
| Correct page retrieval | 0.8333 | 1.0000 | PASS |
| Answer grounding proxy | 0.9600 | 1.0000 | PASS |
| Citation validity | 1.0000 | 1.0000 | PASS |
| Appropriate out-of-scope fallback | 1.0000 | 1.0000 | PASS |

There were no failed cases in the final hybrid run. An earlier run found a password-policy chunk for an out-of-scope travel-reimbursement question because BM25 accepted one incidental keyword. Requiring two lexical overlaps for multi-term queries removed that false positive without rebuilding ChromaDB. The grounding metric is an evidence-term proxy, not a human or Gemini answer-quality score.

## 4. Agentic AI Evaluation

| Capability | Actual result | Status |
|---|---|---|
| VPN classification | Network and connectivity | PASS |
| Software-installation classification | Software, including admin-permission wording | PASS |
| Critical impact | Company-wide outage assessed as Critical | PASS |
| High impact | Essential work blocked assessed as High | PASS |
| Medium impact | Workaround available assessed as Medium | PASS |
| Low impact | Regular work unaffected/non-urgent assessed as Low | PASS |
| Task-specific policy retrieval | Focused priority/escalation evidence retrieved | PASS |
| Proposal confirmation | Proposal waits for explicit approval | PASS |
| Cancellation | Cancellation creates no ticket | PASS |
| Conversation isolation | Cross-conversation approval rejected | PASS |
| Multi-turn retrieval | Ambiguous follow-up/topic switch evaluated | PASS |
| Quantitative Gemini tool-selection accuracy | No successful real-model dataset | NOT TESTED |
| Real Gemini agent workflow | Smoke request failed before tool selection | NOT TESTED |

The agent remains bounded by `AGENT_MAX_ITERATIONS`; tool execution is outside the model and retrieved documents are untrusted evidence.

## 5. Ticket Priority Verification

Targets were validated against retrieved `Ticket Priority Guidelines` evidence.

| Scenario | Expected | Actual | Status |
|---|---|---|---|
| Critical: company-wide VPN outage | Critical; 15 minutes | Critical; 15 minutes; escalation/proposal path passed | PASS |
| High: login failure blocks essential work | High; 1 hour | High; 1 hour | PASS |
| Medium: printer unavailable with workaround | Medium; 4 hours | Medium; 4 hours | PASS |
| Low: approved software install, regular work unaffected | Low; 24 hours | Low; 24 hours; Software classification passed | PASS |

## 6. SQLite Database Testing

Automated ticket tests used isolated temporary SQLite databases. The real database was not reset.

| Capability | Actual result | Status |
|---|---|---|
| Initialization | Schema, indexes, and foreign keys created | PASS |
| Creation after approval | Atomic Open ticket and history event | PASS |
| Unique IDs | IDs such as `RES-0001` generated | PASS |
| Duplicate/concurrent approval | Idempotent; one ticket per proposal | PASS |
| Cancellation | No ticket inserted | PASS |
| Invalid/cross-conversation proposals | Rejected safely | PASS |
| Persistence after restart | Temporary-database smoke passed | PASS |
| Search/filter/pagination | Service tests passed | PASS |
| Statistics/details/history | Service/API tests passed | PASS |
| Valid/invalid transitions | Valid passed; invalid rejected | PASS |

Read-only inspection found existing records `RES-0001`, `RES-0002`, and `RES-0003`; they were preserved.

## 7. Security Testing

| Area | Actual result | Status |
|---|---|---|
| API key protection | No key exposed in frontend, logs, or report | PASS |
| Prompt injection controls | Retrieved text treated as untrusted | PASS — code review |
| SQL injection | Parameterized queries and constraints | PASS — code review/tests |
| Unauthorized ticket creation | Only explicit confirmation persists tickets | PASS |
| Duplicate submission | Unique proposal constraint and idempotency passed | PASS |
| Input validation | Pydantic bounds for messages, history, IDs, notes, actions | PASS |
| Conversation isolation | Cross-conversation confirmation rejected | PASS |
| Tool evidence exposure | Browser receives summaries/source IDs, not full chunks | PASS |
| CORS | Only configured local origins/methods allowed | PASS |

Automated prompt-injection fuzzing, penetration testing, authentication testing, and dependency remediation were **NOT TESTED**. Remaining security limitations are authentication/authorization, production rate limiting, user identity/audit, and secret rotation.

## 8. Frontend Testing

| Area | Actual result | Status |
|---|---|---|
| Assistant route | Chat, citations, activity, and proposals implemented | PASS — build/static verification |
| Tickets route | Live statistics, filters, search, and table implemented | PASS — build/static verification |
| Ticket details route | Details, history, and valid transitions implemented | PASS — build/static verification |
| Knowledge Base route | Live document/index data implemented | PASS — build/static verification |
| Navigation/state | React Router and context implemented | PASS — build/static verification |
| Approve Ticket button | Green/white contrast, focus, loading, disabled states | PASS — code/build |
| Loading/error/empty states | Implemented | PASS — code/build |
| Desktop/tablet/mobile layout | No browser rendering session available | NOT TESTED |
| Browser back/forward/direct routes | No browser automation available | NOT TESTED |
| Accessibility/keyboard/contrast audit | Code supports focus/labels; rendered audit unavailable | NOT TESTED |

Production build passed. Lint completed with non-blocking React Fast Refresh/effect warnings.

## 9. Performance Evaluation

Only measured values are listed.

| Measurement | Actual result | Status |
|---|---:|---|
| Backend import/startup | Approximately 3.24 seconds | MEASURED |
| Cold embedding initialization | Approximately 5.8 seconds | MEASURED |
| First local retrieval | Approximately 247.1 ms | MEASURED |
| Subsequent local retrievals | Approximately 40.7 ms and 19.8 ms | MEASURED |
| Gemini response latency | No completed request; upstream HTTP 503 | NOT MEASURED |
| Agent execution latency | No successful real Gemini run | NOT TESTED |
| Ticket API response time | Not separately benchmarked | NOT TESTED |
| Browser loading performance | No browser profiler | NOT TESTED |

Measurements used the cached embedding model and existing 78-chunk index on Windows. They are not production capacity benchmarks.

## 10. Real Gemini API Testing

| Test | Actual result | Status |
|---|---|---|
| Low-priority software-installation smoke test | Gemini returned HTTP 503 during tool selection | FAILED — upstream service |
| Real response latency | No completed response | NOT TESTED |
| Quota measurement | No quota value available | NOT TESTED |

The API key was not printed or included. No real-model accuracy claim is made.

## 11. Known Limitations

- Authentication and authorization are not implemented.
- The application is a local single-user demonstration.
- Proposal state is process-local until approval.
- Quantitative real-Gemini tool-selection accuracy is not measured.
- Browser visual/accessibility verification was not executed.
- Frontend lint has non-blocking warnings.
- Production rate limiting, monitoring, audit identity, and secret rotation are absent.
- ChromaDB and SQLite require persistent mounted storage for deployment.
- The local embedding model requires startup time and memory.
- External notifications, PDF upload, and admin controls remain deferred.

## 12. Final Conclusion

ResolveAI is ready for local portfolio demonstration. Automated backend tests, deterministic RAG evaluation, SQLite workflows, API validation, security checks, and the frontend production build are passing.

No blocking application defect was found in the executed automated checks. Public deployment remains blocked by missing authentication/authorization, production operational controls, successful real-Gemini availability, and browser-based visual/accessibility verification.

Recommended next steps:

1. Manually inspect the frontend at 1440px, 768px, and 390px.
2. Retry Gemini smoke tests when the configured upstream service is available.
3. Add authentication, authorization, rate limiting, audit logging, and monitoring before public deployment.
4. Use shared persistent storage and a durable proposal/state store for multi-worker deployment.

## Exact Commands Executed

The following commands were executed from the repository root unless noted:

```powershell
.\backend\.venv\Scripts\pytest.exe backend/tests -q
.\backend\.venv\Scripts\python.exe -m pip check
git diff --check
$env:HF_HUB_OFFLINE="1"
.\backend\.venv\Scripts\python.exe backend\scripts\evaluate_retrieval.py --baseline
.\backend\.venv\Scripts\python.exe backend\scripts\evaluate_retrieval.py
```

Frontend commands were executed from `frontend`:

```powershell
npm.cmd run lint
npm.cmd run build
```

Additional verification commands:

```powershell
.\backend\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'backend'); from fastapi.testclient import TestClient; from app.main import app; c=TestClient(app); print(c.get('/api/health').status_code); print(c.get('/api/knowledge-base/stats').status_code); print(c.get('/api/knowledge-base/documents').status_code); print(c.get('/api/tickets').status_code); print(c.get('/api/tickets/stats').status_code)"
.\backend\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('backend/data/resolveai.db'); print(c.execute('select ticket_id,status from tickets order by id').fetchall()); c.close()"
```
