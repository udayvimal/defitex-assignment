# Choices — AI Suggested X, I Built Y

AI coding tools were used for this project. These are the places where I did not take the first suggestion, and why.

---

### 1. Approval: UI confirm dialog → server-side gate with a token

- **AI suggested:** a "Are you sure?" modal in React before calling the update endpoint.
- **I built:** `PendingAction` rows, an approve endpoint that checks a single-use token, the proposer, the role (again) and the record version.
- **Why:** a UI check is bypassed by one `curl`. The model never holds the token, so even a manipulated model cannot approve its own change. Tested in `test_approval_gate.py`.

### 2. Policy search: embeddings → BM25 in plain Python

- **AI suggested:** `sentence-transformers` + a vector store.
- **I built:** clause-level chunks and a 60-line BM25 with a minimum score.
- **Why:** PyTorch alone exceeds a free hosting tier's ~512 MB. Policy questions reuse the policy's words, matches are explainable, and the score floor gives a clean "nothing found" signal for "I don't know".

### 3. Citations: trust the model → verify on the server

- **AI suggested:** ask the model to list its sources at the end of the answer.
- **I built:** source ids in every tool row; the server keeps only ids returned in the current turn and reports the rest as `invalid_citations`.
- **Why:** a model can invent a plausible "[Candidate #12]". Verification makes a wrong citation impossible to display.

### 4. CSV cleaning: "fix" everything → reject what can't be read with confidence

- **AI suggested:** auto-correct emails like `name@gmail.con` and default unknown jobs to the first job.
- **I built:** invalid email → row rejected with a reason; unknown or closed job → rejected; every other fix listed per row; preview before import.
- **Why:** a wrong guess sends an offer to a stranger or puts a candidate in the wrong pipeline. The report makes every decision reviewable.

### 5. Concurrency: last write wins → version numbers

- **AI suggested:** a plain `PATCH`.
- **I built:** every write sends the version it read; mismatch → 409. Proposals store `base_version`.
- **Why:** an approval can arrive minutes after the proposal. Without a version, it would silently overwrite a colleague's newer edit.

### 6. Model choice: the default I assumed → the one the API actually lists

- **AI suggested:** `llama-3.3-70b-versatile` on Groq.
- **I built:** checked Groq's `/models` with my key; the old default was gone, so the default is `openai/gpt-oss-120b`, overridable with `LLM_MODEL`.
- **Why:** model catalogues change; the code should not hard-depend on one name.
