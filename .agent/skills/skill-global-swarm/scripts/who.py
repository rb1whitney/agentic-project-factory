"""Who could work on a topic: the harnesses on this machine, their newest models, and a few ways to start."""

import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

KINDS = ("claude", "agy", "pi")
SECONDS = 20
CLAUDE = "haiku (small), sonnet (medium), opus (large)"  # Claude Code has no command that lists models
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")
EFFORT_RE = re.compile(rf"-({'|'.join(EFFORTS)})$")
ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
MODEL_RE = re.compile(r"[A-Za-z0-9][\w./:@+-]*")


def parse(kind, text):
    """Model ids from `agy models` (id, gap, name) or `pi --list-models` (a table: provider, model, ...)."""
    lines = ANSI_RE.sub("", text).replace("\r", "\n").splitlines()
    if kind == "agy":
        rows = (re.split(r"\t|\s{2,}", line.strip()) for line in lines)
        ids = [r[0] for r in rows if len(r) > 1 and re.search(r"[-.]", r[0])]
    else:
        rows = [line.split() for line in lines]
        head = next((i for i, r in enumerate(rows) if r[:2] == ["provider", "model"]), len(rows))
        ids = [f"{r[0]}/{r[1]}" for r in rows[head + 1:] if len(r) > 2]
    return list(dict.fromkeys(i for i in ids if MODEL_RE.fullmatch(i)))


def models(kind):
    """What the harness itself lists; None when it did not answer in time."""
    if kind == "claude":
        return []
    cmd = ["agy", "models"] if kind == "agy" else ["pi", "--list-models"]
    # An empty folder, so a repository's own extensions have no say in the list.
    with tempfile.TemporaryDirectory(prefix="swarm-who-") as folder:
        try:
            r = subprocess.run(cmd, cwd=folder, capture_output=True, text=True, errors="replace", timeout=SECONDS,
                               stdin=subprocess.DEVNULL, env={**os.environ, "AGENT_COMM_HOOKS": "0"})
        except subprocess.TimeoutExpired:
            return None
        except (OSError, subprocess.SubprocessError):
            return []
    return parse(kind, r.stdout) if r.returncode == 0 else []


def newest(ids):
    """[(name, [efforts])]: the newest of each model line, in the harness's own order."""
    found = {}
    for full in ids:
        effort = EFFORT_RE.search(full)
        name = full[:effort.start()] if effort else full
        version = [int(n) for n in re.findall(r"\d+", name)]
        line = re.sub(r"[-.]{2,}", "-", re.sub(r"\d+", "", name).strip("-."))
        if line not in found or version > found[line][0]:
            found[line] = (version, name, [])
        if effort and found[line][1] == name:
            found[line][2].append(effort.group(1))
    return [(name, sorted(efforts, key=EFFORTS.index)) for _, name, efforts in found.values()]


def shown(ids, most=5):
    if ids is None:
        return ["did not list its models in time; run this again"]
    groups = {}
    for name, efforts in newest(ids):
        provider, _, short = name.rpartition("/")
        groups.setdefault(provider, []).append(
            f"{short}-({'|'.join(efforts)})" if len(efforts) > 1 else "-".join([short, *efforts]))
    out = [(f"{provider}/: " if provider else "") + ", ".join(names[:most])
           + (f", and {len(names) - most} more" if len(names) > most else "") for provider, names in groups.items()]
    return (out[:4] + ([f"and {len(out) - 4} more providers"] if len(out) > 4 else [])) or [
        "its own default (it gave no list)"]


def describe(host, topic):
    have = [k for k in KINDS if shutil.which(k)]
    if not have:
        return ["None of claude, agy or pi is on PATH."]
    host = host if host in have else have[0]
    with ThreadPoolExecutor(len(have)) as pool:
        found = dict(zip(have, pool.map(models, have), strict=True))
    lines = ["You have these harnesses and models (the newest of each):"]
    for kind in have:
        first, *rest = [CLAUDE] if kind == "claude" else shown(found[kind])
        lines += [f"  {kind:<7} {first}", *(f"  {'':<7} {r}" for r in rest)]
    lines += ["Some ways to start:", "  1. no swarm, for a small, clear fix",
              f"  2. only {host}: open more sessions of it and have each join the topic"]
    # Claude members are started by the human inside Claude Code, so there is no command to show for them.
    other = next((k for k in have if k not in (host, "claude")), None)
    if other:
        names = [n if not e else f"{n}-{'medium' if 'medium' in e else e[0]}" for n, e in newest(found[other] or [])]
        pick = next((n for n in names if not re.search(r"claude|opus|sonnet|haiku", n)), names[0] if names else None)
        up = f"bin/swarm up {other} --topic {topic}" + (f" --model {pick}" if pick else "")
        write, read = ("", " --read-only") if other == "agy" else (" --write", "")
        lines += [f"  3. another model writes it: {host} plans and reviews, {other} builds", f"     {up}{write}",
                  f"  4. another model checks it: {host} plans and builds, {other} reviews", f"     {up}{read}"]
    lines += ["Before the first one:",
              "     bin/comm keygen   (once per machine; `up` needs it)",
              f"     bin/comm lead claim --topic {topic} --name {host}"]
    if other == "agy" and not shutil.which("herdr"):
        lines += ["  `up agy` also needs herdr, which is not on PATH."]
    return [*lines, "Pick a number, or say who plans, who builds and who reviews, and with which model."]
