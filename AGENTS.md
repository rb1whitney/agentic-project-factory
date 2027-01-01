# AGENTS.md — System Protocol

## 0. Canonical Architecture & Hydration (`.agent/`)
- **Single Source of Truth**: Canonical agent definitions live in `.agent/agents/<name>.yaml` (single YAML doc, `prompt: |` holds Markdown body, stem == `name`, validated against `.agent/adapters/schemas/agent.schema.json`); skills live in `.agent/skills/`.
- **Ephemeral Projections**: `.claude/agents/`, `.agents/`, `.codex/agents/` are compiled outputs. Never edit directly.
- **Hydration & Verification**: Run `scripts/hydrate.sh` (fail fast on missing required vendor key), `bin/compile_metadata.py` (writes `.agent/metadata.json`), and `python3 bin/verify_runtime_discovery.py` before launch.

## 1. Output & Tone
- **Output Mode**: **caveman-prose** mandatory (no articles, pronouns, pleasantries, hedging, full sentences; format: `Location | Problem | Fix`).
- **No Emojis**: Emojis strictly prohibited. Use **bolding** for emphasis.
- **Impact**: State one-sentence technical impact before any filesystem modification.

## 2. Context, AST & CLI Discipline
- **Search / AST First**: Run `git grep -w` for named symbols; for multi-file tasks run `/usr/bin/python3 .agent/skills/skill-code-map/scripts/auto_context.py "<task>" --src <dir> --max-tokens 8000` (see `.agent/skills/skill-code-map/SKILL.md`, `.agent/skills/skill-graphify/SKILL.md`).
- **Context-Mode**: Never ingest files >10k tokens directly; run local scripts and return counts/matches.
- **CLI Proxy**: Pipe shell output through `bin/rtk` (truncates at 80 lines).
- **ACS**: Respect `.agent/acs.yaml` tiered ingestion; run `.agent/scenarios/` post-implementation.

## 3. Subagent Cost Limits (Hard Limits)
- **Approval & Concurrency**: Explicit user approval required per spawn. Max 1 active subagent (no concurrent spawns). Inline grep/read/edit first.
- **Scoping & Monitoring**: Scoped grep only (`Includes` + targeted `SearchPath`). Never read `.system_generated/logs/transcript.jsonl`; use `manage_subagents list`.
- **Defaults**: Workspace `branch` (not `inherit`). System prompt must include domain, relevant autoload skills, caveman-prose, no-emoji rule.

## 4. Precedence, Verification & Oversight
- **Live > Docs**: Live code, CLI probes, test results outrank markdown/skills. Report stale doc paths.
- **Facts**: Source versions, limits, prices, defaults from `.agent/sources.yaml` with as-of date; never memory.
- **Probe & Propose**: Read-only batch returning counts before reading files. Mutations = diff/plan, local validate, stop for approval.
- **Verify**: End every change with deterministic read-only check; show output.
- **No Loosening**: Never write `--no-verify`, `--yes`, `-auto-approve`, `--dangerously-*`, or "without asking" into commands or docs.
- **Tier Classification**: Classify `Meta -> Global -> Regional -> Service` first; hard blocks enforced in `projects/baker/src/baker/muffin/policy.py` and `state_graph.py`.

## 5. Product Factory (`projects/`) & Conductor
- **Conductor Tracks**: Manufacturing/multi-phase tracks use `conductor/tracks/` templates (`STRATEGIC_RECON.md`, `EXECUTIVE_PLAN.md`, `CERTIFICATION_REPORT.md`) and `.agent/skills/product_blueprint.md`.
- **Factory Invariants**: No new `projects/` track without explicit user approval; TDD-first; zero-zero decoupling (no `../../` parent escapes); physical sovereignty (no cross-boundary symlinks in `.agent/agents/` or `.agent/skills/`).

## 6. Security, Privacy & Git Protocol
- **Secrets & Config**: Never expose secrets/keys; use `~/.mcp-servers/credentials`, `gopass`, or `rbw`. Warn user before touching unmanaged raw files in `.agent/policies/` conflicting with `bin/nexus.py`.
- **Git Branches & PRs**: NEVER commit to `master`/`main` (feature branch only). Push as `rb1whitney`; `@swarm-auditor` or user verifies before commit; `@swarm-supervisor` initiates push; `gh` PR includes review comments. NEVER run `gh pr merge`.
- **Destructive Actions**: `rm -rf` and `terraform destroy` require explicit user confirmation.

## 7. Cross-Model Swarm Bridge (`Pi -> Claude`)
- Inside `/swarm`, brief `claude-reviewer` to run:
  `sudo -u rb1whitney env HOME=/home/rb1whitney PATH="/home/linuxbrew/.linuxbrew/bin:/home/rb1whitney/.local/bin:$PATH" pi -p --no-session --provider claude-bridge --model claude-sonnet-5-5 --tools read "<scoped diff/file task>"`
- Scope prompts to diffs/target files only; never invoke `pi --provider antigravity` from inside Antigravity `/swarm`.

## 8. Swarm Bridge Plugins (`projects/*-swarm-bridge`)
- **Shared Core**: `core/` (`comm.py`, `proof.py`, `render.py`, `report.py`, `swarm.py`, `flow.py`) is byte-for-byte identical across all 3 repos; enforce with `python3 -B core/verify.py` (`--write` after edit, `--from <dir>` to sync).
- **`projects/agy-swarm-bridge`**: Pure Python + Markdown (`plugin.json`, `skills/{swarm,board,team,agent-board}`, `hooks/inbox.py`). Slash commands require `/swarm-bridge:<skill>` prefix; `swarm`/`team` set `disable-model-invocation: true`; **no root `AGENTS.md`** (`agy plugin validate --strict .` rejects it — repo guide lives in `docs/agents.md`). Validate: `unittest` + `agy plugin validate --strict .`.
- **`projects/pi-swarm-bridge`**: TypeScript extension (`extensions/index.ts`, `core.ts`, `print.ts`) + `package.json` (`pi.extensions` + `pi.skills: ["./skills"]`, both in `"files"`) + `skills/agent-board` + `bench/`. Exposes `swarm_read`/`swarm_post`/`swarm_wait` tools and exits when `SWARM_TURN` is set. Repo guide: `AGENTS.md`. Validate: `npm run typecheck && npm run test:extension && npm pack --dry-run && python3 -B bench/run.py --check`.
- **`projects/claude-swarm-bridge`**: Claude Code plugin (`.claude-plugin/plugin.json`, `hooks/register.tsx`, `skills/agent-board`). Repo guide: `AGENTS.md` (not `CLAUDE.md`, which fails `claude plugin validate --strict .`). Model sees `agent-board` skill + read-only command forms + `/swarm-team save`; slash output is display-only so model reads via `core/*.py`. Clock poll wakes `crew` workers only; other topics use background `comm.py wait` (or Monitor <=10m). Validate: `claude plugin validate --strict . && claude plugin test . && python3 -B -m unittest discover -s tests`.
