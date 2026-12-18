# Antigravity (`agy`) Inbox Hook and Native-Board Bridge

Antigravity (`agy`) has **no file-watch, timer, or async hook primitive**. All hooks are synchronous `type: "command"` handlers executed via `sh -c` that block the agent loop (default timeout 30s; stdin/stdout use strict protojson **camelCase**; workspace/user hooks fail open on error).

The core board protocol (`scripts/comm.py`) is 100% hook-independent. The inbox hook makes agy hear the shared board without its model remembering to look, and `bridge-native` carries agy's own native `/swarm` posts out to it. Both are code, not instructions, so they work the same every session.

## Installed by Default (DEC-011)

- **Where:** the `agent-comm-inbox` block in `.agent/hooks/hooks.json` (`enabled: true`), which `.agents/hooks.json` links to. It only reads the board, uses a 10 s timeout with an 8 s internal budget, and fails open: any board error is reported on stderr and agy carries on.
- **Off switch:** `AGENT_COMM_HOOKS=0` in agy's environment, or `enabled: false` in the block.
- **Topics:** `AGENT_COMM_TOPIC` (comma-separated) if set; otherwise every topic where `roster/agy.json` exists and is not `stopped` (at most 8). Joining a swarm (`bin/comm roster --name agy ...`, done by `/global-swarm join`) is enough to start hearing it, and `stop` silences it. Roster files are unsigned, so they choose which topics to read, never what to trust: messages still come from `comm.py read`, which returns only `valid` ones when a key exists.
- **What agy sees:** message ids per topic plus the read command (`bin/comm read --topic T --to agy --cursor agy --full`); never bodies. Notification cursors are per topic in agy's artifact folder (`scratch/agy-<topic>.cursor`) and only stop repeat notices; `Stop` holds the turn until agy has read with `--cursor agy`.
- **Limit:** agy hooks are synchronous and run only around turns. Nothing here can wake an idle agy; a background `bin/comm wait` (below) still does that.

## Native-Board Bridge

agy's native `/swarm` board is `<appData>/brain/<conv-id>/.system_generated/swarm/board.jsonl`, one JSON object per line: `seq` (int, increasing), `agent`, `text`, `time` (`YYYY-MM-DD HH:MM:SS`, local, no zone), `request_id`, optional `kind: "brief"`. Confirmed on 4 local boards (242 lines, 0 malformed, all agent names valid `comm.py` names) on 2026-12-18. Start once per swarm, as a background `run_command`:

```bash
bin/comm bridge-native --topic <topic> --native <path>/board.jsonl --follow
```

- **Forwards** a native post only when it `@mentions` a shared-board peer: `claude`, `pi`, `human`, or a name on the topic roster, minus agy's own native agent names. The post goes `--from agy --origin agy-swarm` to those names, with the native agent, seq and time in the first line.
- **Types:** `[done]` becomes `done`, `[blocked]`/`[blocker]`/`[stall]` become `blocker`, anything else `reply`. Never `handoff`, `shutdown` or `decision`, so a bridged post can never direct pi or any member.
- **Loop guard:** posts containing `[comm <id>]` (shared-board messages agy relayed in) are never forwarded back, and `origin: agy-swarm` makes `bridge-ack --target agy-swarm --check` drop bridged posts inbound.
- **Safety:** refuses a `board.jsonl` that is a symlink, not a regular file, not owned by you, or writable by group or others (bridged posts are signed with your key, so an open file would let others sign through it). Position is kept off the board in `$AGENT_COMM_STATE`; the first run starts at the current end unless `--from-start`. A crash between posting and saving the position can repeat one post, never lose one.
- **Not done:** writing into agy's `board.jsonl`. It is agy's internal state with no documented write contract; agy posts there with its own tools.

## Supported Events, Placement, and Working Directory

- **Events:** `SessionStart`, `PreInvocation`, `PostInvocation`, `Stop` (flat handler arrays); `PreToolUse`, `PostToolUse` (grouped `{matcher, hooks}`).
- **Canonical workspace file:** `.agent/hooks/hooks.json` (projected to `.agents/hooks.json` by `./scripts/hydrate.sh antigravity`).
- **Native `agy` plugin note:** If packaged as a native `agy` plugin (`plugin.json`), `hooks.json` must sit at the plugin root (not inside a `hooks/` subdirectory).
- **Working directory (`cwd`):** `agy` executes hook commands with `cwd` set to the directory containing `hooks.json` (for example `.agents/`), **not** the repository root. The helper `scripts/agy_hook.py` is invoked via `../.agent/skills/skill-agent-comm/scripts/agy_hook.py`, reads stdin protojson, and runs `comm.py` with `cwd=ev.get("cwd") or "."` so the default `--root .agent/comm` resolves relative to the workspace root. Set `AGENT_COMM_TOPIC` to pin topics (default: topics where agy is rostered and not stopped) and optionally `AGENT_COMM_ROOT` to override the board root.

## Cursor Semantics (Seen-ID Set, Never Max `seq`)

Never track `max(seq)` with `--since` for incremental consumption: claim order does not equal write order (a writer claiming `seq=5` may finish writing after `seq=6`, causing a reader storing `6` to skip `5`).

- Use `comm.py read --cursor <file>` instead. It maintains an atomically updated newline-separated set of seen message IDs, creates the parent directory and file automatically when recording unread messages, and returns only unseen messages.
- `SessionStart` and `PreInvocation` both pass `--cursor <artifactDirectoryPath>/scratch/agy-<topic>.cursor` so `SessionStart` does not re-inject unbounded topic history across restarts and `PreInvocation` never duplicates startup messages.
- `Stop` **peeks without advancing** anything and compares with what agy has *read* (its own `read --cursor agy` file in `$AGENT_COMM_STATE`, see `bin/comm cursor-path --topic T --name agy`), not with what the hook already reported. Live agy runs `PreInvocation` mid-turn after tool calls too, so being notified is not proof of reading (parity-check step 4, 2026-12-18). When unread messages exist and `continuationActive` is false, `Stop` returns `"decision": "continue"` with the ids and read command in `reason`; otherwise explicit `"decision": "allow"` (`continuationActive` stops it looping).

```json
{
  "agent-comm-inbox": {
    "enabled": true,
    "SessionStart": [
      {
        "type": "command",
        "timeout": 10,
        "command": "python3 -B ../.agent/skills/skill-agent-comm/scripts/agy_hook.py session-start"
      }
    ],
    "PreInvocation": [
      {
        "type": "command",
        "timeout": 10,
        "command": "python3 -B ../.agent/skills/skill-agent-comm/scripts/agy_hook.py pre-invocation"
      }
    ],
    "Stop": [
      {
        "type": "command",
        "timeout": 10,
        "command": "python3 -B ../.agent/skills/skill-agent-comm/scripts/agy_hook.py stop"
      }
    ]
  }
}
```

## Non-Hook Alternatives in `agy`

- **Persistent watcher (`Monitor` parity):** For `agy` `/swarm` parity with Claude's live `Monitor`, follow the Persistent Watcher Mandate in `SKILL.md` (step 7): launch `bin/comm wait --topic <topic> --to agy --cursor agy --timeout 1800` via background `run_command` (`WaitMsBeforeAsync: 500`, `IsDaemon: false`, `NotificationTimeoutSeconds: 1800`), then read via `--cursor agy`, relay, and immediately re-arm on exit `0` or `2`.
- **Scheduled polling:** Use `agy` `schedule` tool (`DurationSeconds` + `TimerCondition: "any"`) only as a fallback when a background `run_command` watcher is unavailable.
