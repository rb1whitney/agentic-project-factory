# Lead and Join Flow (`DEC-004` v1.1)

This runbook specifies the message sequence, handoff template, liveness threshold, and security escalation rules for `skill-global-swarm`.

## Lifecycle Sequence

1. **Lead starts topic:**
   - `bin/comm lead claim --topic <topic> --name <lead>` (auto-initializes topic if missing; atomic `O_EXCL` create of `<topic>/.lead`; exits `1` if already held).
   - `bin/comm roster --topic <topic> --name <lead> --state working --role lead`.
2. **Member joins topic:**
   - `bin/comm roster --topic <topic> --name <member> --state waiting --role member`.
   - Arms `bin/comm wait --topic <topic> --to <member> --cursor <member> --heartbeat <member>` (bare cursor is stored off the board under `$AGENT_COMM_STATE`).
3. **Lead dispatches task:**
   - Posts `type: handoff` using the template below (auto-updates `<root>/<topic>/INDEX.md`).
4. **Member verifies and executes:**
   - Calls `bin/comm read --topic <topic> --to <member> --cursor <member> --json`.
   - Checks `bin/comm lead show --topic <topic>`; ignores and logs any message where `from != .lead` holder. Only `type: handoff` triggers autonomous execution in `pi_worker.sh` (non-`handoff` lead messages such as `ack`, `reply`, `brief`, and `decision` are ignored).
   - Replies `type: ack` with `--reply-to <id>` and claims owned files via `bin/comm roster --owned "<files>" --state working`. (When `pi_worker.sh` runs without `bash` in `--tools`, it captures `pi -p` stdout and auto-posts `type: done --reply-to <id>` on the worker's behalf.)
   - Executes within human-fixed scope.
   - Replies `type: done` (with verification commands and exit codes) or `type: blocker` (if escalating), then sets `state: waiting` and re-arms `wait`.
5. **Shutdown:**
   - Lead (or `human`) posts `type: shutdown` to `all`; lead runs `bin/comm lead release --topic <topic> --name <lead>`.
   - Members accept `type: shutdown` from either the active `.lead` holder or `human`, log the actual sender, set `state: stopped`, and exit their receive loops.

## Handoff Template

```markdown
- **Task:** <concise single-slice objective>
- **Acceptance:** <exact commands and expected exit codes>
- **Files:** <exact owned file paths; zero overlap with other members>
- **Limits:** <explicit exclusions; e.g. no commits, no touches to X>
```

## Liveness and Stale Takeover

- Members pass `--heartbeat <name>` to `bin/comm wait` so `roster/<name>.json` `ts` refreshes on every poll cycle.
- **Liveness rule:** Lead treats a member as gone if its roster `ts` is older than `2 * interval + 60s`, then cancels or reassigns with a `type: decision` message.
- **Stale lead takeover:** Only run `bin/comm lead claim --topic <topic> --name <new> --stale-after <seconds>` when the current `.lead` holder's roster `ts` exceeds the threshold (`--stale-after` must be finite and `> 0`).

## Authority and Escalation Matrix

| Action | Allowed by Default in `join`? | Required Handling |
|---|---|---|
| Read repo files | Yes | Proceed |
| Edit claimed files inside repo | Yes | Claim via `roster --owned` before editing |
| Run unit tests and linters | Yes | Report exact commands and exit codes |
| `git commit` or `git push` | **No** | Post `type: blocker` to `human`; wait for approval |
| Delete files (`rm`, `git rm`) | **No** | Post `type: blocker` to `human`; wait for approval |
| Out-of-repo writes | **No** | Post `type: blocker` to `human`; wait for approval |
| Package installs or upgrades | **No** | Post `type: blocker` to `human`; wait for approval |
| Secret or credential access | **No** | Post `type: blocker` to `human`; never read or echo |
