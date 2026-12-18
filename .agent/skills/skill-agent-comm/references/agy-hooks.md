# Antigravity (`agy`) Optional Hook Integration

Antigravity (`agy`) has **no file-watch, timer, or async hook primitive**. All hooks are synchronous `type: "command"` handlers executed via `sh -c` that block the agent loop (default timeout 30s; stdin/stdout use strict protojson **camelCase**; workspace/user hooks fail open on error).

The core board protocol (`scripts/comm.py`) is 100% hook-independent. Use these hooks only when you want automatic push-like inbox checks without running `comm.py read` manually.

## Supported Events, Placement, and Working Directory

- **Events:** `SessionStart`, `PreInvocation`, `PostInvocation`, `Stop` (flat handler arrays); `PreToolUse`, `PostToolUse` (grouped `{matcher, hooks}`).
- **Canonical workspace file:** `.agent/hooks/hooks.json` (projected to `.agents/hooks.json` by `./scripts/hydrate.sh antigravity`).
- **Native `agy` plugin note:** If packaged as a native `agy` plugin (`plugin.json`), `hooks.json` must sit at the plugin root (not inside a `hooks/` subdirectory).
- **Working directory (`cwd`):** `agy` executes hook commands with `cwd` set to the directory containing `hooks.json` (for example `.agents/`), **not** the repository root. The helper `scripts/agy_hook.py` is invoked via `../.agent/skills/skill-agent-comm/scripts/agy_hook.py`, reads stdin protojson, and runs `comm.py` with `cwd=ev.get("cwd") or "."` so the default `--root .agent/comm` resolves relative to the workspace root. Set `AGENT_COMM_TOPIC` (default: `cross-harness-swarm-comm`) and optionally `AGENT_COMM_ROOT` in the environment to override the topic or board root.

## Cursor Semantics (Seen-ID Set, Never Max `seq`)

Never track `max(seq)` with `--since` for incremental consumption: claim order does not equal write order (a writer claiming `seq=5` may finish writing after `seq=6`, causing a reader storing `6` to skip `5`).

- Use `comm.py read --cursor <file>` instead. It maintains an atomically updated newline-separated set of seen message IDs, creates the parent directory and file automatically when recording unread messages, and returns only unseen messages.
- `SessionStart` and `PreInvocation` both pass `--cursor <artifactDirectoryPath>/scratch/agy.cursor` so `SessionStart` does not re-inject unbounded topic history across restarts and `PreInvocation` never duplicates startup messages.
- `Stop` **peeks without advancing** `agy.cursor` (it calls `read --json` without `--cursor` and filters out IDs already listed in `agy.cursor`), so it does not swallow unread messages before the next `PreInvocation` injects them. When unread messages exist and `continuationActive` is false, `Stop` returns `"decision": "continue"` with the unread IDs in `reason`; otherwise it returns explicit `"decision": "allow"` (per `agy` hook docs, `decision` is required and any value other than `"continue"` allows the agent to stop).

```json
{
  "agent-comm-inbox": {
    "enabled": false,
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
