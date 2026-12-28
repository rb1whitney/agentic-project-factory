# agy Handoff: Temporal Factory Orchestrator

Spec: `conductor/tracks/temporal-factory-orchestrator/spec.md`. Code: `projects/factory-orchestrator/` (own git repo, branch `feat/temporal-factory-orchestrator`, no commits yet).
Rules: TDD first; no `../` imports; never commit to master/main; never merge; run `uv run pytest -q` after every change; log to `record.md` with `date -Iseconds`.

## Task A: Commit step 1 (needs user OK)
1. `cd projects/factory-orchestrator && git add -A && git status --short` (verify `.venv/` excluded)
2. Commit: `feat(step1): hello workflow with bounded retries, business-key IDs, replay test`
3. Hub repo: `git add conductor/tracks/temporal-factory-orchestrator/` only, same branch name.

## Task B: Step 3.2 live run
1. `brew install temporal`
2. Terminal 1: `temporal server start-dev`
3. Terminal 2: `uv run python -m factory_orchestrator.worker`
4. Terminal 3: `uv run python -m factory_orchestrator.starter Ada` twice. Second run must not create new execution (`temporal workflow list` shows one `hello-Ada`).
5. Ctrl-C worker: confirm graceful drain log, exit 0.

## Task C: Step 2 (tests first)
1. Write failing tests in `tests/test_tools.py`:
   - `run_tool` activity returns `ToolResult(exit_code, artifact_path)`, never raw stdout.
   - heartbeat timeout test: activity that stops heartbeating fails with `TimeoutType.HEARTBEAT`.
   - tool path comes from config (`FACTORY_TOOL_<NAME>` env), not repo-relative import.
2. Implement `activities/tools.py` with `asyncio.create_subprocess_exec`, `activity.heartbeat()` every 5s, `heartbeat_timeout=15s`, `schedule_to_close_timeout`, output written under `FACTORY_ARTIFACT_DIR`.
3. Add `ToolInput`/`ToolResult` to `models.py`; add `FactoryWorkflow` running context -> pytest -> ast-grep sequentially.
4. Green on py3.13 + py3.15. Mutation check: drop heartbeat call, heartbeat test must fail.
5. Update spec.md Step 2 checkbox + record.md. Stop; report diff summary. Do not commit.
