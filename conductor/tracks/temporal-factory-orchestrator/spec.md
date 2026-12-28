# Executive Implementation Plan: Temporal Factory Orchestrator

**Status**: [PLANNING] | **Design Authority**: @swarm-architect

## 1. The Strategy: Learn Temporal by orchestrating real factory work, one primitive per step, Python first then Go.

## 2. Architecture Trade-Off Matrix

| Architectural Path | Chosen? | Trade-Off Accepted | Mitigation Strategy |
|---|---|---|---|
| Temporal (Python SDK first, Go port at step 5a) | **Yes** | New infra + determinism constraints; overkill for current single-operator volume | Scope is skill-building (work adoption); dev server only until step 7 |
| Plain scripts + SQLite state | **No** | Teaches nothing transferable to work stack | N/A |
| Argo Workflows (suspend node gates) | **No** | Already near homelab stack, but not what work team adopts | N/A |
| Docker Compose Temporal stack | **No** | Docker absent locally; `temporal server start-dev` is single binary + SQLite | N/A |

## 3. Manufacturing Blueprint (TDD-First)

Tests are written first in every step, in the language of that step.

| Step | Build | Primitive Learned | Acceptance (tests first) |
|---|---|---|---|
| 1 | Hello workflow + activity + worker | workflow vs activity, task queue, sandbox, bounded `RetryPolicy`, non-retryable errors, business-key workflow IDs, `Replayer` | DONE: 8 tests (see Phase 1) |
| 2 | Activities wrapping `auto_context.py`, `pytest`, `ast-grep` via `asyncio.create_subprocess_exec` | heartbeats, `heartbeat_timeout`, `schedule_to_close_timeout`, payload limits (2 MB blob, 50k events / 50 MB history) | DONE: 7 tests in `tests/test_tools.py` (15/15 total on py3.13 + py3.15); heartbeat mutation check verified |
| 3 | `approve` **Update** with validator + `status` query | deterministic human gate; Update vs Signal | Validator rejects unknown approver; update returns decision; workflow blocks on `wait_condition` until accepted |
| 4 | Kill worker mid-run, restart; versioning; cancellation | replay/resume, `workflow.patched()` + `deprecate_patched()`, `Replayer` on exported JSON history, cancellation + compensation (saga) | Replay test on pre-change history passes after patch; cancel test runs compensation activity |
| 5a | Port workflow to Go; Python activities stay on `py-tools` queue | polyglot, Go determinism (`workflow.Now`, `workflow.Go`, `workflowcheck`) | Go `testsuite` first. **Serde contract**: flat primitive DTOs with explicit `json:"snake_case"` tags matching `models.py`; durations/times as int seconds / RFC3339 strings, never `time.Duration`; cross-language round-trip test per DTO |
| 5b | Eval child workflow (`evals.py` judge) in Go | child workflows, `workflow.GetVersion()` (Go equivalent of `patched()`) | Go replay test across a `GetVersion` change |
| 6 | Worker Deployment Versioning | pinned vs auto-upgrade workflows, safe worker rollout | Two worker builds run side by side; pinned run finishes on old build |
| 7 | Helm deploy into devops-homelab | namespaces, retention, worker scaling, SDK metrics, `PayloadCodec`, shared artifact storage | Codec shared by Go + Python workers; metrics scraped by Prometheus; `ToolResult.artifact_path` defaults to worker-local `/tmp` and must move to blob store (S3/MinIO) or shared PVC for multi-worker deployments |

### Phase 1: Success Characterization (Tests) -- Step 1 [DONE]
- [x] `test_activity_unit`, `test_activity_rejects_empty_name_non_retryable`
- [x] `test_workflow_returns_greeting`, `test_workflow_with_mocked_activity`
- [x] `test_retry_exhaustion_is_bounded` (attempts == [1, 2, 3]; mutation to 2 attempts verified to fail)
- [x] `test_non_retryable_fails_on_first_attempt` (`RetryState.NON_RETRYABLE_FAILURE`)
- [x] `test_completed_id_is_not_rerun` (`ALLOW_DUPLICATE_FAILED_ONLY`)
- [x] `test_history_replays_deterministically`
- **Test env**: session-scoped `WorkflowEnvironment.start_local()`; `start_time_skipping()` only for timer tests.

### Phase 2: Surgical Implementation (Engineering)
- [x] **Step 2.1**: `models.py` (DTOs only), `config.py` (env, worker/starter only), empty `__init__.py`, `activities.py`, `workflows.py` (activity by name), `worker.py` (SIGTERM drain), `starter.py` (ID conflict/reuse policy).
- [x] **Step 2.2 (Step 2 Tools)**: `activities/` package (`activities/hello.py`, `activities/tools.py`, `activities/__init__.py`), `ToolInput`/`ToolResult`/`FactoryInput`/`FactoryResult` in `models.py`, `FACTORY_TOOL_<NAME>` + `FACTORY_ARTIFACT_DIR` + `FACTORY_HEARTBEAT_INTERVAL_SECONDS` in `config.py`, `FactoryWorkflow` (`context` -> `pytest` -> `ast-grep`, `heartbeat_timeout=15s`, `schedule_to_close_timeout=600s`) in `workflows.py`, registered in `worker.py`.

### Phase 3: Blast Radius Verification (Audit Prep)
- [x] **Step 3.1**: 8/8 on Python 3.13.13 and 3.15.3; workflow module imports no `config`/`os`.
- [x] **Step 3.1b (Step 2)**: 15/15 on Python 3.13.13 and 3.15.3; heartbeat mutation check fails with `TimeoutType.HEARTBEAT` when `activity.heartbeat()` removed.
- [x] **Step 3.2**: Live run against `temporal server start-dev`; inspect event history in UI `:8233`.

## 4. Production Readiness & Day-Two Operations
- **Observability**: Temporal UI event history (step 1); SDK metrics -> Prometheus (step 7).
- **Security**: Dev server localhost only; no secrets in workflow inputs (history is plaintext); `PayloadCodec` encryption at step 7, shared by Go + Python.
- **Resilience**: Activity retry policies (step 2); worker crash recovery (step 4).

## 5. Financial Guardrails (Cost Gating)
- **Token Efficiency**: N/A (no LLM calls until step 5 eval child).
- **Infrastructure Opex**: $0 (local dev server; homelab at step 7).
