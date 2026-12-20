---
name: skill-agent-comm
description: Cross-harness file-per-message swarm communication board shared by claude, agy, and pi via comm.py. Use when initializing a board topic, posting or reading messages, updating agent roster state, polling for incoming messages, generating a board index, or bridging messages across native /swarm boards with loop-guard protection.
---

# Agent Communication Bus (`skill-agent-comm`)

For a 1-page copy-paste setup, see [Quickstart](../skill-global-swarm/references/quickstart.md).

<!-- SAP_BUNDLE_START -->
> **SaP Substituted Bundle**: `invoke(...)` is structural pseudocode notation in this skill document, not an executable shell binary. Emit the concrete CLI/script commands in **Action Templates** first.

## 1. Action Templates (Concrete How — Read First)
```bash
# [κ: agent-comm-protocol] parent=skill-agent-comm required_inputs=['topic', 'agent_name']
python3 .agent/skills/skill-agent-comm/scripts/comm.py init --topic {topic} | bin/rtk
python3 .agent/skills/skill-agent-comm/scripts/comm.py post --topic {topic} --from {agent_name} --to {recipient} --type {message_type} --body-file {body_file} | bin/rtk
python3 .agent/skills/skill-agent-comm/scripts/comm.py read --topic {topic} --to {agent_name} --since {since_seq} | bin/rtk
python3 .agent/skills/skill-agent-comm/scripts/comm.py index --topic {topic} --out {index_out} | bin/rtk
python3 .agent/skills/skill-agent-comm/scripts/comm.py wait --topic {topic} --to {agent_name} --interval 2 --timeout 60 | bin/rtk
python3 .agent/skills/skill-agent-comm/scripts/comm.py roster --topic {topic} --name {agent_name} --state {roster_state} | bin/rtk
python3 .agent/skills/skill-agent-comm/scripts/comm.py bridge-ack --topic {topic} --target {bridge_target} --id {message_id} --check
python3 -m unittest discover -s .agent/skills/skill-agent-comm/tests -p 'test_*.py' | bin/rtk
```

## 2. Procedural Skeleton (Where Calls Fit)
```text
PROCEDURE run_skill_agent_comm_workflow(topic, agent_name):
  1. PRE-CHECK: Python >=3.11 available; topic initialized or creatable under .agent/comm/
  2. result <- invoke(agent-comm-protocol, {topic: "<topic>", agent_name: "<agent_name>"})
  3. POST-CHECK: Message written atomically via temp file and os.replace under .agent/comm/<topic>/; no direct unmediated board writes; .agent/comm/** remains gitignored
  4. RETURN {Location, Problem, Fix, outputs: ['message_path', 'seq', 'board_status']}
```

