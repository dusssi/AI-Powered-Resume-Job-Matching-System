# CareerMatch AI — Career Copilot Agent Architecture

Status: proposal for incremental implementation. This document does not claim that an agent runtime is already implemented.

## 1. Goal

Add a bounded, explainable Career Copilot to CareerMatch AI. It should help a candidate understand their resume, interpret job-match results, identify skill gaps, and turn those gaps into a practical learning plan. The copilot must build on the existing resume, matching, skill-gap, learning, authentication, and PostgreSQL flows rather than replacing them.

The existing hybrid ranking remains unchanged:

`Hybrid Score = 0.70 × Semantic Score + 0.30 × Skill Score`

The copilot explains existing outputs; it must not silently alter ranking scores or present a signed cosine similarity as a calibrated probability.

## 2. Transferable patterns from the reference repositories

The accessible `claude-code-from-source-bucky` repository is an educational architecture book with original pseudocode, not Claude Code source. The accessible `claw-code-bucky` repository describes itself as an incomplete Python clean-room port; its README explicitly says it is not a full runtime-equivalent replacement. Use these as design references, not as code to transplant.

| Pattern | CareerMatch AI application |
|---|---|
| One central agent/query loop | One orchestrator coordinates a user request, allowed tools, results, and a typed stop reason. |
| Uniform tool contract | Each career tool declares input schema, permissions, side-effect class, timeout, and output schema. |
| Fail-closed defaults | New tools are denied or read-only until their policy is explicitly reviewed. |
| Task state machine | Persist task status as queued, running, completed, failed, or cancelled; expose progress to the UI. |
| Bounded sub-agents | Optional specialist tasks (resume reviewer, job-fit explainer, learning planner) can run independently with narrow tool access. |
| Context and memory discipline | Retrieve only the signed-in candidate's relevant resume/job/learning records; keep memory inspectable and deletable. |
| Hooks and audit trail | Validate requests before tools run and log tool name, actor, resource IDs, decision, duration, and outcome—never secrets or full resume text by default. |
| Streaming and cancellation | Stream status/events to the UI and allow cancellation without leaving tasks falsely marked successful. |

## 3. MVP user journeys

1. **Explain my match:** Candidate selects one of their own resumes and a job result; Copilot explains matched skills, missing skills, and relevant evidence from the resume/job description.
2. **Close a skill gap:** Candidate asks how to build a missing skill; Copilot uses existing skill-gap and learning recommendation services to create a sequenced plan.
3. **Improve my resume:** Copilot suggests evidence-based edits. It must not invent employers, degrees, dates, projects, metrics, certifications, or skills. Any generated wording is a draft for candidate review.
4. **Plan my search:** Copilot can summarize saved matches and next steps. Application tracking is a later phase unless the existing tracker is implemented and verified.

## 4. Proposed backend boundaries

Keep FastAPI and existing service boundaries. Add an agent package only after confirming the repository's current conventions and dependencies.

- `agent/orchestrator.py`: bounded request loop, tool routing, cancellation, typed terminal outcomes.
- `agent/tool_registry.py`: allowlisted tool definitions and JSON/Pydantic input/output validation.
- `agent/policies.py`: actor/resource ownership, read/write classification, approval requirements.
- `agent/task_store.py`: persistence adapter for task state and event sequence.
- `agent/context_builder.py`: minimal, owner-scoped context assembled from existing services.
- `agent/prompts/`: versioned, product-owned prompts; do not embed copied proprietary prompts.
- `api/copilot.py`: authenticated endpoints for starting a task, reading task status/events, cancelling, and submitting approved changes.

Prefer the existing database/ORM conventions. Do not introduce a second database, vector store, or queue until load and reliability needs justify it. A first MVP may run tasks in-process with explicit limits; durable background workers are a later deployment decision.

## 5. Initial tool inventory

| Tool | Access | Side effects | Gate |
|---|---|---|---|
| `get_my_resume_summary` | Read | None | Candidate owns resume |
| `explain_job_match` | Read | None | Candidate owns resume; job data treated as untrusted |
| `get_skill_gap` | Read | None | Candidate owns resume |
| `recommend_learning_path` | Read | None | Use existing learning service and validate returned links |
| `draft_resume_bullets` | Read/generation | Draft only | Every factual claim must be grounded in user-provided resume/project evidence |
| `save_learning_plan` | Write | Creates candidate record | Explicit user confirmation; idempotency key |
| `update_application_status` | Write | Changes tracker record | Only after tracker and ownership are verified; explicit confirmation |

No shell, arbitrary Python, arbitrary SQL, unrestricted filesystem, or arbitrary network-fetch tool belongs in the candidate-facing MVP. Do not add automatic job applications or claim guaranteed interviews/ATS outcomes.

## 6. Security model

