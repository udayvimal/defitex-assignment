# Hiring Desk — Architecture

**Django + DRF backend · React SPA · Groq tool-calling assistant behind a server-enforced approval gate**

**Design rule: the model may read anything the user may read, and may write nothing.**

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Component Architecture](#2-component-architecture)
3. [Request Flow — Ask a Question](#3-request-flow--ask-a-question)
4. [Request Flow — Propose, Approve, Undo](#4-request-flow--propose-approve-undo)
5. [Grounding and Citations](#5-grounding-and-citations)
6. [State Machine — Pending Action](#6-state-machine--pending-action)
7. [CSV Clean-up Pipeline](#7-csv-clean-up-pipeline)
8. [Database Schema](#8-database-schema)
9. [Latency Budget](#9-latency-budget)
10. [Security Model](#10-security-model)
11. [Scaling Considerations](#11-scaling-considerations)
12. [Key Design Decisions](#12-key-design-decisions)

---

## 1. System Overview

```
+-------------------------+        HTTPS / JSON + SSE        +-------------------------------+
|  React SPA (Vercel)     | -------------------------------> |  Django + DRF (Railway)       |
|  tables · board · chat  | <------------------------------- |                               |
+-------------------------+                                  |  core       roles, rules      |
                                                             |  recruiting single write path |
                                                             |  policies   chunks + BM25     |
                                                             |  agent      loop + tools      | ---> Groq (OpenAI-compatible)
                                                             |  actions    gate + audit      |
                                                             +---------------+---------------+
                                                                             |
                                                                   SQLite (local) / Postgres (Neon)
```

---

## 2. Component Architecture

### 2.1 Backend

| App | Responsibility | Key files |
|---|---|---|
| `core` | User + role, every permission rule, domain errors → JSON, health | `permissions.py`, `errors.py` |
| `recruiting` | Jobs, candidates, stage history; **the only code that writes candidates** | `services.py`, `csv_cleaner.py`, `importer.py` |
| `policies` | Upload, clause-level chunking, keyword retrieval | `chunking.py`, `search.py` |
| `agent` | LLM client, tool registry, tool-calling loop, prompt files | `llm.py`, `tools.py`, `loop.py`, `prompts/system.md` |
| `actions` | Pending actions (propose / approve / reject), audit log, undo | `services.py`, `models.py` |

### 2.2 Frontend

| Area | Files | Notes |
|---|---|---|
| Shell | `Layout.tsx` | Sidebar, docked assistant (Ctrl J), global candidate drawer |
| Data | `lib/api.ts`, `lib/hooks.ts` | Typed fetch, SSE reader, `useData` reloads on a `data-changed` event |
| Assistant | `components/chat/*` | Live steps, citation chips, proposal cards |
| Pages | `pages/*` | Candidates, Pipeline, Jobs, Import, Policies, Activity |

Any source chip sets `?candidate=ID` (or navigates to `/policies?clause=ID`), so a citation opens the exact record from any page.

---

## 3. Request Flow — Ask a Question

```
Browser            agent/views         agent/loop            Groq              tools / DB
   |  POST /chat/stream  |                  |                  |                    |
   |-------------------->| validate history |                  |                    |
   |                     |----------------->| system prompt +  |                    |
   |                     |                  | history + tools  |                    |
   |                     |                  |----------------->|                    |
   |                     |                  |<-- tool_calls ---|                    |
   |<-- step "Searching candidates…" -------|                  |                    |
   |                     |                  |-------------------------------------->|
   |                     |                  |<--- rows + source ids (C12, P41) -----|
   |<-- step "Found 26 candidate(s)" -------|                  |                    |
   |                     |                  |----- results --->|                    |
   |                     |                  |<--- answer [C12] |                    |
   |                     |                  | check_citations  |                    |
   |<-- answer + verified sources ----------|                  |                    |
```

- The client may send only `user` / `assistant` text; `system` and `tool` roles are rejected (400).
- At most 6 tool rounds per message, 12 messages of history, 4 000 characters per message, 30 messages / minute per user.

---

## 4. Request Flow — Propose, Approve, Undo

```
model --propose_stage_change--> actions.propose()
                                   | permission check (can_agent_change)
                                   | value validation (same serializer as the API)
                                   | transition check
                                   v
                             PendingAction(status=proposed, base_version=v, token=T)
                                   |
         tool result to model:  {proposal_id, status: waiting_for_human_approval}   <- no token
         SSE event to browser:  {proposal, approval_token: T}                       <- token
                                   |
user clicks Approve --POST /actions/{id}/approve {token:T}--> actions.approve()
                                   | lock row (select_for_update)
                                   | proposer only · token compare_digest · TTL
                                   | recruiting.update_candidate(expected_version=v)
                                   |    -> permission re-check -> version check -> audit
                                   v
                             status=executed  (second click returns the same result)

Activity -> Undo --POST /audit/{id}/undo--> restore "before" with expected_version = after.version
```

---

## 5. Grounding and Citations

| Layer | Mechanism |
|---|---|
| Data | Every tool result row carries `source: "C12"`; `ToolContext.cite()` records it with a label |
| Policy | Numbered clauses are chunks; `search_policy` returns `source: "P41"` + section `§3.2 …` |
| Prompt | `prompts/system.md`: answer only from tool results, cite after each fact, say "I don't know" |
| Server check | `loop.check_citations` keeps only ids returned **in this turn**; unknown ids are removed and reported as `invalid_citations` |
| Retrieval floor | BM25 `MIN_SCORE = 1.5` — "relocation allowance" returns `[]`, so there is nothing to cite |
| UI | Chips render only verified sources and open the record / clause |

### BM25 vs. embeddings

| | BM25 (chosen) | Embeddings |
|---|---|---|
| Memory | ~0 MB | PyTorch model 300+ MB, or a paid API per query |
| Explainability | Shows matched words | Opaque similarity |
| Fit for policy Q&A | Questions reuse policy vocabulary | Better for paraphrase |
| Off-topic detection | Score floor → empty | Needs a tuned threshold |

*Trade-off:* paraphrased questions can miss; a small synonym map (salary → compensation, start → join, bgv → background verification) covers recruiter vocabulary.

---

## 6. State Machine — Pending Action

```
                 +-----------+
                 | PROPOSED  |---- reject ----------------------> +-----------+
                 +-----------+                                    | REJECTED  |
                   |   |   |                                      +-----------+
     approve:      |   |   +-- record version changed ----------> +-----------+
     token ok,     |   |                                          |  STALE    |
     role ok,      |   +------ TTL (15 min) passed -------------> +-----------+
     version ok    |                                              |  EXPIRED  |
                   |          role lost since proposal ---------> +-----------+
                   v                                              |  FAILED   |
             +-----------+                                        +-----------+
             | EXECUTED  |---- undo (once, if unchanged since) -> +-----------+
             +-----------+                                        |  UNDONE   |
                                                                  +-----------+
```

Failed approvals record **why** (`stale`, `expired`, `failed`) before the error is returned, so the audit trail is complete.

---

## 7. CSV Clean-up Pipeline

```
bytes -> decode (utf-8-sig / cp1252 / latin-1) -> sniff delimiter (, ; tab |)
      -> map headers ("Email ID", "NP", "Applied For" ...)
      -> clean each row (pure functions, each returns value + list of fixes)
      -> merge duplicate emails (later non-empty values win)
      -> reject: no/invalid email, no name, unknown or closed job, already in DB, not your job
      -> ImportReport (preview, nothing written)  --commit-->  services.create_candidate per row
```

| Messy input | Clean value | Rule |
|---|---|---|
| `Immediate`, `0` | 0 days | immediate joiner |
| `3` | 90 days | no unit and ≤ 6 → months |
| `60-90 days` | 90 days | range → upper bound |
| `serving notice` + LWD `15/12/2026` | available from 16 Dec 2026 | day after last working day |
| `24,00,000` / `85k per month` / `1.2 Cr` | 24 / 10.2 / 120 LPA | unit conversion |
| `098100-22334` | `+919810022334` | Indian mobile normalisation |
| `vikram@example` | row rejected | never guess an email |
| `Sr. Backend Engg` | Senior Backend Engineer | abbreviation-aware title match |

---

## 8. Database Schema

```sql
core_user        (id, username, password, first_name, last_name, role)       -- recruiter | hiring_manager | viewer
recruiting_job   (id, title, team, location, status, recruiter_id, hiring_manager_id, ...)
recruiting_candidate (id, full_name, email UNIQUE, phone, job_id, stage, notice_period_days,
                      available_from, expected_ctc_lpa, experience_years, skills, notes,
                      version, created_at, updated_at)          -- INDEX(stage), INDEX(notice_period_days)
recruiting_stageevent (id, candidate_id, from_stage, to_stage, actor_id, via, created_at)
recruiting_importreport (id, filename, uploaded_by_id, committed, summary JSON, rows JSON)
policies_policydocument (id, title, filename, text, uploaded_by_id)
policies_policychunk    (id, document_id, ordinal, section, text)
actions_pendingaction   (id, kind, status, candidate_id, base_version, before JSON, changes JSON,
                         reason, proposed_by_id, approval_token UNIQUE, expires_at, decided_by_id, error)
actions_auditlog        (id, actor_id, action, via, entity_type, entity_id, entity_label,
                         before JSON, after JSON, pending_action_id, undo_of_id UNIQUE)
```

---

## 9. Latency Budget

```
"Who can join soon?"  (approximate split; one measured end-to-end run: 3.7 s, Groq gpt-oss-120b)
  model call 1 (choose tools) ........ ~1.0 s
  tools (SQL + BM25) ................. < 30 ms
  model call 2 (write answer) ........ ~2.5 s
  citation check ..................... < 1 ms
  ------------------------------------------
  total .............................. ~3.5–4 s   (first step streams to the user after the first model call)
```

---

## 10. Security Model

| Threat | Mitigation |
|---|---|
| Model writes data on its own | Write tools only create `PendingAction`; the only executor is an HTTP endpoint |
| Model / injected text approves its own proposal | Approval token goes to the browser only; never in model context (tested) |
| UI-only check bypassed with `curl` | Token + proposer + role + version all checked server-side |
| Approving stale data | `base_version` must equal current `version` → 409 STALE |
| Double click / retry | Row lock + idempotent `executed` return |
| Prompt injection in notes | Returned as `untrusted_notes`; prompt rule; field allow-list; role rules still apply |
| Mass changes | Max 5 proposals per message, each needs its own click |
| Over-privileged assistant | `AGENT_EDITABLE_FIELDS` excludes name, email, phone, job; no delete tool |
| Client-injected system prompt | Only `user` / `assistant` roles accepted |
| Secrets | Env vars only; `.env` git-ignored; tokens via `secrets.token_urlsafe(32)` |
| Abuse / cost | 30 chat requests / min / user; 4 000 chars per message |

---

## 11. Scaling Considerations

```
today:   1 gunicorn process x 4 threads, SQLite or one Postgres, BM25 scored per query
next:    Postgres full-text (tsvector) for candidates and policy when chunks > ~10k
         Redis-backed throttling + a shared cache for policy term stats
         chat transcripts persisted per user for audit
         async worker (uvicorn) if many concurrent SSE streams
```

---

## 12. Key Design Decisions

### 12.1 One write path
All writes — form, board, import, assistant, undo — call `recruiting/services.update_candidate`. Permission, version, transition and audit rules exist once.
*Trade-off:* the API views are thin and slightly less "DRF-idiomatic".

### 12.2 Propose / approve instead of confirm-in-chat
The assistant cannot be talked into writing, because it has no tool that writes.
*Trade-off:* one extra click per change.

### 12.3 Optimistic concurrency (version) over locks
Cheap, works across tabs and people, and protects proposals that wait for approval.
*Trade-off:* the user sometimes has to reload and retry.

### 12.4 Clause-level chunks
Citing `§3.2` is verifiable by a human in seconds; citing "the policy" is not.
*Trade-off:* unnumbered documents fall back to paragraph chunks with heading labels.

### 12.5 Strict stage transitions
Matches policy §1.2 (no skipping stages) and makes an injected "hire everyone" fail twice: role and transition.
*Trade-off:* correcting a mistaken move uses Undo, not an arbitrary jump.

---

*Architecture version 1.0 — 2026-12-05*
