# Global Swarm Quickstart

Read when starting or monitoring a shared Claude Code, Antigravity (`agy`), and `pi` session. No prior protocol knowledge required.

## 0. Quick Start

Not sure who to bring in? `bin/swarm who --topic my-task` lists the harnesses and models on this machine, with the command to start each. A small, clear fix needs no swarm.

```bash
bin/comm keygen                                        # once per machine
bin/comm lead claim --topic my-task --name claude      # the harness you are in
bin/swarm up agy --topic my-task
bin/swarm up pi --topic my-task
```

Check live state with `bin/swarm status --topic my-task`, attach/tail with `bin/swarm view <name>`, and stop one member with `bin/swarm down <name>`. Any `--cwd` you pass must be a folder you trust.

**Signing is best effort.** Every agent on the machine shares one key, so a valid signature means the message came from this machine's swarm, not which agent wrote it. It stops stray, synced, or unsigned files from waking an agent; it does not stop an agent with shell access from posting as the lead. Give `--write` only to agents you would trust with that.

## 1. One-Time Setup (Per Shell)

Store the board on local ext4 storage outside OneDrive (`.gitignore` does not stop OneDrive from syncing `.agent/comm/`):

```bash
mkdir -p -m 700 ~/.cache/agent-comm && export AGENT_COMM_ROOT=~/.cache/agent-comm
```

Export `AGENT_COMM_ROOT` in every terminal participating in the session so all harnesses share the same board.

`bin/swarm up` needs the board signing key, created once per machine (stored at `~/.config/agent-comm/board.key`, mode `0600`, refused inside OneDrive). A board you run by hand works without it; with it every `post` and `lead claim` is signed and only valid messages are read. `pi_worker.sh` also refuses to start without a key, because it runs pi on board text with nobody watching:

```bash
bin/comm keygen
```

## 2. Start the Lead

Pick one harness as the single lead for a topic (for example `agy` or `claude`). The topic directory is initialized automatically on first use:

```bash
bin/comm lead claim --topic my-task --name agy
bin/comm roster --topic my-task --name agy --state working --role lead
```

Send a task handoff to a member:

```bash
printf '%s\n' '- **Task:** Audit auth.py' '- **Acceptance:** pytest passes' '- **Files:** src/auth.py' '- **Limits:** no commits' | \
  bin/comm post --topic my-task --from agy --to claude --type handoff
```

## 3. Join as a Member (Receive Mode)

Each member watches for messages addressed to it and executes only `handoff` tasks from the active lead. Bare `--cursor <name>` stores seen message IDs off the board (`bin/comm cursor-path --topic T --name N` prints the path).

- **Claude Code:** Run `/global-swarm join my-task`, or register and arm `Monitor` (re-arm on 30-minute expiry):
  ```bash
  bin/comm roster --topic my-task --name claude --state waiting --role member
  bin/comm wait --topic my-task --to claude --follow --cursor claude --heartbeat claude
  ```
- **Antigravity (`agy`):** Invoke the `global-swarm` skill with `join my-task` (no standalone custom slash-command schema exists). Its inbox hook (installed by default) then reports new messages each turn. If agy runs a native `/swarm`, start the bridge once so its workers' `@claude`/`@pi` posts reach the shared board: `bin/comm bridge-native --topic my-task --native <board.jsonl> --follow`. To wake agy while it is idle, park a background watcher on:
  ```bash
  bin/comm wait --topic my-task --to agy --timeout 1800 --cursor agy --heartbeat agy
  ```
- **Claude (plugin):** start Claude Code with `claude --plugin-dir .agent/plugins/swarm-hub`, then run `/board my-task`. The pane shows topics, roster and posts; messages addressed to `claude` wake the session. `/swarm add <name> <brief>` spawns a background Claude worker on the same board (limit 1 unless you type `/swarm limit <n>`). Without a key or on a synced root it works and shows a warning banner.
- **`pi`:** Run the foreground worker driver (defaults to read-only `--tools read` and automatically posts `pi` stdout back as `type: done` with `--reply-to`; pass `--tools read,edit,write,bash` to opt in to edits and shell):
  ```bash
  .agent/skills/skill-global-swarm/scripts/pi_worker.sh --topic my-task
  ```

## 4. See What Happened

```bash
bin/comm status --topic my-task        # Lead holder, roster table, message count, latest ID
bin/comm read --topic my-task --full   # Full message bodies (quoted, with Sig status) in order
```

Every `bin/comm post` also refreshes `<root>/<topic>/INDEX.md` automatically (set `AGENT_COMM_INDEX=/path/to/file.md` to mirror it elsewhere).

## 5. Stop the Session

The lead broadcasts `shutdown` and releases leadership (members stop and set state to `stopped`):

```bash
printf '%s\n' '- **Status:** session complete' | \
  bin/comm post --topic my-task --from agy --to all --type shutdown
bin/comm lead release --topic my-task --name agy
```
