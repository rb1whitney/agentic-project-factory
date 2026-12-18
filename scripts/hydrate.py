#!/usr/bin/env python3
"""
Multi-Harness Hydration Engine (v2.1)
Translates canonical agent definitions (.agent/agents/*.yaml) into:
- Claude Code:   .claude/agents/*.md
- Antigravity:   .agents/agents/*.md & .agents/*.json
- Codex:         .codex/agents/*.toml
Also projects per-harness settings (.agent/adapters/settings/<harness>.json) and
skill symlinks (.agent/skills/* -> .claude/skills, .agents/skills). Everything
outside .agent/ is a generated build artifact; .agent/ is the only source.
"""

import difflib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

import yaml

CANONICAL_DIR = Path(".agent/agents")
SKILLS_DIR = Path(".agent/skills")
CONTRACTS_DIR = Path(".agent/contracts")
MAP_FILE = Path(".agent/adapters/map.yaml")
SETTINGS_DIR = Path(".agent/adapters/settings")
SCHEMA_DIR = Path(".agent/adapters/schemas")


def validate_contracts():
    """Validate SaP child contracts in .agent/contracts/*.yaml against contract.schema.json."""
    if not CONTRACTS_DIR.exists():
        return
    for cf in sorted(CONTRACTS_DIR.glob("*.yaml")):
        try:
            data = yaml.safe_load(cf.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"Validation Error: '{cf}' is not valid YAML: {e}", file=sys.stderr)
            sys.exit(1)
        validate_json(data, "contract.schema.json", str(cf))
        if cf.stem != data.get("id"):
            print(f"Validation Error: '{cf}' stem must equal contract id '{data.get('id')}'.", file=sys.stderr)
            sys.exit(1)


def validate_json(data, schema_name, label):
    """Fail loud: harnesses silently drop or hang on malformed config (see adapter pattern #3)."""
    try:
        import jsonschema
    except ImportError:
        print(f"Warning: jsonschema not installed; skipping schema validation of {label}", file=sys.stderr)
        return
    schema = json.loads((SCHEMA_DIR / schema_name).read_text())
    errors = sorted(jsonschema.Draft7Validator(schema).iter_errors(data), key=lambda e: list(e.path))
    if errors:
        for e in errors:
            loc = "/".join(str(x) for x in e.path) or "<root>"
            print(f"Schema error in {label} at {loc}: {e.message}", file=sys.stderr)
        sys.exit(1)


def drop_symlinks(directory, pattern):
    # open(..., "w") follows symlinks; a legacy link into .agent/agents would
    # write generated output into the source vault.
    for existing in directory.glob(pattern):
        if existing.is_symlink():
            existing.unlink()


def hydrate_settings(harness, dest):
    src = SETTINGS_DIR / f"{harness}.json"
    if not src.exists():
        print(f"Error: missing canonical settings '{src}'", file=sys.stderr)
        sys.exit(1)
    data = json.loads(src.read_text())
    validate_json(data, "claude-code-settings.schema.json", str(src))
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink():
        dest.unlink()
    dest.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Hydrated {harness} settings: {dest}")


SKILL_ALIASES = {
    "global-swarm": "skill-global-swarm",
}


def hydrate_skills(skill_dir):
    skill_dir.mkdir(parents=True, exist_ok=True)
    sources = set()
    for d in SKILLS_DIR.iterdir():
        if d.is_symlink():
            print(f"Error: symlinked entry '{d}' is not allowed inside canonical '{SKILLS_DIR}'", file=sys.stderr)
            sys.exit(1)
        if d.is_dir() and (d / "SKILL.md").exists():
            sources.add(d.name)
    for alias in SKILL_ALIASES:
        if Path(alias).name != alias or alias in (".", "..") or "/" in alias or "\\" in alias:
            print(f"Error: invalid SKILL_ALIASES key '{alias}'", file=sys.stderr)
            sys.exit(1)
    aliases = {alias: target for alias, target in SKILL_ALIASES.items() if target in sources}
    expected = {name: name for name in sources}
    expected.update(aliases)
    for existing in skill_dir.iterdir():
        if existing.is_symlink() and existing.name not in expected:
            print(f"Pruning stale skill link: {existing}")
            existing.unlink()
    for name, target in sorted(expected.items()):
        link = skill_dir / name
        rel = os.path.relpath(SKILLS_DIR / target, skill_dir)
        if link.is_symlink() and os.readlink(link) == rel:
            continue
        if link.is_symlink():
            link.unlink()
        elif link.exists():
            print(f"Error: {link} exists and is not a symlink", file=sys.stderr)
            sys.exit(1)
        link.symlink_to(rel)


