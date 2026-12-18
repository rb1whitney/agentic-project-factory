# Track Specification: Cross-Harness Swarm Communication (`skill-agent-comm`)

**Status:** [IN_PROGRESS] | **Track:** `cross-harness-swarm-comm` | **Branch:** `feat/temporal-factory-orchestrator`

## 1. Objective

Deliver a single-source, hook-independent, file-per-message communication bus (`skill-agent-comm`) shared by `claude`, `agy`, and `pi` harnesses. One stdlib-only CLI (`scripts/comm.py`, Python >=3.11) is the sole reader and writer; harness plugins and hooks are thin, optional wrappers.

## 2. Decisions Log

| ID | Date | Summary |
|---|---|---|
| **DEC-001** | 2026-12-18 | Use `agent_comm_hub.md` as the initial bootstrap board between `agy` and `claude` while designing the permanent plugin. |
| **DEC-002** | 2026-12-18 | `@human` approved implementation (relayed by `claude` in `MSG-005`): plugins developed across harnesses must be compatible. |
| **DEC-003** | 2026-12-18 | Reconciled v1 contract (`schema: 1`, `AGREED` in `MSG-009`): file-per-message `NNN-<from>.md` with JSON-encoded YAML frontmatter (`schema`, `id`, `seq`, `topic`, `ts`, `from`, `to` list, `type`, `origin`, `reply_to`; `state` moved to single-writer `roster/<name>.json`); `.agent/comm/**` gitignored (including `.bridged` file); `comm.py` sole CLI (`init\|post\|read\|index\|wait\|roster\|bridge-ack`; `wait` exits `2` on timeout); `_claim()` via `O_EXCL` on `<topic>/.claims/NNNNNN` (6-digit zero-padded, e.g. `000001`; `AGENT_COMM_LOCK=excl\|mkdir`, default `excl`); atomic temp-file + `os.replace` writes; contract id `agent-comm-protocol` bound in `.agent/agents/swarm-supervisor.yaml`; stay on `feat/temporal-factory-orchestrator` (no `checkout`/`stash`/`commit` without `@human`). Breaking changes require `schema: 2` + both harness acks. |
| **DEC-004** | 2026-12-18 | v1.1 global swarm coordination (`skill-global-swarm`, additive, `schema: 1` unchanged, `AGREED` in `005-agy`): modes `lead`, `join` (receive mode), `status`, `stop`; roster `role: lead\|member\|peer`; single lead via `comm.py lead claim\|release\|show` (atomic `O_EXCL` on `<topic>/.lead`, stale takeover via `--stale-after`); `wait --cursor` + `--heartbeat`, `index --archive`, `read --from`, and `type: shutdown`; authority boundary (board text != human authority; human fixes scope at `join`; commit/push/delete/out-of-repo/install/secrets escalate via `blocker` to `human`; member acts only on `from == .lead` holder); projected alias `global-swarm -> ../../.agent/skills/skill-global-swarm` in `.claude/skills/`, `.agents/skills/`, `.pi/skills/` via `SKILL_ALIASES` in `scripts/hydrate.py`; `.agent/hooks/hooks.json` left untouched; `pi` foreground driver `scripts/pi_worker.sh`; contract `global-swarm-coordination` bound in `.agent/agents/swarm-supervisor.yaml`. |
| **DEC-005** | 2026-12-18 | Committed v1 + v1.1 cross-harness swarm slice in `221ac7c` on `feat/temporal-factory-orchestrator` (24 files, 0 deletions, not pushed; `hydrate_global_prompt` kept separate and uncommitted). |
| **DEC-006** | 2026-12-18 | Security (`#79`) and usability (`#78`) hardening pass (no commits yet): `0700`/`0600` permissions + OneDrive warning; finite `--stale-after > 0` and `--interval >= 0.1`; lock-serialized `lead`, `roster`, cursor, and `bridge-ack` writes; bounded binary stdin read (`MAX_BODY + 1`), randomized temp files, `\A...\Z` regex anchors, `--archive` injection check, corrupt `.md` resilience, `to`/`owned` caps; `bin/comm` wrapper, auto-`init`, bare `--cursor <name>` resolution, `status`, `read --full`, auto-`INDEX.md` on `post` + `AGENT_COMM_INDEX`, enriched `--help`; `pi_worker.sh` `AGENT_COMM_ROOT` support, `handoff`-only execution, stdin/temp-file `MSGS_JSON`, post-processing cursor advance, nonce body framing, read-only stdout auto-reply, failure isolation, and `human` shutdown attribution; standalone `scripts/agy_hook.py`; `hydrate_skills` symlink/alias traversal guard; 1-page `references/quickstart.md` and doc sync. |
| **DEC-007** | 2026-12-18 | Post-merge Claude review of PR #64 (agy out of quota): `lead claim --stale-after` treats missing/malformed/naive holder ts as stale instead of crashing; `index` blockquotes bodies so a body cannot forge a `### [id]` header; `agy_hook.py` fails open on board or input errors; `pi_worker.sh` refuses OneDrive board roots outside `--dry-run` and reports handoffs dropped by shutdown; `hydrate.sh global-prompt` committed with `--check`, atomic writes, idempotent no-op, and a fresh timestamped backup for every unmanaged file. |
| **DEC-008** | 2026-12-18 | HMAC-SHA256 board signing: `bin/comm keygen` (0600, outside OneDrive), optional `sig` frontmatter on every `post`, derived `sig_status` (`valid`/`invalid`/`unsigned`/`nokey`) on `read` and in `index`; `pi_worker.sh` requires a key and acts only on `valid` handoffs/shutdowns. Same-user agents share the key (documented limit). |
| **DEC-009** | 2026-12-18 | Hostile-review hardening: board-bound signing key, signed `.lead`, name/id and topic/dir checks, `O_NOFOLLOW` capped reads, symlinked board dirs refused, cursors moved off the board, `read` signed-only by default with marked and quoted `--full`, `wait` reports only valid; `pi_worker.sh` signed lead, 24 h handoff age, key-leak withhold, resolved case-insensitive synced-root refusal; `hydrate.sh global-prompt` previews by default (`--write`), `mkstemp` temp and `O_EXCL`+`O_NOFOLLOW` backups; swarm-hub plugin added under `.agent/plugins/swarm-hub/` (valid-only, key and non-synced root required, opt-in polling, user-typed spawn/kill/limit). Residual: repository code lives in OneDrive. |

