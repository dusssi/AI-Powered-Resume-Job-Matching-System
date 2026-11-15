# Career Copilot — proposed contract (pending review)

> **Read this first.** No PRD, design note or README section for Career Copilot existed in this repository
> before this document. Everything below is **reverse-engineered from the implementation** on branch
> `arena/da06e582-ai-powered-resume-job-matching` (base `f4b9558`) and is therefore a *proposal for review*,
> not an established requirement. Requirement gaps are listed in §11 and in
> [`audit-resume-ai-lab-copilot.md`](audit-resume-ai-lab-copilot.md) (finding CP-01).
>
> Nothing here overrides the PRD v3 truthfulness rules; where the code and those rules differ, the code is
> the thing to fix.

---

## 1. Scope

An authenticated **candidate-only** chat assistant that answers career questions using **only** the
candidate's own stored data, reached through a fixed allowlist of read-only tools.

**In scope**

* Persistent conversations (create, list, load, delete) scoped to the authenticated candidate.
* Answers grounded in: resume metadata + extracted skills; stored match scores for a job the candidate has
  already matched; skill gap between the candidate's skills and a stored job description.
* Explicit provenance per assistant message ("Sources used").
* Bounded, fail-closed execution: no shell, SQL, arbitrary network, file access, or write tools.

**Out of scope (by construction)**

* Applying to jobs, editing resumes, exporting files, or any state-changing action.
* Recruiter access (all routes are candidate-only).
* General world knowledge presented as the candidate's own facts.
* Streaming responses; token/cost accounting (see CP-07).

## 2. Safety invariants

| Invariant | Where it is enforced |
| --- | --- |
| Identity is server-derived; never from model output | `ActorContext(user_id, role)` built from the JWT dependency (`api/career_copilot.py`), `copilot_runtime.py` |
| Only allowlisted tools exist; names validated (`^[a-z][a-z0-9_]{1,63}$`) | `ToolRegistry.register` |
| Write tools must declare `requires_approval` and be pre-approved per actor; there are currently **no** write tools | `ToolRegistry.register` / `execute` |
| Tool arguments are schema-validated; unknown fields rejected; validation details not echoed | `ToolDefinition.args_model` (`extra="forbid"`), `ToolRuntimeError("invalid_arguments")` |
| Handlers can only reach owned rows (`user_id == actor.user_id`) | `copilot_product_tools.get_owned_resume` / `get_owned_match` |
| Exceptions never leak SQL, provider URLs, tokens or resume text | `ToolRegistry.execute` maps any exception to `tool_failed` |
| Bounded reasoning | ≤ 4 model rounds, ≤ 4 tool calls per turn, shared `ToolCallBudget` (max 4), ≤ 8 000 chars message/assistant text, ≤ 20 000 chars and ≤ 10 messages of history |
| Provider credentials stay server-side; base URL must be HTTPS | `copilot_provider.OpenRouterProvider` |
| Missing provider configuration is reported honestly, not faked | `ProviderNotConfigured` → `503` with a safe message |
| Provider/tool content is treated as untrusted data, not instructions | system prompt in `copilot_provider.complete` |
| Every private response is uncached | `Cache-Control: no-store` on all routes |

## 3. API contract

Router `backend/app/api/career_copilot.py`, prefix `/copilot`, tag `Career Copilot`.
All routes: bearer JWT + `require_candidate` (recruiters and anonymous callers are rejected), `no-store`.

| Method | Path | Body | Response | Notes |
| --- | --- | --- | --- | --- |
| POST | `/copilot/conversations` | `{title?: str ≤120}` | `201 ConversationSummary` | title defaults to "New conversation" |
| GET | `/copilot/conversations` | — | `200 list[ConversationSummary]` | owned only, most recently updated first |
| GET | `/copilot/conversations/{id}` | — | `200 ConversationDetail` | foreign/missing id → uniform `404` |
| DELETE | `/copilot/conversations/{id}` | — | `204` | cascades messages |
| POST | `/copilot/chat` | `{message: 1..8000, conversation_id?: int}` | `200 ChatResponse` | creates the conversation when `conversation_id` is omitted; rate-limited |
| POST | `/copilot/tools/execute` | `{tool_name, arguments}` | `200 {tool_name, result}` | **not used by the UI** — see CP-04 |

