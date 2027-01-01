#!/usr/bin/env python3
"""Show what a pull request changes about the architecture, and draft the decision record for it. Calls no model.

  review.py REPO BASE..HEAD [-f compose.yaml ...] [--record DIR] [--fail]

Reads both commits, never the working copy. -f gives the Compose files, so connections between services are compared
too; without them, services are found by their build files. --record writes the draft as the next numbered file in DIR.
It only warns, unless --fail is given: then a new way to lose money, orders or data exits 1.
"""

import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

import decisions
import risks
import snapshot
import svcmap

ASK = "Reason not recorded. Author: replace this line with why, and name one option you turned down."


def picture(repo, compose):
    """Everything about one commit that a reviewer would call architecture."""
    connections, services = {}, None
    if compose:
        present = [f for f in compose if (repo / f).exists()]
        svc = svcmap.services(repo, present, svcmap.settings(repo) if (repo / ".env").exists() else {})
        edges, _ = svcmap.connections(svc, svcmap.sources(repo))
        connections = {(c["from"], c["to"]): c["used"] for c in edges if c["used"]}
        services = {n: e["src"] for n, e in svc.items() if e["src"]}
    files = subprocess.run(
        ["git", "-C", repo, "ls-files", "-z"], check=True, capture_output=True, text=True
    ).stdout.split("\0")
    services = services or risks.find_services(files)
    found, _, _ = risks.scan(repo, services)
    tables = {}
    for name, folder in services.items():
        mine = [f for f in files if folder in ("", ".") or f.startswith(folder.rstrip("/") + "/")]
        mine = [f for f in mine if (repo / f).is_file()]
        tables[name] = decisions.tables(lambda f: (repo / f).read_text(errors="ignore"), mine)
    return {
        "services": services,
        "connections": connections,
        "risks": found,
        "tables": tables,
        "calls": risks.outside(repo, services),
    }


def shared(p):
    """{(service, service, table): where}. With a map, only services that use one database can share a table."""
    out, names = {}, sorted(p["tables"])
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            stores = [{t for f, t in p["connections"] if f == n} for n in (a, b)]
            if p["connections"] and not stores[0] & stores[1]:
                continue
            for t in decisions.shared_tables(p["tables"][a], p["tables"][b]):
                out[(a, b, t)] = next(at for n in (b, a) for x, at in p["tables"][n].items() if decisions.same(x, t))
    return out


def differences(old, new):
    """[{kind, text, cost, at, serious, why}], most serious first, and what got better."""
    out, better = [], []

    def add(kind, text, cost, at, serious=False, why=None):
        out.append({"kind": kind, "text": text, "cost": cost, "at": at, "serious": serious, "why": why})

    def lost(p):
        return {(r["rule"], r["service"], r["what"]): r for r in p["risks"] if r["rule"] != "no-time-limit"}

    def open_ended(p):
        return {(r["service"], c): r for r in p["risks"] if r["rule"] == "no-time-limit" for c in r["calls"]}

    before, after = lost(old), lost(new)
    for key in [k for k in after if k not in before]:
        r = after[key]
        add(
            risks.TITLES[r["rule"]],
            f"**{r['service']}**: {r['what']}",
            decisions.COSTS[r["rule"]],
            r["at"][0],
            True,
            r["why"],
        )
    better += [f"**{k[1]}**: no longer a risk: {risks.TITLES[k[0]].lower()}" for k in before if k not in after]
    for (a, b, t), at in shared(new).items():
        if (a, b, t) not in shared(old):
            add(
                "Shared table",
                f"**{a}** and **{b}** now both use table `{t}`",
                "A change to the table can break both",
                at,
            )
    for (a, b), at in new["connections"].items():
        if (a, b) not in old["connections"]:
            add("New dependency", f"**{a}** now uses **{b}**", f"{a} may fail when {b} does", at)
    better += [f"**{a}** no longer uses **{b}**" for a, b in old["connections"] if (a, b) not in new["connections"]]
    was, now = open_ended(old), open_ended(new)
    for (service, call), r in now.items():
        if (service, call) in was:
            continue
        known = call in old["calls"].get(service, {})
        text = (
            f'**{service}**: the time limit on "{risks.phrase(call)}" was removed'
            if known
            else (f'**{service}**: new call "{risks.phrase(call)}" has no time limit')
        )
        add("No time limit", text, decisions.COSTS["no-time-limit"], r["calls"][call])
    better += [
        f'**{s}**: "{risks.phrase(c)}" now has a time limit'
        for s, c in was
        if (s, c) not in now and c in new["calls"].get(s, {})
    ]
    return sorted(out, key=lambda c: not c["serious"]), better


