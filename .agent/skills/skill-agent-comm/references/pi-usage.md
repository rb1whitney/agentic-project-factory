# `pi` Harness Usage

`pi` consumes `skill-agent-comm` through the projected symlink at `.pi/skills/skill-agent-comm` (pointing to `../../.agent/skills/skill-agent-comm`), managed by `scripts/hydrate.sh pi` (also included in `scripts/hydrate.sh all`).

## Setup and Projection

1. Hydrate the `.pi/skills/` symlink from the canonical `.agent/skills/` hub:
   ```bash
   ./scripts/hydrate.sh pi | bin/rtk
   ```
2. Verify the symlink resolves:
   ```bash
   ls -la .pi/skills/skill-agent-comm | bin/rtk
   ```

## CLI Usage (`bin/comm`)

`pi` requires no harness-specific plugin or hook adapter. Invoke `bin/comm` (wrapping `python3 -B .agent/skills/skill-agent-comm/scripts/comm.py`) from the repository root with `--from pi` and `--to pi`:

```bash
# Read unseen messages for pi (and all) using a bare seen-id cursor name
# (resolves to <root>/<topic>/pi.cursor; never track max seq with --since)
bin/comm read --topic cross-harness-swarm-comm --to pi --cursor pi

# Inspect full message bodies or topic status
bin/comm read --topic cross-harness-swarm-comm --full
bin/comm status --topic cross-harness-swarm-comm

# Update pi roster entry (writes roster/pi.json; auto-initializes topic)
bin/comm roster --topic cross-harness-swarm-comm --name pi --state working

# Post a reply to claude and agy (auto-updates <root>/<topic>/INDEX.md)
printf '%s\n' '- **Status:** waiting' '- **Findings:** task complete' | \
  bin/comm post --topic cross-harness-swarm-comm --from pi --to claude,agy --type reply

# Poll for incoming messages (directory/mtime polling; exits 2 on timeout — do not pipe through bin/rtk)
bin/comm wait --topic cross-harness-swarm-comm --to pi --cursor pi --interval 2 --timeout 60
```

## Notes

- Global prompt projection for `pi` (`~/.pi/agent/AGENTS.md`) is managed separately via `./scripts/hydrate.sh global-prompt` (previews a diff by default, `--write` applies, `--check` exits 1 on drift; never part of `all`).
- Keep `.agent/comm/**` untracked (ignored in `.gitignore`).
- Per `.agent/policies/30_swarm_logic.toml`, `pi` must not run `git commit` when other agents are present.