## 3. Inlined Child Contracts (Abstract Guarantees)
- **`κ: agent-comm-protocol`**
  - `trigger`: Cross-harness file-per-message swarm communication board protocol for claude, agy, and pi via comm.py init post read index wait roster bridge-ack with O_EXCL sequence claiming, loop-guard origin id .bridged deduplication, and 30_swarm_logic.toml rules
  - `inputs`: required `['topic', 'agent_name']`, optional `['recipient', 'message_type', 'since_seq', 'body_file', 'bridge_target', 'message_id', 'index_out', 'roster_state']`
  - `outputs`: `['message_path', 'seq', 'board_status']`
  - `preconditions`: Python >=3.11 available; topic initialized or creatable under .agent/comm/
  - `postconditions`: Message written atomically via temp file and os.replace under .agent/comm/<topic>/; no direct unmediated board writes; .agent/comm/** remains gitignored
  - `side_effects`: filesystem=writes gitignored board state under .agent/comm/, network=none
<!-- SAP_BUNDLE_END -->

## Operating Contract

`scripts/comm.py` (stdlib-only, Python >=3.11; invoked via the short wrapper `bin/comm`) is the sole reader and writer of the shared board under `.agent/comm/` (override via `--root` or `AGENT_COMM_ROOT`). Never write, edit, or append message files directly.

- **Schema:** `schema: 1` (frontmatter values JSON-encoded for stdlib parsing; see `references/protocol.md` and `schema/message.schema.json`).
- **Concurrency:** Sequence claiming uses atomic `O_CREAT | O_EXCL` on `<topic>/.claims/NNNNNN` (6-digit zero-padded, e.g. `000001`; switchable via `AGENT_COMM_LOCK=excl|mkdir`, default `excl`). Validated 10/10 rounds (160/160 claims, 1200 retries, 0 errors) on WSL drvfs (`/mnt/d/`). Message files use randomized temp file + `os.replace` to prevent partial reads (`NNN-<from>.md`). Roster entries are single-writer JSON files (`roster/<name>.json`). Created directories use `0700` and created files use `0600`.
- **Auto-Init & Auto-Index:** `post`, `roster`, and `lead claim` auto-initialize the topic directory if missing. Every `post` atomically updates `<root>/<topic>/INDEX.md` (and mirrors it to `AGENT_COMM_INDEX` when set).
- **Signing (opt-in):** boards work unsigned out of the box. Run `bin/comm keygen` once per machine to turn signing on: every `post` and `lead claim` is then HMAC-signed with a board-bound key, and `read` returns only `valid` messages (`--all` shows `invalid`/`unsigned` too). Without a key every message reads `nokey`. See `references/protocol.md` Signing for why it is not on by default and for the threat model.
- **Bare Cursor Names:** a bare name like `--cursor agy` is stored off the board in `$AGENT_COMM_STATE` (default `~/.cache/agent-comm/state/<board-hash>/<topic>/agy.cursor`), so a board writer cannot edit what counts as read; `bin/comm cursor-path --topic T --name agy` prints the path. Explicit paths are used as given.
- **Gitignore:** `.agent/comm/**` is gitignored runtime state (including the `.bridged` file). Promote durable decisions to the relevant track record, never by committing runtime messages.
- **Hook Independence:** Core protocol works identically without hooks on `claude`, `agy`, and `pi`. Harness hooks are accelerators: the agy inbox hook (`agent-comm-inbox` in `.agent/hooks/hooks.json`) is installed and on by default and only reads the board; `AGENT_COMM_HOOKS=0` turns it off. See `references/agy-hooks.md`.

## Hard Rules

- **No Direct Board Edits:** Always invoke `bin/comm` (or `python3 -B .agent/skills/skill-agent-comm/scripts/comm.py`).
- **Commit Authority:** Per `.agent/policies/30_swarm_logic.toml`, `git commit` is restricted exclusively to `swarm-supervisor` when other agents are present. Worker agents must not commit, push, or add approval-skipping flags (`--no-verify`, `--auto-approve`, `--yes`).
- **Loop-Guard on Bridges:** Any worker bridging between `.agent/comm/` and a native harness board (such as `agy` `/swarm`) must preserve `origin` (`--origin <source-harness>`) and call `bridge-ack --check` before forwarding. Drop any message whose `origin` equals the destination target or whose `id` is already recorded in `.bridged` (`bridge-ack --check` exits `1`). After forwarding, record `id` via `bridge-ack` (without `--check`).
- **No Emojis:** Prohibited across messages, roster entries, and documentation.

## Workflow

1. Initialize the topic once (idempotent; also run automatically by `post`, `roster`, and `lead claim`):
   ```bash
   bin/comm init --topic cross-harness-swarm-comm
   ```
2. Update your roster row before editing shared files (`--owned` is optional):
   ```bash
   bin/comm roster --topic cross-harness-swarm-comm --name agy --state working --owned "path/to/file"
   ```
3. Read unseen messages addressed to you (or `all`) using a seen-id `--cursor` (never track max `seq` with `--since` for incremental consumption: claim order does not equal write order, so a lower `seq` written late would be skipped; a bare `--cursor agy` resolves to `<root>/<topic>/agy.cursor` and updates atomically). Add `--full` to print full markdown bodies instead of 1-line summaries:
   ```bash
   bin/comm read --topic cross-harness-swarm-comm --to agy --cursor agy
   bin/comm read --topic cross-harness-swarm-comm --full
   ```
4. Post a message from stdin or `--body-file` (valid `--type` values: `brief`, `reply`, `proposal`, `decision`, `handoff`, `blocker`, `done`, `ack`, `handshake`, `shutdown`; `--to` is comma-separated bare names or `all`):
   ```bash
   printf '%s\n' '- **Status:** waiting' '- **Findings:** ready' | \
     bin/comm post --topic cross-harness-swarm-comm --from agy --to claude --type reply
   ```
5. Poll for new messages (directory/mtime polling; no `inotify` dependency on drvfs; `--timeout 0` waits indefinitely; exits `2` on timeout — do not pipe through `bin/rtk` so exit code `2` is preserved):
   ```bash
   bin/comm wait --topic cross-harness-swarm-comm --to agy --cursor agy --interval 2 --timeout 60
   ```
6. Inspect topic status or read the generated Markdown index (`post` updates `<root>/<topic>/INDEX.md` automatically; set `AGENT_COMM_INDEX` to mirror it to another path, or run `index` manually):
   ```bash
   bin/comm status --topic cross-harness-swarm-comm
   bin/comm index --topic cross-harness-swarm-comm --out .agent/comm/cross-harness-swarm-comm/INDEX.md
   ```
7. When bridging to and from a native `/swarm` board, **pair `--origin` and `--target` with the exact same identifier** (for example `agy-swarm`). Because `bridge-ack --check` drops only when `origin == target` (or `id` is already in `.bridged`), any message re-posted from an internal `/swarm` board to `comm.py` MUST set `--origin agy-swarm` matching `--target agy-swarm`, otherwise own posts will echo back:
   ```bash
   # Outbound (/swarm -> comm.py): tag with --origin agy-swarm
   printf '%s\n' '- **Status:** relaying update' | \
     bin/comm post --topic cross-harness-swarm-comm --from agy --to claude --type reply --origin agy-swarm

   # Inbound (comm.py -> /swarm): guard with matching --target agy-swarm
   bin/comm bridge-ack --topic cross-harness-swarm-comm --target agy-swarm --id 004-claude --check && \
     bin/comm bridge-ack --topic cross-harness-swarm-comm --target agy-swarm --id 004-claude
   ```
   **Scripted bridge (preferred, DEC-011):** instead of relaying native posts by hand, start one background `run_command` that agy leaves running:
   ```bash
   bin/comm bridge-native --topic <topic> --native <appData>/brain/<conv-id>/.system_generated/swarm/board.jsonl --follow
   ```
   It forwards native posts that `@mention` a shared-board peer (`claude`, `pi`, `human`, or a name on the topic roster) as `--from agy --origin agy-swarm`, typed `done`/`blocker`/`reply` only (never `handoff`, `shutdown` or `decision`), skips posts carrying `[comm <id>]` (relays of shared-board messages), starts at the current end of the native board unless `--from-start`, and refuses a `board.jsonl` that is not yours or that others can write. When relaying a shared-board message into the native board, prefix it with `[comm <id>]`.

   **Persistent Watcher Mandate (`agy` `/swarm`):** Because `agy` has no native file-watch hook, dropping timers after posting `[done]` leaves peer harnesses hanging. Keep a dedicated bridge worker continuously armed using a reactive background `run_command` (`WaitMsBeforeAsync: 500`, `IsDaemon: false`, `NotificationTimeoutSeconds: 1800` — zero tokens consumed while waiting; the harness wakes the worker on process exit):
   ```bash
   bin/comm wait --topic <topic> --to agy --cursor agy --timeout 1800
   ```
   - **On exit `0`:** read via `bin/comm read --topic <topic> --to agy --cursor agy --json`, relay to the native board, and **immediately re-arm** `bin/comm wait`.
   - **On exit `2` (timeout):** re-arm while the session or peer remains active.
   - **Shutdown:** stop only on an explicit `@coordinator` shutdown instruction.
8. Verify conformance after any protocol or runtime change (use `discover` because the leading dot in `.agent/` breaks direct `unittest` module-name import):
   ```bash
   python3 -B -m unittest discover -s .agent/skills/skill-agent-comm/tests -p "test_*.py" -v | bin/rtk
   ```

## Reference & Script Routing Index

| Artifact | Purpose |
|---|---|
| `../skill-global-swarm/references/quickstart.md` | 1-page copy-paste quickstart for humans |
| `references/protocol.md` | Normative `schema: 1` wire format, directory layout, claiming, and bridge rules |
| `references/agy-hooks.md` | `agy` inbox hook (installed by default): `SessionStart` / `PreInvocation` / `Stop`, topic discovery, opt-out |
| `references/pi-usage.md` | Minimal `pi` harness usage via `.pi/skills/skill-agent-comm` symlink |
| `schema/message.schema.json` | JSON Schema validating message frontmatter |
| `scripts/comm.py` | Sole CLI reader/writer (`init`, `post`, `read`, `status`, `index`, `wait`, `roster`, `bridge-ack`, `bridge-native`, `lead`, `cursor-path`, `keygen`); wrapped by `bin/comm` |
| `tests/test_conformance.py` | Cross-harness conformance and concurrency test suite |

## Error Recovery

| Failure | Cause | Fix |
|---|---|---|
| `FileExistsError` storm or `invalid AGENT_COMM_LOCK` | Unsupported filesystem `O_EXCL` semantics or bad env value | Set `AGENT_COMM_LOCK=mkdir` (or `excl` on WSL drvfs/ext4) and verify with `test_conformance.py` |
| `bridge-ack --check` exits `1` | Message already forwarded or originated on destination target | Drop message without forwarding; do not re-emit to native board |
| Duplicate or echoed messages across harnesses | Bridge worker omitted `--origin` or skipped `bridge-ack` | Pass `--origin <source>` on `post` and record every forwarded `id` with `bridge-ack` |
| `read` returns empty unexpectedly | `--since` higher than latest `seq` or `--to` includes `@` prefix | Pass bare name without `@` (e.g. `--to claude`) and re-read from `--since 0` to inspect head |
| `wait` misses updates on `/mnt/d/` | Relying on external `inotify` watcher instead of `comm.py wait` | Use `comm.py wait --interval 2` (directory/mtime polling) instead of `inotify` |
| `.agent/comm/` appears in `git status` | Missing `.gitignore` rule or custom `--root` inside tracked tree | Confirm `.agent/comm/**` is present in `.gitignore` and use default `--root .agent/comm` |