def report(changes, better):
    L = ["## Architecture changes", ""]
    if not changes and not better:
        return "\n".join([*L, "None found by these rules.", ""])
    if changes:
        L += ["| | What changed | What it costs | Where |", "| --- | --- | --- | --- |"]
        L += [f"| {c['kind']} | {c['text']} | {c['cost']} | `{c['at']}` |" for c in changes] + [""]
    if better:
        L += ["**Better than before**", "", *(f"- {b}" for b in better), ""]
    return "\n".join(L)


def record(changes, better, subjects, commit, today):
    """A decision record in the usual shape: what was decided, what it costs, and why."""
    first = re.sub(r"\*\*|`", "", changes[0]["text"]) if changes else ""
    title = first if len(first) < 90 else f"{changes[0]['kind']} in {first.split(':')[0]}"
    L = [f"# {title[0].upper() + title[1:]}", "", f"Status: proposed. Drafted {today} from commit `{commit[:10]}`.", ""]
    L += ["## Why", ""]
    reasons = list(dict.fromkeys((c["why"]["text"], c["why"]["at"]) for c in changes if c["why"]))
    L += [f"> {text}\n\nFrom a comment in `{at}`." for text, at in reasons] or [ASK]
    L += ["", "## What was decided", "", *(f"- {c['text']} (`{c['at']}`)" for c in changes)]
    L += ["", "## What it costs", "", *(f"- {c}" for c in dict.fromkeys(c["cost"] for c in changes))]
    L += ["", "## What got better", "", *(f"- {b}" for b in better)] if better else []
    L += ["", "## What the commits say", "", *(f"- {s}" for s in subjects[:10]), ""]
    return title, "\n".join(L)


def save(folder, title, text):
    """Records are numbered and never overwritten: a change of mind is a new record."""
    folder.mkdir(parents=True, exist_ok=True)
    used = [int(m[1]) for f in folder.iterdir() if (m := re.match(r"(\d{4})-", f.name))]
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].strip("-")
    path = folder / f"{max(used, default=0) + 1:04d}-{slug}.md"
    with path.open("x") as f:
        f.write(text)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("range")
    ap.add_argument("-f", dest="files", action="append", default=[])
    ap.add_argument("--record", type=Path)
    ap.add_argument("--fail", action="store_true")
    a = ap.parse_args()
    base, dots, head = a.range.partition("..")
    if not (base and dots and head) or head.startswith("."):
        sys.exit("stopped: give the commits as BASE..HEAD")
    repo = a.repo.resolve()
    base = snapshot.git(repo, "merge-base", base, head)  # what main gained meanwhile is not this pull request's doing
    sides = []
    for ref in (base, head):
        with snapshot.many(repo.parent, {repo.name: ref}) as (copy, commits):
            sides.append((picture(copy / repo.name, a.files), commits[repo.name]))
    changes, better = differences(sides[0][0], sides[1][0])
    print(report(changes, better))
    if changes:
        subjects = snapshot.git(repo, "log", "--no-merges", "--format=%s", f"{base}..{head}").splitlines()
        title, text = record(changes, better, subjects, sides[1][1], datetime.date.today().isoformat())
        if a.record:
            print(f"Draft decision record: {save(a.record, title, text)}")
        else:
            print("<details><summary>Draft decision record</summary>\n\n" + text + "\n</details>")
    return int(a.fail and any(c["serious"] for c in changes))


if __name__ == "__main__":
    sys.exit(main())