def hydrate_pi():
    hydrate_skills(Path(".pi/skills"))
    print("Hydrated pi skills -> .pi/skills")


def load_map():
    if not MAP_FILE.exists():
        print(f"Configuration Error: Adapter map '{MAP_FILE}' not found.", file=sys.stderr)
        sys.exit(1)
    with open(MAP_FILE, "r") as f:
        data = yaml.safe_load(f)
    return data


def parse_agent_file(path, map_data):
    with open(path, "r") as f:
        content = f.read()

    try:
        header = yaml.safe_load(content)
    except Exception as e:
        print(f"Validation Error: '{path}' is not valid YAML: {e}", file=sys.stderr)
        sys.exit(1)
    if not isinstance(header, dict) or "prompt" not in header:
        print(
            f"Validation Error: '{path}' must be a single YAML document with a 'prompt' field "
            "(legacy '---' + Markdown body format is no longer supported).",
            file=sys.stderr,
        )
        sys.exit(1)
    validate_json(header, "agent.schema.json", str(path))
    body = header["prompt"].strip()

    name = header["name"]
    if Path(path).stem != name:
        print(f"Validation Error: '{path}' stem must equal name '{name}'.", file=sys.stderr)
        sys.exit(1)
    description = header["description"]

    tier = header.get("tier")
    capabilities = header.get("capabilities")
    skills = header.get("skills", [])
    returns = header.get("returns")
    role = header.get("role", "worker")

    # Strict Fail Loud Invariant: No fallback guessing allowed
    if not capabilities or not tier:
        print(
            f"Validation Error: '{path}' missing required 'capabilities' or 'tier'. Fail-loud invariant triggered.",
            file=sys.stderr,
        )
        sys.exit(1)

    # Pre-Flight Validation Rules
    allowed_caps = {"read", "search", "write", "shell", "web", "delegate"}
    for c in capabilities:
        if c not in allowed_caps:
            print(f"Validation Error: Unknown capability '{c}' in '{path}'. Must be in {allowed_caps}", file=sys.stderr)
            sys.exit(1)

    # Worker vs Orchestrator constraint
    if "delegate" in capabilities and role != "orchestrator":
        if "supervisor" in name or "orchestrator" in name:
            role = "orchestrator"
        else:
            print(f"Security Error: Non-orchestrator agent '{name}' holds 'delegate' capability.", file=sys.stderr)
            sys.exit(1)

    return {
        "path": str(path),
        "name": name,
        "description": description,
        "role": role,
        "tier": tier,
        "capabilities": capabilities,
        "skills": skills,
        "returns": returns,
        "body": body,
    }


def hydrate_claude(agents, map_data, provider="native"):
    harnesses = map_data.get("harnesses", map_data)
    claude_cfg = harnesses.get("claude", {})
    out_dir = Path(".claude/agents")
    out_dir.mkdir(parents=True, exist_ok=True)
    drop_symlinks(out_dir, "*.md")
    hydrate_settings("claude", Path(".claude/settings.json"))
    hydrate_skills(Path(".claude/skills"))
    cap_map = claude_cfg.get("capabilities", {})
    tier_map = claude_cfg.get("tiers", {})
    disallowed_default = claude_cfg.get("disallowed_when_no_delegate", ["Task", "Agent"])

    # Prune stale output files
    expected_files = {f"{agent['name']}.md" for agent in agents}
    for existing in out_dir.glob("*.md"):
        if existing.name not in expected_files:
            print(f"Pruning stale Claude artifact: {existing}")
            existing.unlink()

    for agent in agents:
        tier = agent["tier"]
        model = tier_map.get(tier, "sonnet")

        tools = []
        for cap in agent["capabilities"]:
            if cap in cap_map:
                tools.extend(cap_map[cap])

        frontmatter = {
            "name": agent["name"],
            "description": agent["description"],
            "model": model,
            "tools": tools,
        }

        if "delegate" not in agent["capabilities"]:
            frontmatter["disallowedTools"] = disallowed_default

        if agent["skills"]:
            frontmatter["skills"] = agent["skills"]

        if "read" in agent["capabilities"] and "write" not in agent["capabilities"]:
            frontmatter["permissionMode"] = "plan"

        body = agent["body"]
        if agent["returns"] and "write" not in agent["capabilities"]:
            body = (
                "## Return Contract (Read-Only Subagent)\n"
                f"Do NOT attempt to write '{agent['returns']}' directly to disk. Return the complete, formatted "
                "report as text in your final response so the orchestrator can write it.\n\n"
            ) + body

        out_path = out_dir / f"{agent['name']}.md"
        with open(out_path, "w") as f:
            f.write("---\n")
            f.write(f"# GENERATED from {agent['path']} by harness adapter. Do not edit.\n")
            yaml.dump(frontmatter, f, default_flow_style=False, sort_keys=False)
            f.write("---\n\n")
            f.write(body)
            f.write("\n")
        print(f"Hydrated Claude agent: {out_path}")


