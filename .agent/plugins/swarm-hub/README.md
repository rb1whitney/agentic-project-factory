# swarm-hub

agy-style swarm for Claude Code on the shared, HMAC-signed `comm.py` board, so Claude workers, agy and pi share one board.

- `/swarm add <name> <brief>`: spawn a named background worker; its brief is posted to the board. Workers sleep and are woken when a signed board message addresses them.
- `/swarm kill <name>`: post a shutdown and stop waking it; the name stays reserved.
- `/swarm status | title <t> | topic <t> | limit <n> | board`
- `/board [topic]`: open the board pane (topics, roster, signed posts).
- Messages addressed to `claude` raise a toast and queue one wake prompt per turn. A stall toast fires after 5 minutes without posts while workers are active.

## Safety

- Nothing polls until `/board` or `/swarm` is run in the session, because polling runs `comm.py`. Both commands run at once, even while Claude is working.
- Signing is opt-in. Without a board key the swarm works on unsigned messages and a banner above the prompt says so; `bin/comm keygen` turns signing on, after which only messages with a `valid` signature wake anyone or show in the pane.
- A board root in OneDrive, Dropbox, Google Drive or iCloud also raises the banner; `AGENT_COMM_ROOT=~/.cache/agent-comm` keeps the board local. The banner's Hide button dismisses it for the session.
- `/swarm add`, `kill` and `limit` run only from the user's own typed command, never from the model or a task.
- The worker limit defaults to 1 (AGENTS.md section 3); only a typed `/swarm limit <n>` raises it.

`comm.py` is taken from `AGENT_COMM_PY` (absolute path) if set, then the plugin's bundled copy, then the repository the plugin lives in. It is never taken from the open folder, because a cloned repository could ship its own. The board is `AGENT_COMM_ROOT`, or `.agent/comm` in the open folder. Signing is best effort: every agent on the machine shares one key. Develop with `claude --plugin-dir .agent/plugins/swarm-hub`; test with `claude plugin test .agent/plugins/swarm-hub`.