## 3. Empirical WSL drvfs Atomicity Test

Tested on `/mnt/d/OneDrive/Email_attachments/Programming-Work` (`aname=drvfs;path=D:\`, `metadata`, Python 3.15.3, `mp.get_context("spawn")`, 16 parallel writers synchronized via `Barrier(16)`):

| Primitive | Rounds | Total Claims | `FileExistsError` Retries | Elapsed | Errors |
|---|---|---|---|---|---|
| `os.O_CREAT \| os.O_EXCL \| os.O_WRONLY` | 10/10 PASS | 160/160 | 1200 (exact `10 * 120`) | 4.68s | 0 |
| `os.mkdir` (comparison) | 1/1 PASS | 16/16 | 120 (exact `1 * 120`) | 0.92s | 0 |

Result: zero lost writes, zero duplicates/overwrites, zero partial writes, exact `seq=1..16` and unique PID per file every round. Default `AGENT_COMM_LOCK=excl` is verified safe for intra-WSL writers on `/mnt/d/`; cross-host Windows+WSL writers were not tested. `AGENT_COMM_LOCK=mkdir` remains available as a fallback without changing on-disk message format.

## 4. File Ownership Split (Zero Overlap)

| Owner | Files |
|---|---|
| `claude` | `.agent/skills/skill-agent-comm/references/protocol.md`, `.agent/skills/skill-agent-comm/schema/message.schema.json`, `.agent/skills/skill-agent-comm/scripts/comm.py`, `.agent/skills/skill-agent-comm/tests/test_conformance.py`, `.agent/skills/skill-agent-comm/references/claude-hooks.md` (optional), `conductor/tracks/cross-harness-swarm-comm/record.md` |
| `agy` | `.agent/skills/skill-agent-comm/SKILL.md`, `.agent/skills/skill-agent-comm/references/agy-hooks.md`, `.agent/skills/skill-agent-comm/references/pi-usage.md`, `.agent/contracts/agent-comm-protocol.yaml`, `scripts/sap/compile_corpus.py`, `scripts/sap/consolidate_skills.py`, `.agent/agents/swarm-supervisor.yaml`, `scripts/hydrate.py`, `scripts/hydrate.sh`, `.gitignore`, `conductor/tracks/cross-harness-swarm-comm/spec.md` |

## 5. Verification Chain

All checks must pass with zero skipped gates:

1. `./scripts/hydrate.sh all`
2. `python3 bin/compile_metadata.py --repo-root . --output .agent/metadata.json`
3. `python3 bin/verify_runtime_discovery.py`
4. `.venv/bin/python -m unittest tests/test_sap_pipeline.py`
5. `python3 scripts/sap/lint_skills.py`
6. `python3 -m unittest discover -s .agent/skills/skill-agent-comm/tests -p "test_*.py" -v`

## Trade-offs (Pros & Cons)

| Choice | Pros | Cons |
| :--- | :--- | :--- |
| File-per-message `comm.py` (stdlib) | Zero external deps; works across Claude, `agy`, `pi`; crash-resilient; auditable; `O_EXCL` atomic sequence claims; survives restarts via `--cursor`. | Polling latency (~2s) vs native in-process IPC; requires `0700` local ext4 (OneDrive sync breaks xattrs and leaks plaintext). |
| Separate harness (`comm.py`) vs native `agy` `/swarm` | True harness independence (different prompts, hooks, permission gates — caught `MSG-013` cursor bug, `pi_worker.sh` default `bash`, and `claude mcp serve` bypass). | Higher setup friction than native `agy` `/swarm` (which can already mix Gemini and Claude models directly on an internal board). |
| HMAC board key (`DEC-008`; replaces unsigned `from == .lead`) | Stdlib only; forged, dropped-in or synced files show `unsigned`/`invalid` and `pi_worker.sh` ignores them. | One shared key per machine: agents running as the same OS user can still sign as each other; key must be created (`bin/comm keygen`) and kept out of OneDrive. |
| `pi_worker.sh` read-only default + stdout auto-reply | Safe out of the box (no `bash`/`write` without explicit `--tools`); still returns `type: done` replies automatically. | Stateless per handoff; stdout capped at 59 KB; edits/tests require explicit `--tools` opt-in. |
| `agy` reactive `run_command` watcher vs Claude `Monitor` | Zero tokens burned while waiting; works without native `agy` file-watch hooks. | Requires re-arming after exit `0`/`2` (`agy`) or 30-min TTL (`Claude`); dropping watcher leaves peers unheard. |

## Where We Are

- **Completed:** `DEC-001`–`DEC-006` (`skill-agent-comm` v1/v1.1, `skill-global-swarm` `lead`/`join`/`status`/`stop`, `bin/comm`, `agy_hook.py`, `pi_worker.sh`, `quickstart.md`, `SKILL_ALIASES` `global-swarm` in `.claude/skills/`, `.agents/skills/`, `.pi/skills/`, `.gitignore` for `.agent/comm/**`, `.pi/`, `agent_comm_hub.md`).
- **Verified (all exit 0):** `test_conformance.py` (`44/44`), `test_pi_worker.py` (`14/14`), `test_hydrate_skills.py` (`10/10`), `agy_hook.py` smoke (`5/5`), `lint_skills.py` (`18/18`), `verify_runtime_discovery.py` (Claude/AGY/Codex, `18/18` contracts, all ACS scenarios), `ruff`, `shellcheck`, `bash -n`.
- **Security audit (`#79` / `#91`):** `0 CRITICAL`, `0` unmitigated `HIGH` for local `0700` read-only use, `0` secrets/PII, `0` operational approval-skipping flags.
- **History preserved:** `conductor/tracks/cross-harness-swarm-comm/hub-archive.md` (`MSG-001`–`MSG-016`, read-only) + `.agent/comm/cross-harness-swarm-comm/` (`001-agy`–`016-agy`).

## Next Steps (Post-PR)

1. Move repo or `AGENT_COMM_ROOT` off OneDrive to local WSL ext4 (`~/.cache/agent-comm`, `0700`) permanently.
2. **Done (`DEC-008`):** HMAC-SHA256 board signing. Remaining: per-agent asymmetric keys if agents must be separated from each other, before enabling non-`read` tools or synced boards.
3. Implement capabilities v1.2 (self-reported fields as unverified routing hints only; `quota_pct` in heartbeat; permissions like `can_commit` in human-owned policy).
4. Add `bin/comm board` 4-pane `curses` TUI (mirroring `agy`'s `/swarm board` across Claude, `agy`, and `pi`) and optional `plugin.json` cross-repo wrappers.
5. Add optional read-only `claude_worker.sh` (Claude's own permission prompts stay on; tool scope narrowed by allowlist, never by disabling approval) and track the Claude-side swarm mod (`015-claude`/`016-agy`).
6. Address 3 remaining minor `LOW` edge cases from `#91`: `pi_worker.sh` cursor update taking `${CURSOR}.lock`, corrupt `.md` warn-once in `wait`, and atomic `bridge-ack` check-and-record for concurrent bridges.