def hydrate_antigravity(agents, map_data, provider="native"):
    harnesses = map_data.get("harnesses", map_data)
    agy_cfg = harnesses.get("antigravity", {})
    out_dir_md = Path(".agents/agents")
    out_dir_json = Path(".agents")
    out_dir_md.mkdir(parents=True, exist_ok=True)
    out_dir_json.mkdir(parents=True, exist_ok=True)
    drop_symlinks(out_dir_md, "*.md")
    # agy CLI settings.json is user-scope only (~/.gemini/antigravity-cli); project scope is hooks.json.
    hooks_src = Path(".agent/hooks/hooks.json")
    validate_json(json.loads(hooks_src.read_text()), "antigravity-hooks.schema.json", str(hooks_src))
    hydrate_skills(Path(".agents/skills"))
    hooks_link = Path(".agents/hooks.json")
    if hooks_link.is_symlink() or hooks_link.exists():
        hooks_link.unlink()
    hooks_link.symlink_to("../.agent/hooks/hooks.json")

    bin_link = Path(".agents/bin")
    if bin_link.is_symlink():
        bin_link.unlink()
    if not bin_link.exists():
        bin_link.symlink_to("../bin")

    cap_map = agy_cfg.get("capabilities", {})
    tier_map = agy_cfg.get("tiers", {})
    auto_approve_caps = agy_cfg.get("auto_approve_capabilities", ["read", "search"])

    # Prune stale output files
    expected_json = {f"{agent['name']}.json" for agent in agents}
    ignored_json = {
        "manifest.json",
        "mcp_config.json",
        "settings.json",
        "skills.json",
        "plugins.json",
        "hooks.json",
    }
    for existing in out_dir_json.glob("*.json"):
        if existing.name in ignored_json:
            continue
        if existing.name not in expected_json:
            print(f"Pruning stale Antigravity JSON artifact: {existing}")
            existing.unlink()

    expected_md = {f"{agent['name']}.md" for agent in agents}
    for existing in out_dir_md.glob("*.md"):
        if existing.name not in expected_md:
            print(f"Pruning stale Antigravity MD artifact: {existing}")
            existing.unlink()

    for agent in agents:
        tier = agent["tier"]
        model = tier_map.get(tier, "flash")

        tools = []
        auto_approve = []
        for cap in agent["capabilities"]:
            if cap in cap_map:
                mapped_tools = cap_map[cap]
                tools.extend(mapped_tools)
                if cap in auto_approve_caps:
                    auto_approve.extend(mapped_tools)

        json_spec = {
            "name": agent["name"],
            "description": agent["description"],
            "model": model,
            "subagent": True,
            "commandExecutionPolicy": "sandbox",
            "tools": tools,
            "auto_approve": auto_approve,
        }

        json_out_path = out_dir_json / f"{agent['name']}.json"
        with open(json_out_path, "w") as f:
            json.dump(json_spec, f, indent=2)
            f.write("\n")

        # Markdown representation with parity on commandExecutionPolicy and auto_approve
        frontmatter = {
            "name": agent["name"],
            "description": agent["description"],
            "model": model,
            "mainAgent": True,
            "subagent": True,
            "commandExecutionPolicy": "sandbox",
            "tools": tools,
            "auto_approve": auto_approve,
            "skills": [f"skills/{s}" if not s.startswith("skills/") else s for s in agent["skills"]],
        }
        body = agent["body"]
        if agent["returns"] and "write" not in agent["capabilities"]:
            body = (
                "## Return Contract (Read-Only Subagent)\n"
                f"Do NOT attempt to write '{agent['returns']}' directly to disk. Return the complete, formatted "
                "report as text in your final response so the orchestrator can write it.\n\n"
            ) + body
        if not body.lstrip().startswith("# Agent System Instructions"):
            body = "# Agent System Instructions\n\n" + body

        md_out_path = out_dir_md / f"{agent['name']}.md"
        with open(md_out_path, "w") as f:
            f.write("---\n")
            f.write(f"# GENERATED from {agent['path']} by harness adapter. Do not edit.\n")
            yaml.dump(frontmatter, f, default_flow_style=False, sort_keys=False)
            f.write("---\n\n")
            f.write(body)
            f.write("\n")

        print(f"Hydrated Antigravity agent: {json_out_path}")


