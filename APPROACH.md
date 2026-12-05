# Approach

Before writing code I broke the brief into four hard questions. Every design choice in this repo answers one of them.

---

## 1. How does the assistant know what is true?

**Risk:** an LLM answers fluently whether or not it has the facts.

| Decision | Where |
|---|---|
| The model has no data of its own; every fact comes from a tool call made in this turn | `agent/tools.py`, `prompts/system.md` |
| Each tool row carries a source id (`C12`, `J3`, `P41`) | `ToolContext.cite` |
| The server strips any citation a tool did not return | `loop.check_citations` |
| Policy retrieval has a score floor, so "relocation allowance" returns nothing to cite | `policies/search.py` |
| Policy terms ("join soon") are looked up, not assumed | prompt rule + `search_policy` |

## 2. How do we make writes safe?

**Risk:** the model, or text inside a record, causes a change nobody intended.

| Decision | Where |
|---|---|
| The assistant has no write tool — only `propose_*` | `agent/tools.py` |
| A proposal is applied only through an HTTP endpoint with a token the model never sees | `actions/services.approve` |
| Permissions are checked at proposal **and** at approval | `core/permissions.can_agent_change` |
| Stale proposals fail instead of overwriting | `base_version` vs `Candidate.version` |
| Free text is labelled `untrusted_`; the field allow-list excludes contact details | `tools.get_candidate`, `AGENT_EDITABLE_FIELDS` |

## 3. How does a human stay in control?

**Risk:** a safe backend with a UI that hides what is about to happen.

| Decision | Where |
|---|---|
| Before → after card with Approve / Reject for every proposal | `ProposalCard.tsx` |
| CSV import is preview-first, with a reason for every fix and rejection | `importer.preview`, `Import.tsx` |
| Every change is in Activity with who / when / before / after, and can be undone once | `AuditLog`, `Activity.tsx` |
| Roles are visible on login; refusals explain the rule | `Login.tsx`, `permissions.Decision.reason` |

## 4. How do we prove it works?

**Risk:** "it worked in my demo".

| Decision | Where |
|---|---|
| 159 pytest tests, including 26 for the approval gate and a "fooled model tries to hire everyone" case | `backend/tests/` |
| 29-case eval suite scoring accuracy, citation correctness, "I don't know" rate and bypass blocking | `backend/evals/` |
| `curl` commands in the README that a reviewer can run against the live API | `README.md` |
| Lint and type checks clean on both sides | ruff, ESLint (strict), `tsc` |

---

## Build order

1. CRUD + CSV cleaner + tests
2. Policy upload + search
3. Read-only assistant with verified citations
4. Approval gate + undo
5. Evals
6. UI
7. Lint, docs, deploy

Each step was committed separately, so the history shows the order above.