Error mapping: `422` empty/oversized message · `404` unowned conversation · `429` rate limit (with
`Retry-After`) · `503` provider not configured · `502` orchestration failure (safe message) · `500`
persistence failure (`"Your response could not be saved. Please try again."`).

`MessageOut`: `id, role (user|assistant), content, tool_calls_used, context_sources[], created_at`.
`context_sources` is a bounded (≤ 8) list of `{tool, resume_id?, filename?, skill_count?, job?, scores?,
status?, matched_count?, missing_count?}` — identifiers and counts only, never resume text.

## 4. Tool contract (as registered)

| Tool | Access | Arguments | Returns |
| --- | --- | --- | --- |
| `get_resume_summary` | read | `{resume_id > 0}` | `status`, `resume_id`, `filename`, `uploaded_at`, `extracted_characters`, `skills[]`, `skill_count` — or `{status: "not_found"}` |
| `explain_job_match` | read | `{resume_id, job_external_id 1..100}` | `status`, `job {external_id,title,company,location}`, `scores {semantic,skill,hybrid,formula}`, `matched_skills[]`, `explanation_limit` — or `not_found` / `job_not_found` |
| `analyze_skill_gap` | read | `{resume_id, job_external_id}` | the same shape as `GET /jobs/skill-gap/{resume_id}`, minus `user_id` (profile skills preferred, resume skills as fallback) — or `not_found` / `job_not_found` |

`explain_job_match` deliberately returns **stored component scores** with the formula
`0.70 * semantic + 0.30 * skill` and the label *"compatibility signals, not hiring probabilities"*.

## 5. Orchestration

`CopilotOrchestrator.run()` (`services/copilot_orchestrator.py`):

1. validates message length and history shape (`role ∈ {user, assistant}`, per-message and total char caps);
2. calls the model, which may request tool calls;
3. rejects unknown tool names, more than 4 calls in a turn, and any non-`ModelTurn` response;
4. executes tools through `ToolRegistry` with a shared budget, appending `{tool_name, status, result|code, message}`;
5. loops up to 4 rounds; a round with no tool calls must return non-empty text, otherwise the turn fails safely;
6. on exhaustion returns *"Career Copilot reached its reasoning limit. Please narrow your question and try again."*

The orchestrator never sees the database, the HTTP layer, or credentials.

## 6. Provider configuration

| Variable | Purpose |
| --- | --- |
| `COPILOT_API_KEY` | OpenRouter key (server-side only) |
| `COPILOT_MODEL` | model id, e.g. an OpenRouter model slug |
| `COPILOT_API_BASE_URL` | defaults to `https://openrouter.ai/api/v1`; must be `https://` |
| `OPENROUTER_HTTP_REFERER` | optional `HTTP-Referer` header |
| `OPENROUTER_APP_TITLE` | optional `X-OpenRouter-Title` header, default "CareerMatch AI" |

Missing key or model ⇒ `ProviderNotConfigured` ⇒ `503`; the UI renders "Copilot is not configured" instead of
an empty chat. Request profile: `temperature 0.2`, `tool_choice auto`, `parallel_tool_calls false`,
timeouts `(5, 45)` seconds.

## 7. Persistence

`backend/app/models/copilot.py` → `copilot_conversations` (`id, user_id → users.id ON DELETE CASCADE, title,
created_at, updated_at`) and `copilot_messages` (`id, conversation_id → copilot_conversations.id ON DELETE
CASCADE, role, content, tool_calls_used, context_sources JSON/JSONB, created_at`), with indexes on
`(user_id, updated_at)` and `(conversation_id, created_at)`.