def hydrate_codex(agents, map_data, provider="native"):
    harnesses = map_data.get("harnesses", map_data)
    providers = map_data.get("providers", {})
    codex_cfg = harnesses.get("codex", {})
    out_dir = Path(".codex/agents")
    out_dir.mkdir(parents=True, exist_ok=True)
    tier_map = codex_cfg.get("tiers", {})

    provider_cfg = providers.get(provider, {})
    provider_tiers = provider_cfg.get("tiers", {})

    # Prune stale output files
    expected_toml = {f"{agent['name']}.toml" for agent in agents}
    for existing in out_dir.glob("*.toml"):
        if existing.name not in expected_toml:
            print(f"Pruning stale Codex artifact: {existing}")
            existing.unlink()

    for agent in agents:
        tier = agent["tier"]
        if provider != "native" and tier in provider_tiers:
            model = provider_tiers[tier]
        else:
            model = tier_map.get(tier, "gpt-6-luna")

        if "write" in agent["capabilities"] or "shell" in agent["capabilities"]:
            sandbox_mode = "workspace-write"
        else:
            sandbox_mode = "read-only"

        name_snake = agent["name"].replace("-", "_")

        instructions = []
        if agent["skills"]:
            skills_str = ", ".join(agent["skills"])
            instructions.append(f"Start by reading the following skills: {skills_str}.\n")

        if "web" not in agent["capabilities"]:
            instructions.append("ADVISORY (not enforced by Codex): do not use web search.\n")

        if "delegate" not in agent["capabilities"]:
            instructions.append("ADVISORY (not enforced by Codex): do not delegate or spawn subagents.\n")

        if agent["returns"] and "write" not in agent["capabilities"]:
            instructions.append(
                f"ADVISORY: You are in read-only sandbox mode. Hand back the '{agent['returns']}' content "
                "in your response rather than attempting to write the file directly.\n"
            )

        instructions.append(agent["body"])
        dev_instructions_str = "\n".join(instructions)
        escaped_instructions = dev_instructions_str.replace('"""', '\\"\\"\\"')

        out_path = out_dir / f"{agent['name']}.toml"
        with open(out_path, "w") as f:
            f.write(f"# GENERATED from {agent['path']} by harness adapter. Do not edit.\n")
            f.write(f'name = "{name_snake}"\n')
            f.write(f'description = "{agent["description"]}"\n')
            f.write(f'model = "{model}"\n')
            if provider != "native":
                f.write(f'model_provider = "{provider}"\n')
            f.write(f'sandbox_mode = "{sandbox_mode}"\n')
            f.write('developer_instructions = """\n')
            f.write(escaped_instructions)
            f.write('\n"""\n')
        print(f"Hydrated Codex agent: {out_path}")


# --- Model discovery (hydrate.sh models [--write]) ---------------------------
# Compares map.yaml tier models with what each installed harness reports, and
# optionally rewrites stale tier values using tier_rules (regex, highest version).


def _run(cmd, timeout=40):
    import subprocess

    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, f"{cmd[0]}: {e}"
    if res.returncode != 0:
        return None, f"{' '.join(cmd)} exited {res.returncode}: {res.stderr.strip()[:120]}"
    return res.stdout, None


def parse_agy_models(text):
    """`agy models` prints `<id>\\t<display name>` lines plus a status line."""
    return [ln.split("\t", 1)[0].strip() for ln in text.splitlines() if "\t" in ln]


def parse_codex_models(text):
    """`codex debug models` prints the catalog as JSON; only visibility=list is user-selectable."""
    return [m["slug"] for m in json.loads(text).get("models", []) if m.get("visibility") == "list"]


def parse_claude_lines(payload):
    """Active model `line` values (sonnet, opus, ...) from GET /v1/models."""
    return {m["line"] for m in payload.get("data", []) if m.get("lifecycle") == "active" and m.get("line")}


