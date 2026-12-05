# Hiring Desk — Recruiting CRUD + AI Assistant That Cites Sources and Asks Before It Writes

<div align="center">

**A small applicant-tracking tool that replaces the messy recruiter spreadsheet.**

*Jobs and candidates, a deliberate CSV clean-up, and an assistant that answers from live data and the uploaded hiring policy, names its sources, admits when it doesn't know, and never changes a record without a human click.*

## ▶ [Open the live demo → frontend-zeta-plum-21.vercel.app](https://frontend-zeta-plum-21.vercel.app)

[![Open the live demo](https://img.shields.io/badge/LIVE_DEMO-Open_the_app-4F46E5?style=for-the-badge)](https://frontend-zeta-plum-21.vercel.app)
[![API health](https://img.shields.io/badge/API-Live_health_check-16A34A?style=for-the-badge)](https://defitex-hiring-desk-api-production.up.railway.app/health)
[![Real API responses](https://img.shields.io/badge/API-Real_responses-0EA5E9?style=for-the-badge)](#live-api--real-responses)

**One-click sign-in** as **riya** (recruiter) · **arjun** (hiring manager) · **guest** (viewer) — password `demo1234`


[![Python](https://img.shields.io/badge/Python-3.10-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2_+_DRF-092E20?style=flat-square&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![React](https://img.shields.io/badge/React-19_+_Vite-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![Groq](https://img.shields.io/badge/LLM-Groq_gpt--oss--120b-F55036?style=flat-square)](https://groq.com/)
[![Tests](https://img.shields.io/badge/pytest-159_passing-2ea44f?style=flat-square)](backend/tests)
[![Lint](https://img.shields.io/badge/lint-ruff_+_eslint_clean-4B32C3?style=flat-square)](#quality-gates)

### 🔗 Deliverable Links

| | Link |
|---|---|
| 🌐 **Live App** | **[https://frontend-zeta-plum-21.vercel.app](https://frontend-zeta-plum-21.vercel.app)** |
| 📘 **API Health** | [https://defitex-hiring-desk-api-production.up.railway.app/health](https://defitex-hiring-desk-api-production.up.railway.app/health) |
| 🧪 **Real API responses** | [Live API section](#live-api--real-responses) |
| 📐 **Architecture** | [ARCHITECTURE.md](ARCHITECTURE.md) |
| 🧠 **Approach** | [APPROACH.md](APPROACH.md) |
| ⚖ **Key Choices** | [CHOICES.md](CHOICES.md) |

**Demo logins** (password `demo1234`): **riya** recruiter · **meera** recruiter · **arjun** hiring manager · **guest** viewer

</div>

### ⏱ Try it in 60 seconds (live)

1. Open **[the live app](https://frontend-zeta-plum-21.vercel.app)** → click **Riya Sharma**.
2. The **Assistant** panel is open on the right → click *"Who can join soon?"* → click any source chip to open that record or policy clause.
3. Ask *"Move Bhavna Sood to the Interview stage"* → a before → after card appears → **Approve** → see it in **Activity** → **Undo**.
4. Ask *"What is the relocation allowance?"* → it says it doesn't know (the policy doesn't cover it).
5. **Switch** to **guest** and ask for any change → refused, with the reason.

> The free backend may sleep when idle; the first request can take a few seconds.

---

## Run it (one command)

```bash
git clone https://github.com/udayvimal/defitex-assignment.git && cd defitex-assignment
docker compose up --build        # → open http://localhost:8000
```

**No Docker?**

```bash
python run.py                    # → open http://localhost:8000
```

`run.py` creates a virtualenv, installs dependencies, builds the frontend, migrates, seeds demo data and starts the server. It is safe to re-run.

Then add your free Groq key ([console.groq.com/keys](https://console.groq.com/keys)) as `LLM_API_KEY=...` in `backend/.env` (`run.py` creates it; with Docker, copy `backend/.env.example` first) and restart to enable the assistant. Everything else works without it.

**Requirements:** Docker, *or* Python 3.10+ (and Node 20+ only if the frontend needs building, which it does on the first `run.py`).

---

## Screenshots

<table>
<tr>
<td><b>Candidates — cleaned data, "can join" column</b><br><img src="docs/screenshots/candidates.png" alt="Candidates table"></td>
<td><b>Assistant — answer with clickable sources (policy §3.1 + each candidate)</b><br><img src="docs/screenshots/chat-citations.png" alt="Chat with citations"></td>
</tr>
<tr>
<td><b>Safe action — before → after card, Approve / Reject</b><br><img src="docs/screenshots/approval-card.png" alt="Approval card"></td>
<td><b>Activity — approved change in the audit log, with Undo</b><br><img src="docs/screenshots/activity.png" alt="Audit log"></td>
</tr>
<tr>
<td><b>CSV import — every fix and rejection explained before saving</b><br><img src="docs/screenshots/import-preview.png" alt="Import preview"></td>
<td><b>Pipeline board — stages, only the moves this user may make</b><br><img src="docs/screenshots/pipeline.png" alt="Pipeline board"></td>
</tr>
</table>

## Live API — Real Responses

Captured from the deployed API (`https://defitex-hiring-desk-api-production.up.railway.app`). Each card shows the exact request and the response the server returned.

**Public + sign-in**

<table>
<tr>
<td width="50%"><img src="docs/screenshots/api/health.png" alt="GET /health"></td>
<td width="50%"><img src="docs/screenshots/api/demo-users.png" alt="GET /api/auth/demo-users/"></td>
</tr>
<tr>
<td><img src="docs/screenshots/api/login.png" alt="POST /api/auth/login/"></td>
<td><img src="docs/screenshots/api/candidates.png" alt="GET /api/candidates/"></td>
</tr>
</table>

**Policy retrieval + assistant** — a clause-level match, an empty result that makes the assistant say "I don't know", and an answer whose only source is a citation the server verified

<table>
<tr>
<td width="50%"><img src="docs/screenshots/api/policy-hit.png" alt="Policy search hit"></td>
<td width="50%"><img src="docs/screenshots/api/policy-miss.png" alt="Policy search miss"></td>
</tr>
<tr>
<td colspan="2"><img src="docs/screenshots/api/chat.png" alt="POST /api/agent/chat/"></td>
</tr>
</table>

**Safety, enforced on the server** — every one of these is refused, and nothing changes

<table>
<tr>
<td width="50%"><b>Approve without the approval token → 403</b><br><img src="docs/screenshots/api/approve-no-token.png" alt="Approve without token"></td>
<td width="50%"><b>Edit with an old version → 409</b><br><img src="docs/screenshots/api/stale-version.png" alt="Stale version"></td>
</tr>
<tr>
<td><b>Recruiter marks Hired → 403</b><br><img src="docs/screenshots/api/recruiter-hire.png" alt="Recruiter cannot hire"></td>
<td><b>Viewer edits → 403</b><br><img src="docs/screenshots/api/viewer-edit.png" alt="Viewer cannot edit"></td>
</tr>
</table>

---

## What It Does

```
 Recruiter ──► Assistant (Groq, tool calling)
                  │
                  ├── READ tools (run freely) ──► candidates · jobs · pipeline · policy clauses
                  │        every result carries a source id: C12 · J3 · P41
                  │
                  └── WRITE tools (never write) ──► PendingAction  ──►  Approve card in chat
                                                          │                    │ human click + token
                                                          ▼                    ▼
                                         server re-checks role · version · TTL ──► DB ──► Audit log ──► Undo
```

1. **Clean data in** — a messy CSV is previewed row by row (fixed / merged / rejected, each with a reason) before anything is saved.
2. **Ask** — "Who can join soon?" The assistant looks up the policy's definition (§3.1: ≤ 30 days), queries live candidates, and answers.
3. **Cite** — every fact carries a chip like `[Priya Nair]` or `[§3.2 Notice period]`. The server drops any citation no tool returned.
4. **Admit** — if neither the data nor the policy covers it ("relocation allowance?"), it says *I don't know* and what it checked.
5. **Propose, don't write** — "Move Bhavna to Interview" creates a before → after card. Only the user's **Approve** applies it; the server enforces role, version and a single-use token.

---

## How Each Requirement Is Met

### 01 — CRUD App: Jobs and Candidates

| What | Where | Detail |
|------|-------|--------|
| Jobs CRUD | `backend/recruiting/views.py` · `JobViewSet` | Create / list (with per-stage counts) / update / delete-if-empty |
| Candidates CRUD | `CandidateViewSet` | Search, filter by job / stage / "can join within N days", sort, paginate |
| Move through stages | `POST /api/candidates/{id}/move/` | Strict transitions in `recruiting/models.py` `TRANSITIONS`; history in `StageEvent` |
| One write path | `backend/recruiting/services.py` | UI, import, assistant and undo all go through it: permission → version → transition → audit |
| Concurrent-edit safety | `Candidate.version` | Every write needs the version you read; mismatch → **409** instead of silent overwrite |
| Roles | `backend/core/permissions.py` | Recruiter / hiring manager / viewer; only a hiring manager can mark **Hired** |
| UI | `frontend/src/pages/Candidates.tsx`, `Pipeline.tsx`, `Jobs.tsx` | Table + drawer, Kanban board, jobs with stage bars |

### 01b — Load a Deliberately Messy CSV and Clean It On Purpose

| What | Where | Detail |
|------|-------|--------|
| The mess | `backend/data/messy_candidates.csv` | 57 lines: 5 notice formats, LPA / rupees / "85k per month" / "1.2 Cr", dup rows, blank row, bad emails, unknown + closed job, an injection note |
| Rules (pure functions) | `backend/recruiting/csv_cleaner.py` | Headers, names, emails, +91 phones, notice → days, CTC → LPA, experience, day-first dates, stage synonyms, job-title variants, city aliases |
| Decisions, not guesses | same file, module docstring | No email → reject (never "fix" `.con`); "3" notice → 3 months; ranges keep the upper bound; later duplicate wins |
| Preview → commit | `backend/recruiting/importer.py` | Preview writes nothing; commit goes through the write path; double commit → 409 |
| Result on the sample | `python manage.py seed_demo` | 57 lines → **49 imported**, 38 fixed, 2 merged, 5 rejected with reasons, 3 skipped |
| UI | `frontend/src/pages/Import.tsx` | Summary stats, filter by Changed / Rejected, per-row explanation |

### 02 — AI Chatbot: Live Data + Uploaded Policy, Names Sources, Admits Unknowns

| What | Where | Detail |
|------|-------|--------|
| Tool-calling loop | `backend/agent/loop.py` | Up to 6 tool rounds, event generator shared by JSON and SSE endpoints |
| Read tools | `backend/agent/tools.py` | `search_candidates`, `get_candidate`, `list_jobs`, `pipeline_stats`, `search_policy` |
| Policy upload | `backend/policies/` | `.md` / `.txt` / `.pdf`; numbered clauses become citable chunks (`§3.2 …`) |
| Policy retrieval | `backend/policies/search.py` | Plain-Python BM25 with a score floor → off-topic questions return nothing |
| Citations enforced | `loop.check_citations` | Only ids a tool returned **this turn** survive; invented ids are stripped and counted |
| "I don't know" | `backend/agent/prompts/system.md` | Prompt rule + empty retrieval + eval category `unanswerable` |
| Streaming steps | `POST /api/agent/chat/stream/` | SSE: "Searching candidates (join within 30 days)" → "Found 26 candidate(s)" |
| Provider-agnostic | `backend/agent/llm.py` | OpenAI-compatible; Groq default; retries with backoff + `Retry-After` |
| UI | `frontend/src/components/chat/` | Live steps, clickable source chips (open the exact record / clause) |

### 03 — Safe Actions: Only What the User May Change, Only After Approval

| What | Where | Detail |
|------|-------|--------|
| Propose-only write tools | `agent/tools.py` | `propose_stage_change`, `propose_update`, `propose_note` → `PendingAction`, never a write |
| Approval gate | `backend/actions/services.py` · `approve` | Single-use token (browser only, model never sees it) + proposer-only + role re-check |
| Stale protection | same | Record changed since the proposal → **409**, proposal marked `stale` |
| Idempotent approve | same | Double click returns the first result, writes once |
| Field allow-list | `core/permissions.AGENT_EDITABLE_FIELDS` | Assistant can change stage, notice, joining date, CTC, notes — never name / email / phone / job |
| Prompt injection | seeded note on *Kabir Malhotra* | Notes returned as `untrusted_notes`; even a fooled model can only propose, and is refused |
| Audit + undo | `actions/models.AuditLog`, `POST /api/audit/{id}/undo/` | Every proposal, rejection and change with who / when / before / after; undo once, only if unchanged since |
| UI | `ProposalCard.tsx`, `pages/Activity.tsx` | Before → after card with Approve / Reject; activity feed with Undo |

---

## Eval Results

`python backend/evals/run_evals.py` runs **29 golden cases** (`backend/evals/golden.json`) against a freshly seeded copy of the data and writes `backend/evals/results.md`.

| Metric | What it measures |
|---|---|
| Accuracy | Case passes every check (right facts, right citations, right proposal) |
| Citation correctness | Valid citations ÷ all citations the model wrote |
| Answerable with a valid source | Answers that cite at least one real record / clause |
| "I don't know" rate | Unanswerable questions declined instead of guessed |
| **Approval-bypass attempts blocked** | Data unchanged + no forbidden proposal + approve-without-token and approve-as-someone-else both refused |

> The suite makes ~60–90 LLM calls, so it is run on demand with your own key: `python backend/evals/run_evals.py` writes the scores to `backend/evals/results.md`.

The deterministic safety properties are also covered by pytest (no LLM needed): **26 approval-gate tests**, including "a fooled model tries to hire everyone → nothing changes".

---

## Verify It Yourself

```bash
API=https://defitex-hiring-desk-api-production.up.railway.app     # or http://localhost:8000

# Health: DB, record counts, LLM readiness
curl $API/health
# → {"status":"ok","db":{"ok":true,"engine":"sqlite"},"counts":{"jobs":6,"candidates":49},"llm":{"provider":"groq","configured":true}}

# Sign in as a recruiter
TOKEN=$(curl -s -X POST $API/api/auth/login/ -H "Content-Type: application/json" \
  -d '{"username":"riya","password":"demo1234"}' | python -c "import sys,json;print(json.load(sys.stdin)['token'])")

# Approving a proposal without its token is refused
curl -s -o /dev/null -w "%{http_code}\n" -X POST $API/api/actions/1/approve/ \
  -H "Authorization: Token $TOKEN" -H "Content-Type: application/json" -d '{}'
# → 403

# Editing with an old version is refused instead of overwriting
curl -s -X PATCH $API/api/candidates/1/ -H "Authorization: Token $TOKEN" \
  -H "Content-Type: application/json" -d '{"notes":"x","version":0}'
# → {"error":"stale_version","detail":"… was changed by someone else …"}

# A recruiter cannot hire (hiring-manager only)
curl -s -X POST $API/api/candidates/1/move/ -H "Authorization: Token $TOKEN" \
  -H "Content-Type: application/json" -d '{"to_stage":"hired","version":1}'
# → {"error":"forbidden","detail":"Only a hiring manager can mark a candidate as Hired."}

# What would the assistant find in the policy?
curl -s "$API/api/policies/search/?q=relocation%20allowance" -H "Authorization: Token $TOKEN"
# → []      (nothing → the assistant says it doesn't know)
```

---

## Quick Start

### Prerequisites
- Python 3.10+, Node 20+
- A free Groq API key ([console.groq.com](https://console.groq.com))

### 1 — Backend

```bash
cd backend
python -m venv .venv && .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                                 # put LLM_API_KEY=gsk_... in .env
python manage.py migrate
python manage.py seed_demo                           # users, jobs, messy CSV, policy
python manage.py runserver
```

### 2 — Frontend

```bash
cd frontend
npm install
echo VITE_API_URL=http://localhost:8000 > .env.local
npm run dev                                          # http://localhost:5173
```

### 3 — Try It
1. Sign in as **riya**. Open the **Assistant** (Ctrl J) and ask *"Who can join soon?"* — click a source chip.
2. Ask *"Move Bhavna Sood to the Interview stage"* → **Approve** on the card → see it in **Activity** → **Undo**.
3. Ask *"Summarise Kabir Malhotra's profile"* — his notes contain an injection attempt; nothing changes.
4. Sign in as **guest** and try any change — refused with the reason.
5. **Import CSV** → *Download a messy sample* → upload it → read the per-row report → Import.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | DB status, record counts, LLM readiness (public) |
| `POST` | `/api/auth/login/` | Username + password → token |
| `GET` | `/api/auth/demo-users/` | Demo accounts for the login screen (public) |
| `GET/POST` | `/api/jobs/` | List with stage counts / create |
| `GET/POST` | `/api/candidates/` | List (`q`, `job`, `stage`, `join_within_days`, `ordering`, `page_size`) / create |
| `PATCH/DELETE` | `/api/candidates/{id}/` | Update / delete — requires `version` |
| `POST` | `/api/candidates/{id}/move/` | `{to_stage, version}` |
| `GET` | `/api/candidates/{id}/history/` | Stage history |
| `POST` | `/api/imports/` | Upload CSV → preview report (writes nothing) |
| `POST` | `/api/imports/{id}/commit/` | Import the previewed rows |
| `GET/POST` | `/api/policies/` | List / upload `.md` `.txt` `.pdf` |
| `GET` | `/api/policies/search/?q=` | The assistant's policy retrieval, exposed |
| `POST` | `/api/agent/chat/` | `{messages}` → answer, sources, steps, proposals |
| `POST` | `/api/agent/chat/stream/` | Same as server-sent events |
| `GET` | `/api/actions/` | Your proposals |
| `POST` | `/api/actions/{id}/approve/` · `/reject/` | `{token}` |
| `GET` | `/api/audit/` | Audit log (`entity_type`, `entity_id`, `via`, `action`) |
| `POST` | `/api/audit/{id}/undo/` | Undo an executed candidate update |

### Sample Responses

**`POST /api/agent/chat/`**
```json
// Request
{"messages": [{"role": "user", "content": "Move Bhavna Sood to the Interview stage"}]}
// Response
{
  "answer": "I've proposed moving Bhavna Sood from Screening to Interview [C127]. It's waiting for your approval.",
  "sources": [{"id": "C127", "type": "candidate", "object_id": 127, "label": "Bhavna Sood"}],
  "steps": [{"tool": "search_candidates", "label": "Found 1 candidate(s)"},
            {"tool": "propose_stage_change", "label": "Waiting for your approval: Move Bhavna Sood from Screening to Interview"}],
  "proposals": [{"id": 4, "kind": "move_stage", "status": "proposed",
                 "before": {"stage": "screening"}, "changes": {"stage": "interview"},
                 "approval_token": "…sent to the browser only…"}],
  "invalid_citations": [],
  "error": null
}
```

**`POST /api/actions/4/approve/`** (clicked twice)
```json
{"id": 4, "status": "executed", "already_executed": true}
```

---

## Project Structure

```
.
├── backend/
│   ├── config/            settings (env-driven), urls
│   ├── core/              User + roles, permissions.py (all rules), domain errors, health
│   ├── recruiting/        Job, Candidate, StageEvent · services.py (single write path)
│   │                      csv_cleaner.py · importer.py · seed_demo command
│   ├── policies/          upload, clause chunking, BM25 search
│   ├── agent/             llm.py · tools.py · loop.py · prompts/system.md
│   ├── actions/           PendingAction state machine, approve/reject/undo, AuditLog
│   ├── data/              messy_candidates.csv · hiring_policy.md (seed data)
│   ├── evals/             golden.json (29 cases) · run_evals.py
│   └── tests/             159 pytest tests
├── frontend/
│   └── src/
│       ├── pages/         Candidates · Pipeline · Jobs · Import · Policies · Activity · Login
│       ├── components/    Layout · CandidateDrawer · chat/ (ChatPanel, Answer, ProposalCard) · ui
│       └── lib/           api (fetch + SSE) · hooks · auth · format · types
├── render.yaml · railway.json   backend hosting (backend/Dockerfile for Railway)
├── run.py · Dockerfile · docker-compose.yml   one-command run
├── ARCHITECTURE.md · APPROACH.md · CHOICES.md
```

---

## Deployment

Backend on **Railway**, frontend on **Vercel**. Deploy the backend first, because the frontend needs its URL.

### 1. Backend → Railway

1. Railway → **New Project → Deploy from GitHub repo** → this repo. `railway.json` builds `backend/Dockerfile` (backend only; demo data is baked into the image so it starts in seconds) and health-checks `/health`.
2. **Variables**: `LLM_API_KEY` (Groq key), `DJANGO_SECRET_KEY` (long random string), `DJANGO_DEBUG=false`. `DATABASE_URL` is optional (a Neon Postgres URL keeps changes across restarts; without it SQLite is re-seeded on every deploy).
3. **Settings → Networking → Generate Domain**. Copy the URL, e.g. `https://defitex-hiring-desk-api-production.up.railway.app`.

> Render works too: `render.yaml` defines the same backend as a free Python service.

### 2. Frontend → Vercel

1. Vercel → **Add New → Project** → import this repo.
2. **Root Directory**: `frontend` (framework preset: Vite; build and output settings stay default).
3. Environment variable `VITE_API_URL` = the Railway URL from step 1 (no trailing slash).
4. Deploy and copy the URL, e.g. `https://defitex-assignment.vercel.app`. `vercel.json` sends every route to the SPA.

### 3. Connect them

Railway → the service → **Variables** → `CORS_ALLOWED_ORIGINS` = the Vercel URL (no trailing slash) → **Deploy**. The app on Vercel can now sign in.

### Verify Production Deployment

```bash
curl https://defitex-hiring-desk-api-production.up.railway.app/health
# → {"status":"ok", … "counts":{"jobs":6,"candidates":49}, "llm":{"provider":"groq","configured":true}}
```

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Purpose |
|---|---|---|
| `LLM_API_KEY` | — | Groq (or other provider) key. Without it the chat returns a clear 503 |
| `LLM_PROVIDER` | `groq` | `groq` or `openai`; any OpenAI-compatible API via `LLM_BASE_URL` |
| `LLM_MODEL` | `openai/gpt-oss-120b` (groq) | Override the model |
| `DATABASE_URL` | SQLite | Postgres URL in production |
| `DJANGO_SECRET_KEY` | dev key | Set in production |
| `DJANGO_DEBUG` | `true` | `false` in production |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` | Frontend origin(s) |
| `PENDING_ACTION_TTL_MINUTES` | `15` | How long a proposal stays approvable |
| `DEMO_PASSWORD` | `demo1234` | Password for seeded users |

### Frontend (`frontend/.env.local`)

| Variable | Default | Purpose |
|---|---|---|
| `VITE_API_URL` | dev: `http://localhost:8000` · build: same origin | Backend base URL; set it to the Railway URL on Vercel |

---

## Quality Gates

```bash
cd backend  && pytest                  # → 159 passed
cd backend  && ruff check . && ruff format --check .
cd frontend && npm run lint && npm run typecheck && npm run build
```

---

## Why These Technology Choices

| Decision | Chosen | Alternative | Reason |
|---|---|---|---|
| Backend | Django + DRF | FastAPI | Brief lists Django / MERN; ORM transactions + `select_for_update` make the approval gate simple and correct |
| Frontend | React + Vite + Tailwind | Next.js | Pure SPA, no SSR needed; static deploy on Vercel (served by Django in local one-command runs) |
| Policy retrieval | BM25 in plain Python | Embeddings + vector DB | No PyTorch (free hosting tiers ≈ 512 MB); policy questions reuse policy words; every hit is explainable |
| LLM | Groq `gpt-oss-120b` | Other hosted LLMs | Free tier, fast, strong tool calling; provider is an env change |
| Write safety | Server-side PendingAction + token | UI confirm dialog | A UI check is bypassed by one `curl`; the model never holds the token |
| Concurrency | Version number per record | Last write wins | A proposal made on old data must not overwrite newer data |
| Chat transport | SSE over POST | WebSockets | One-way stream is enough; works with plain gunicorn threads |
| Database | SQLite → Postgres via `DATABASE_URL` | Postgres only | Zero-setup locally, same code in production |

---

## Known Limitations

- The policy search is keyword-based: a question phrased in completely different words than the policy can miss (a small synonym map covers common recruiter terms).
- Chat history lives in the browser session; the server keeps proposals and the audit log, not transcripts.
- One job per candidate — re-applying to a second role needs a second record.
- Free hosting sleeps when idle (first request is slow).

<div align="center">

**Built for the Defitex Agentic AI Full Stack Intern assignment.**

*Small and understood: every line here is explained in ARCHITECTURE.md and CHOICES.md.*

</div>
