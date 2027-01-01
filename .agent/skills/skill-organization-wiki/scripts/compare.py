#!/usr/bin/env python3
"""Show what a pull request changes about what an app connects to, in every environment. Reads commits only.

  compare.py DEPLOYMENTS.yaml --change REPO=BASE..HEAD [--change ...] [--ref REPO=REF] [--fail]

Give --change once per repository the pull request, or a pair of linked ones, touches. Other repositories are read at
their --ref, or at HEAD, on both sides. With --fail it exits 1 if an environment moved to a worse kind of database.
"""

import argparse
import sys
from pathlib import Path

import deploy
import yaml

# Higher is worse. "unknown" sits in the middle: it may be fine, but nobody can tell from the files
WORSE = {"managed": 0, "external": 0, "cluster": 1, "unknown": 2, "broken": 3, "memory": 4}


def pair(text, sep="="):
    left, found, right = text.partition(sep)
    if not (left and found and right):
        raise argparse.ArgumentTypeError(f"expected A{sep}B, got {text!r}")
    return left, right


def change(text):
    repo, both = pair(text)
    return repo, *pair(both, "..")


def keyed(data):
    rows = {}
    for r in data["deployments"]:
        key = (r["route"], r["environment"])
        if key in rows:
            raise SystemExit(f"stopped: two deployments are called {' '.join(key)}; rename one route")
        rows[key] = r
    return rows


def describe(use):
    return use["provider"] if use else "nothing"


def differences(old, new):
    """{moved, added, removed, warnings, fixed, libraries}; moved rows say whether the change is for the worse."""
    before, after = keyed(old), keyed(new)
    out = {"moved": [], "warnings": [], "fixed": []}
    out |= {"added": [k for k in after if k not in before], "removed": [k for k in before if k not in after]}
    for key in [k for k in after if k in before]:
        was, now = ({(u["setting"], u["where"] if u["kind"] == "topic" else ""): u for u in side[key]["uses"]}
                    for side in (before, after))
        for name in sorted({*was, *now}):
            a, b = was.get(name), now.get(name)
            if describe(a) != describe(b):
                worse = bool(a and b) and WORSE.get(b["kind"], 0) > WORSE.get(a["kind"], 0)
                out["moved"].append({"where": " ".join(key), "setting": name[0], "from": describe(a), "to": describe(b),
                                     "evidence": after[key]["chosen_by"], "worse": worse})
        out["warnings"] += [(key, w) for w in after[key]["warnings"] if w not in before[key]["warnings"]]
        out["fixed"] += [(key, w) for w in before[key]["warnings"] if w not in after[key]["warnings"]]
    out["worse_added"] = [k for k in out["added"]
                          if (d := deploy.database(after[k])) and WORSE.get(d["kind"], 0) >= WORSE["broken"]]
    libs = [{(x["kind"], x["name"]) for x in side["libraries"]} for side in (old, new)]
    out["libraries"] = [f"added {n} ({k})" for k, n in sorted(libs[1] - libs[0])]
    out["libraries"] += [f"removed {n} ({k})" for k, n in sorted(libs[0] - libs[1])]
    return out


def report(app, d):
    out = [f"## What this changes for {app}", ""]
    if not any(d.values()):
        return "\n".join([*out, "Nothing: it connects to the same things in every environment.", ""])
    if d["moved"]:
        out += ["| Environment | Setting | Before | After | Chosen by |", "|---|---|---|---|---|"]
        out += [f"| {m['where']} | {m['setting']} | {m['from']} | {'**worse:** ' if m['worse'] else ''}{m['to']} | "
                f"`{m['evidence']}` |" for m in d["moved"]] + [""]
    for title, key in (("New environments", "added"), ("Environments removed", "removed")):
        if d[key]:
            out += [f"**{title}:** {', '.join(' '.join(k) for k in d[key])}", ""]
    if d["worse_added"]:
        out += [f"**No lasting database in new environments:** {', '.join(' '.join(k) for k in d['worse_added'])}", ""]
    if d["libraries"]:
        out += [f"**Build:** {', '.join(d['libraries'])}", ""]
    for title, key in (("New warnings", "warnings"), ("Warnings fixed", "fixed")):
        if d[key]:
            out += [f"**{title}**", "", *(f"- {' '.join(k)}: {w}" for k, w in d[key]), ""]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deployments", type=Path)
    ap.add_argument("--change", type=change, action="append", required=True)
    ap.add_argument("--ref", type=pair, action="append", default=[])
    ap.add_argument("--fail", action="store_true")
    a = ap.parse_args()
    spec = yaml.safe_load(a.deployments.read_text())
    strangers = {c[0] for c in a.change} - deploy.repos(spec)
    if strangers:
        sys.exit(f"stopped: {a.deployments} does not use {', '.join(sorted(strangers))}")
    refs = dict(a.ref)
    old = deploy.read_commits(spec, Path.cwd(), {**refs, **{r: base for r, base, _ in a.change}})
    new = deploy.read_commits(spec, Path.cwd(), {**refs, **{r: head for r, _, head in a.change}})
    d = differences(old, new)
    print(report(spec["app"], d))
    return int(a.fail and (any(m["worse"] for m in d["moved"]) or bool(d["worse_added"])))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except deploy.Unsupported as error:
        sys.exit(f"stopped: {error}")