def fetch_models(harness):
    """Return (available, error). available: list of ids, or set of lines for claude."""
    if harness == "antigravity":
        out, err = _run(["agy", "models"])
        return (parse_agy_models(out), None) if out is not None else (None, err)
    if harness == "codex":
        out, err = _run(["codex", "debug", "models"])
        if out is None:
            return None, err
        try:
            return parse_codex_models(out), None
        except (ValueError, KeyError) as e:
            return None, f"codex debug models: unparseable ({e})"
    if harness == "claude":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            return None, "ANTHROPIC_API_KEY not set (Claude Code has no offline model list; source it via gopass)"
        import urllib.request

        req = urllib.request.Request(
            "https://api.anthropic.com/v1/models?limit=1000",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return parse_claude_lines(json.loads(r.read())), None
        except Exception as e:  # network/auth failures are reported, never fatal
            return None, f"models API: {e}"
    return None, f"unknown harness {harness}"


def pick_best(candidates, pattern):
    """Highest-version id matching pattern; version = first dotted number in the id."""
    rx = re.compile(pattern)

    def ver(slug):
        m = re.search(r"\d+(?:\.\d+)*", slug)
        return tuple(int(x) for x in m.group(0).split(".")) if m else ()

    matches = [c for c in candidates if rx.search(c)]
    return max(matches, key=lambda c: (ver(c), c)) if matches else None


def rewrite_tier(map_text, harness, tier, new_value):
    """Edit only the `<tier>:` line inside harnesses.<harness>.tiers; keeps comments and layout."""
    lines = map_text.split("\n")
    start = next((i for i, ln in enumerate(lines) if ln == f"  {harness}:"), None)
    if start is None:
        raise KeyError(harness)
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^\S|^  \S", lines[i])), len(lines))
    in_tiers = False
    for i in range(start + 1, end):
        if lines[i].strip() == "tiers:":
            in_tiers = True
            continue
        if in_tiers:
            m = re.match(rf"^(\s+{re.escape(tier)}:\s*)\S+(.*)$", lines[i])
            if m:
                lines[i] = f"{m.group(1)}{new_value}{m.group(2)}"
                return "\n".join(lines)
            if not lines[i].startswith("      "):
                break
    raise KeyError(f"{harness}.tiers.{tier}")


def check_models(map_data, write=False):
    harnesses = map_data.get("harnesses", map_data)
    stale, rewrites = 0, []
    for harness in ("claude", "antigravity", "codex"):
        cfg = harnesses.get(harness, {})
        tiers = cfg.get("tiers", {})
        rules = cfg.get("tier_rules", {})
        available, err = fetch_models(harness)
        if available is None:
            print(f"[{harness}] UNVERIFIED: {err}")
            continue
        for tier, current in tiers.items():
            if harness == "claude":
                ok = current in available
                best = None
            else:
                ok = current in available
                best = pick_best(available, rules[tier]) if tier in rules else None
            if ok:
                print(f"[{harness}] {tier}: {current} OK")
                continue
            stale += 1
            hint = f"; rule picks {best}" if best else "; no matching model"
            print(f"[{harness}] {tier}: {current} NOT AVAILABLE{hint}")
            if best:
                rewrites.append((harness, tier, best))
    if write and rewrites:
        text = MAP_FILE.read_text()
        for harness, tier, best in rewrites:
            text = rewrite_tier(text, harness, tier, best)
            print(f"Rewrote {harness}.tiers.{tier} -> {best}")
        MAP_FILE.write_text(text)
        stale -= len(rewrites)
    return stale


GLOBAL_PROMPT_SRC = Path(".agent/global_prompt.md")
GLOBAL_PROMPT_MARK = "<!-- GENERATED FROM .agent/global_prompt.md"
GLOBAL_PROMPT_BANNER = (
    f"{GLOBAL_PROMPT_MARK} — edit .agent/global_prompt.md and run scripts/hydrate.sh global-prompt -->"
)


def global_prompt_targets(home=None):
    """Per-harness user-level prompt files; resolved at call time so tests can point HOME elsewhere."""
    home = Path(home) if home is not None else Path.home()
    return [
        home / ".claude" / "CLAUDE.md",
        home / ".gemini" / "GEMINI.md",
        home / ".pi" / "agent" / "AGENTS.md",
    ]


def render_global_prompt(src=GLOBAL_PROMPT_SRC):
    if not src.exists():
        print(f"Error: Missing canonical global prompt '{src}'", file=sys.stderr)
        sys.exit(1)
    return f"{GLOBAL_PROMPT_BANNER}\n\n{src.read_text(encoding='utf-8').lstrip()}"


def _exclusive_backup(dest, text):
    """Write text to a new dest.bak-<stamp>[-n]; never through an existing file or symlink."""
    stamp = time.strftime("%Y%m%dT%H%M%S")
    flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0)
    for n in range(1000):
        backup = dest.with_name(f"{dest.name}.bak-{stamp}" + (f"-{n}" if n else ""))
        try:
            fd = os.open(backup, flags, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        return backup
    print(f"Error: could not create a backup name for {dest}", file=sys.stderr)
    sys.exit(1)


def hydrate_global_prompt(dry_run=False, check=False, targets=None, src=GLOBAL_PROMPT_SRC):
    """Project the canonical global prompt into each harness's home dir.

    These are writes outside the repo, so: never part of `all`, idempotent,
    atomic, and an unmanaged file (no banner) is always backed up under a fresh
    timestamped name first, so no hand-written prompt is lost on any run.
    Returns the number of targets that differ from the canonical render.
    """
    rendered = render_global_prompt(src)
    drift = 0
    for dest in targets if targets is not None else global_prompt_targets():
        current = None
        if dest.exists() and not dest.is_symlink():
            current = dest.read_text(encoding="utf-8", errors="replace")
        if current == rendered:
            print(f"Unchanged global prompt: {dest}")
            continue
        drift += 1
        if check:
            print(f"Drift: {dest} differs from {src}", file=sys.stderr)
            continue
        if dry_run:
            print(f"[dry-run] would write {dest} ({len(rendered)} bytes)")
            sys.stdout.writelines(difflib.unified_diff(
                (current or "").splitlines(keepends=True), rendered.splitlines(keepends=True),
                fromfile=str(dest), tofile=f"{src} (rendered)"))
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.is_symlink():
            # Content lives at the link target, which is left untouched.
            print(f"Replacing symlink {dest} -> {os.readlink(dest)}")
            dest.unlink()
        elif current is not None and not current.startswith(GLOBAL_PROMPT_MARK):
            backup = _exclusive_backup(dest, current)
            print(f"Backed up unmanaged {dest} -> {backup}")
        # mkstemp creates a fresh name with O_EXCL, so a planted symlink cannot catch the write.
        fd, tmp = tempfile.mkstemp(dir=dest.parent, prefix=f".{dest.name}.", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(rendered)
            os.replace(tmp, dest)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        print(f"Hydrated global prompt -> {dest}")
    return drift


def main():
    target = "all"
    provider = "native"

    for arg in sys.argv[1:]:
        if arg.startswith("--provider="):
            provider = arg.split("=", 1)[1]
        elif not arg.startswith("--"):
            target = arg

    if target == "models":
        sys.exit(1 if check_models(load_map(), write="--write" in sys.argv) else 0)

    if target == "global-prompt":
        # Writes into every harness's home config: preview by default, change only on --write.
        check = "--check" in sys.argv
        write = "--write" in sys.argv and not check
        drift = hydrate_global_prompt(dry_run=not write and not check, check=check)
        if drift and not write and not check:
            print("Preview only; re-run with --write to apply.")
        sys.exit(1 if check and drift else 0)

    valid_targets = ["claude", "antigravity", "codex", "pi", "all"]
    if target not in valid_targets:
        print(
            "Usage: python3 scripts/hydrate.py "
            "[claude | antigravity | codex | pi | all | models [--write] | global-prompt [--write|--check]]"
            " [--provider=native|openrouter]",
            file=sys.stderr,
        )
        sys.exit(1)

    map_data = load_map()
    validate_contracts()
    yaml_files = sorted(CANONICAL_DIR.glob("*.yaml"))
    if not yaml_files:
        print(f"Error: No agent definition files found in '{CANONICAL_DIR}'", file=sys.stderr)
        sys.exit(1)

    agents = [parse_agent_file(f, map_data) for f in yaml_files]

    if target in ["claude", "all"]:
        hydrate_claude(agents, map_data, provider=provider)
    if target in ["antigravity", "all"]:
        hydrate_antigravity(agents, map_data, provider=provider)
    if target in ["codex", "all"]:
        hydrate_codex(agents, map_data, provider=provider)
    if target in ["pi", "all"]:
        hydrate_pi()


if __name__ == "__main__":
    main()