PostgreSQL migration: `backend/migrations/20261020_copilot_conversations.sql` (additive; apply manually before
enabling the feature on PostgreSQL). Conversations are user-deletable; there is no automatic retention policy.

## 8. Rate limiting

`services/rate_limit.py`: in-process sliding window, **20 chat requests / 60 s** and **30 tool requests / 60 s**,
keyed by `(scope, client host)`, returning `429` with `Retry-After`.

**Known limitation (CP-03):** keyed by IP, not user, and process-local. Behind a shared proxy/NAT all candidates
share a bucket; with multiple workers each process keeps its own counters; no test covers `429`.

## 9. Frontend

`/copilot` (candidate-only). Conversation sidebar (new, select, delete), transcript with `aria-live="polite"`,
"Sending…"/"Career Copilot is thinking…" status, a "Sources used" disclosure per assistant message, and a
distinct amber panel for missing provider configuration. Disclaimer: *"AI responses can be inaccurate. Verify
any advice against your original resume and job posting."*

**Known limitation (CP-06):** error states have no retry control and only three component tests exist.

## 10. Proposed acceptance criteria (for review)

The feature is "done" when all of the following hold:

1. **Grounding:** every answer that states a fact about the candidate's resume, matches or skills names the tool
   and record that supplied it; no answer invents a job, score, skill or outcome.
2. **Honesty:** match numbers are always described as compatibility signals; the model is never allowed to
   imply a hiring probability; missing data yields an explicit "not found / no data" answer.
3. **Isolation:** a candidate can never read, write, or infer another candidate's conversations, resumes,
   matches or skills (uniform `404`; no timing/identifier leakage).
4. **Fail-closed:** provider failure, invalid model output, budget exhaustion and tool failure all produce safe,
   distinguishable messages; no stack traces, SQL, tokens or provider URLs reach the client or logs.
5. **Bounds:** message, history, round, tool-call and output caps are enforced server-side and covered by tests.
6. **Configurability:** missing provider configuration is detected and surfaced as `503` + UI notice, never a
   fabricated answer.
7. **Deletion:** deleting a conversation removes its messages and nothing else.
8. **Cost/abuse:** rate limits are per user (not per IP), documented as process-local or moved to shared storage,
   and covered by tests.
9. **Coverage:** backend tests for auth/ownership, provider errors, budget exhaustion, invalid tool calls and
   `429`; frontend tests for send, switch, delete, `401`, `404`, `429`, `502`, and retry.

## 11. Open gaps

| ID | Gap | Phase |
| --- | --- | --- |
| CP-01 | This document is the first written contract; needs review/approval | 0 |
| CP-02 | README never mentioned Copilot (now addressed) | 0 |
| CP-03 | Per-IP, process-local rate limits; no `429` tests | 3 |
| CP-04 | `POST /copilot/tools/execute` is unused by the UI | 3 |
| CP-05 | Grounding is prompt-only; no post-check for personal-fact answers without tools | 3 |
| CP-06 | Thin frontend coverage; no retry affordance | 3 |
| CP-07 | Synchronous 45 s provider call; no streaming/cost accounting | 3 |
| CP-08 | Conversation list unpaginated; no rename | 3 |

## 12. Verification (measured, 2026-11-15)

* Backend: 19 tests across `test_copilot_api.py` (6), `test_copilot_orchestrator.py` (4),
  `test_copilot_provider.py` (3), `test_copilot_runtime.py` (6) — all passing inside the 518-test suite.
* Frontend: 3 tests in `pages/CareerCopilot.test.jsx` — passing inside the 288-test suite.
* No live OpenRouter call was made: no key exists in this environment, and the tests (correctly) stub the provider.
* **Not verified:** PostgreSQL runtime, real browser automation, multi-worker rate-limit behaviour.
