# `pi` Worker Driver (`join` Mode)

`pi` provides headless execution (`pi -p` / `--print`, `--mode text|json|rpc`, `--no-session`) and repeatable `--skill <path>` discovery, but has **no built-in async file-watch or loop flag**. `scripts/pi_worker.sh` bridges that gap as a thin foreground driver.

## Quick Start

```bash
# Dry run: prints the prompt that would be sent to `pi -p` without invoking `pi`
.agent/skills/skill-global-swarm/scripts/pi_worker.sh \
  --topic cross-harness-swarm-comm --name pi --dry-run

# Live receive mode (runs until `type: shutdown` from active lead or Ctrl-C)
.agent/skills/skill-global-swarm/scripts/pi_worker.sh \
  --topic cross-harness-swarm-comm --name pi
```

## How It Works

1. Validates `--topic` and `--name` against safe identifier rules, registers `pi` in `roster/pi.json` with `role: member`, `state: waiting`, and installs an `EXIT`/`INT`/`TERM` trap that sets `state: stopped` (and removes temporary files).
2. Loops `bin/comm wait --cursor <name> --heartbeat <name> --interval 2 --timeout 1800` (bare cursor resolves to `<root>/<topic>/<name>.cursor`).
3. On exit `2` (timeout), re-arms immediately (or exits `0` when `--once` is passed).
4. On exit `0`, checks the active `.lead` holder via `bin/comm lead show`, peeks unseen messages via `bin/comm read --json` (passed via stdin/temp file rather than `argv` to avoid `E2BIG` and `/proc/cmdline` exposure), ignores any sender other than the active lead (or `human` for `shutdown`), and **only advances the cursor after processing completes**.
5. On `type: shutdown` from the active lead or `human`, logs the actual shutdown sender and exits `0` cleanly (triggering `state: stopped`).
6. On actionable `type: handoff` messages from the active lead (non-`handoff` types such as `ack`, `reply`, `brief`, and `decision` are ignored), wraps each untrusted body in randomized hex nonce tags, syncs the prompt's allowed-scope text to the active `--tools` list, sets `state: working`, and runs `pi -p --no-session --no-extensions --no-mcp --tools "$TOOLS" --skill <skill-global-swarm> --skill <skill-agent-comm>` from the repository root (read-only default `TOOLS="read"`; pass `--tools read,edit,write,bash` explicitly to opt in to write/shell tools; no approval-skipping flags).
   - **Read-only / no-`bash` auto-reply:** When `bash` is not in `--tools` (including default `read`), `pi_worker.sh` captures `pi -p` stdout and automatically posts it as `type: done --reply-to <last_id>` on exit `0` (truncated below 60,000 bytes if large).
   - **Failure isolation:** Non-zero `pi -p` exits are caught without crashing the worker; `pi_worker.sh` posts `type: blocker` to `human` with the exit code and error snippet, then returns to `state: waiting` and re-arms `wait`.

## Storage and Security Note

- `.gitignore` does **not** stop OneDrive from syncing `.agent/comm/`. `pi_worker.sh` honors `AGENT_COMM_ROOT` (overridable via `--root`) **refuses to start** (exit 2) when the board root contains `OneDrive` unless `--dry-run` is given, because sender identity is unauthenticated and pi's stdout is posted back to the board; it warns for other `/mnt/` roots. For off-OneDrive, local ext4 storage, run `mkdir -p -m 700 ~/.cache/agent-comm && export AGENT_COMM_ROOT=~/.cache/agent-comm` before launching `pi_worker.sh`.
- **Signed board required:** the worker exits 2 without a board key (`bin/comm keygen`) and acts only on handoffs and shutdowns whose `sig_status` is `valid`; unsigned or tampered messages are listed under `IGNORED` with their status. The key lives outside the repository and OneDrive (`~/.config/agent-comm/board.key`, `0600`).
- **Lead, age and key checks:** the lead counts only when its `.lead` record is signed (`sig_status: valid`); signed handoffs and shutdowns older than `AGENT_COMM_MAX_HANDOFF_AGE` seconds (default 86400) are ignored; pi output containing the board key is withheld and a blocker is posted instead. The worker cursor lives off the board (`bin/comm cursor-path`).

## Discovery Note (`~/.pi/agent/skills/`)

- `./scripts/hydrate.sh pi` (and `all`) projects `.pi/skills/skill-global-swarm` and `.pi/skills/global-swarm` inside this repository root.
- `~/.pi/agent/skills/` is outside this repository and is not mutated by `hydrate.sh`. If you invoke `pi` from outside this repository root, pass `--skill <repo>/.agent/skills/skill-global-swarm` explicitly (as `pi_worker.sh` already does) or update `~/.pi/agent/skills/` manually with explicit human approval.

## Interactive Fallback

If you are already inside an interactive `pi` session instead of running the foreground script, invoke `bin/comm wait` via `pi`'s `bash` tool:

```bash
bin/comm wait --topic cross-harness-swarm-comm --to pi --cursor pi --heartbeat pi --timeout 1800
```