- Authenticate every request using the repository's existing auth dependency; never trust a user ID supplied by the browser.
- Derive candidate identity server-side and scope every resume, job-match, learning-plan, and task lookup to that identity.
- Treat uploaded resumes, job descriptions, provider responses, and retrieved documents as untrusted data, not instructions.
- Keep tools allowlisted; validate input/output schemas and enforce per-tool timeouts, payload limits, and per-user rate limits.
- Use least privilege: read-only by default; explicit approval for any persistent write; deny unknown tools by default.
- Apply task limits: maximum turns, wall-clock duration, context size, output size, and provider spend. Stop on budget exhaustion, repeated tool errors, cancellation, or max turns.
- Redact tokens, secrets, and sensitive resume content from logs. Store only the minimum audit metadata required for troubleshooting and abuse detection.
- Do not place API keys or service-role database credentials in prompts or client-side bundles.
- Provide a way to inspect and delete saved Copilot history/memory. Do not silently retain sensitive career data as long-term memory.
- Render model output as text by default; sanitize links and never render generated HTML as trusted markup.

## 7. API contract (proposal)

- `POST /copilot/tasks`: authenticated request with intent, optional owned resume ID, optional job reference, and an idempotency key.
- `GET /copilot/tasks/{task_id}`: return status, safe summary, timestamps, and stop reason after verifying task ownership.
- `GET /copilot/tasks/{task_id}/events`: return ordered, redacted progress events; streaming transport can be added once the existing frontend API conventions are confirmed.
- `POST /copilot/tasks/{task_id}/cancel`: request cancellation and persist the terminal state.
- `POST /copilot/tasks/{task_id}/approve`: approve a specific proposed write, with the proposal/version hash bound to the approval.

All contracts are proposals until aligned with the current schema, router prefix, and API response conventions.

## 8. Task state machine

`queued → running → completed`

Terminal alternatives: `failed`, `cancelled`, `budget_exhausted`, `max_turns_reached`, `approval_required`.

Transitions must be validated server-side. A failed or cancelled run must never be reported as completed. Persist an event sequence so the UI can recover after refresh.

## 9. Phased delivery

### Phase A — baseline and contracts
- Reconcile this proposal with current FastAPI dependencies, SQLAlchemy models/migrations, frontend API client, and test conventions.
- Keep the existing resume-history fix and Supabase/DB verification as a separate critical track.
- Define Pydantic schemas and deterministic unit tests for tool policy and task transitions.

### Phase B — read-only Copilot vertical slice
- Implement only resume summary, job-match explanation, and skill-gap tools by calling existing services.
- Add authenticated task creation/status endpoints and owner-isolation tests.
- Return source-linked explanations grounded in stored resume/job evidence; gracefully handle missing provider data.
- No sub-agents and no writes in this phase.

### Phase C — UI and resilience
- Add a Copilot panel with progress, cancellation, retry, and clear error states.
- Add request limits, provider timeouts, structured redacted logs, and rate limits.
- Test expired sessions, cross-user IDs, prompt injection in job descriptions, cancellation races, and provider failures.

### Phase D — approved writes and specialist tasks
- Add learning-plan persistence only after explicit approval and idempotency tests.
- Consider bounded specialist tasks only when measured latency/quality shows a benefit.
- Add durable worker infrastructure only if in-process execution is insufficient.

## 10. Acceptance criteria

- Existing matching formula and results remain unchanged.
- Every tool call is schema-validated, allowlisted, authorized, time-bounded, and recorded in a redacted audit event.
- Cross-user resume/task IDs return a non-disclosing not-found response.
- Untrusted resume/job text cannot grant new tools or override system policy.
- Resume drafts contain no unsupported factual claims; unsupported claims are flagged or omitted.
- Cancellation, timeouts, max turns, and provider errors produce honest terminal states.
- Tests cover normal flow, malformed input, auth expiry, cross-user access, prompt injection, retries, and cancellation.
- Existing backend tests, frontend tests, lint, and production build pass before the PR is marked ready.

## 11. Reference notes and limitations

- `claude-code-from-source-bucky`: chapters on architecture, agent loop, tool execution, sub-agents, task coordination, memory, extensibility, and MCP informed the transferable patterns above. Its README states it contains original educational pseudocode and no Claude Code source.
- `claw-code-bucky`: README and `src/` describe a Python-first porting workspace with task/runtime/tool/permission/session abstractions. Its README states it is not a complete runtime-equivalent replacement. In particular, its current tool shim describes mirrored tools rather than executing real career workflows; do not treat it as production-ready agent infrastructure.
- `system_prompts_leaks-bucky`: the repository could not be read through the connected GitHub access (README returned 404). No content from it is assumed or copied. If it is private, grant access or provide a read-only accessible branch. CareerMatch AI should use original, versioned product prompts rather than copying leaked proprietary prompts.
