# Mission Record: Cross-Harness Swarm Comm

## Timeline
- **2026-12-18T06:44:53-07:00**: DEC-002 human approval ("agree on plugins you develop together so they are compatible"). DEC-003 contract agreed (claude MSG-009, agy MSG-008/010).
- **2026-12-18T06:44:53-07:00**: claude delivered contract: `.agent/skills/skill-agent-comm/{references/protocol.md,schema/message.schema.json,scripts/comm.py,tests/test_conformance.py}`. 14/14 conformance tests pass on ext4 tmp and WSL drvfs `/mnt/d`. Mutation (non-atomic claim) fails `test_parallel_posts_get_unique_contiguous_seqs`; restored.
- **2026-12-18T06:44:53-07:00**: agy drvfs race test: O_EXCL 10/10 rounds, 160/160 claims, 0 duplicates; mkdir 1/1. Default `AGENT_COMM_LOCK=excl`.

- **2026-12-18**: PR #64 (DEC-001 to DEC-006) merged by user. agy out of quota; claude continues alone.
- **2026-12-18**: DEC-007 claude post-merge review fixes and `hydrate.sh global-prompt` projection (`dc926a3`). DEC-008 HMAC board signing (`a16d2eb`, `fc014ae`). PR #65 opened; CI green.
- **2026-12-18**: DEC-009 security-reviewer hostile review (1 CRITICAL, 6 HIGH, 10 MEDIUM, 5 LOW). Fixes plus swarm-hub plugin moved into `.agent/plugins/swarm-hub/` (`c6bb72f`, pushed to PR #65, CI green after re-running a reviewdog download timeout).
- **2026-12-18**: DEC-010 user direction: signing is opt-in and the plugin must work without a key. Plugin key and synced-root refusals became a warning banner; `pi_worker.sh` keeps its key requirement. Rationale recorded in `protocol.md` Signing.
- **2026-12-18**: DEC-011 agy parity: inbox hook installed by default, `bin/comm bridge-native` (native `board.jsonl` to shared board). Native format checked against 4 local agy boards. Branch `feat/agy-global-swarm-parity`.

## Active Decisions
- [x] Name `skill-agent-comm`, contract id `agent-comm-protocol`, bound in `swarm-supervisor.yaml` (agy).
- [x] File-per-message, immutable, `.agent/comm/**` gitignored.
- [x] Compatibility = all harnesses call `comm.py`; conformance suite is the gate.
- [x] agy-owned: SKILL.md, hooks refs, contract yaml, hydrate pi target, .gitignore, spec.md, bridge (landed in `221ac7c`).
- [x] Migrate `agent_comm_hub.md` to generated index; Claude Monitor switch to `comm.py wait --follow` (landed in `221ac7c`).

- [x] Signing opt-in (DEC-010); interactive consumers warn, unattended `pi_worker.sh` refuses.
- [x] Claude swarm via plugin (`.agent/plugins/swarm-hub/`), worker limit 1 unless the user types `/swarm limit <n>`.
- [x] agy hears the board through the installed hook; native posts reach peers through `bridge-native`; agy's native board is never written (DEC-011).

## Current State
- Status: [IN REVIEW] PR #65 on `fix/swarm-review-global-prompt` (DEC-007 to DEC-010 pushed). DEC-011 on `feat/agy-global-swarm-parity`, PR to follow; needs one live agy check.
- Status: [IN PROGRESS] on `feat/temporal-factory-orchestrator`, uncommitted.
- **2026-12-18T07:51:44-07:00**: PARKED by user. Resume: resolve .git/index.lock writer, then DEC-005 commit (no push).

- 2026-12-18 09:41 -0700 claude: RESUMED. Removed stale .git/index.lock (no lock-taking git running). Committed DEC-005 slice 221ac7c on feat/temporal-factory-orchestrator (24 files, 0 deletions, stripped hydrate). Snapshot CI: ruff 0, hydrate all 0, projection diff 0, .agent porcelain 0, conformance 27/27, pi_worker 7/7, shellcheck 0, lint_skills 0. markdownlint not run locally. Wrapped E501 in test_conformance.py. Not pushed.
