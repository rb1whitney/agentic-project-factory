#!/usr/bin/env python3
"""Put every known connection into one list, whichever scanner found it, and answer questions from it.

  connections.py WIKI_DIR                 write connections.jsonl and connections.md
  connections.py WIKI_DIR --uses NAME     what does NAME connect to?
  connections.py WIKI_DIR --used-by NAME  what connects to NAME?

Each row keeps how it is known, strongest first: seen in traffic, configured and read by the code, worked out from
deployment files, configured only, inferred from code.
"""

import argparse
import json
from pathlib import Path

BASIS = ["seen in traffic", "configured and used in code", "deployment files", "configured only", "inferred from code"]


def load(path):
    return json.loads(path.read_text()) if path.exists() else None


def collect(wiki):
    rows = []

    def add(system, commit, a, b, basis, evidence, environment=""):
        rows.append({"system": system, "from": a, "to": b, "environment": environment, "basis": basis,
                     "evidence": evidence, "commit": commit})

    for folder in sorted(p for p in wiki.iterdir() if p.is_dir()):
        name = folder.name
        if data := load(folder / "environments.json"):
            commit = data.get("commits", {}).get(data.get("source_repo"), "")
            for row in data["deployments"]:
                for use in row["uses"]:
                    if use["kind"] not in ("memory", "broken"):
                        add(name, commit, data["app"], use["provider"], "deployment files", use["where"],
                            f"{row['route']} {row['environment']}")
        if data := load(folder / "service-map.json"):
            for c in data["connections"]:
                basis = "configured and used in code" if c["used"] else "configured only"
                add(name, data["commit"], c["from"], c["to"], basis, c["used"] or c["configured"])
        if data := load(folder / "inferred.json"):
            for c in data["connections"]:
                add(name, data["commit"], c["from"], c["to"], "inferred from code", ", ".join(c["evidence"].values()))
        if data := load(folder / "observed.json"):
            for a, b, *_ in data:
                add(name, "", a, b, "seen in traffic", "observed.json")
    return sorted(rows, key=lambda r: (r["system"], r["from"], r["to"], r["environment"], BASIS.index(r["basis"])))


def page(rows):
    out = ["# Connections", "", "Every connection any scanner found, and how it is known. Written by "
           "`connections.py`; no AI.", "", "| System | From | To | Where | How it is known | Evidence |",
           "|---|---|---|---|---|---|"]
    merged = {}
    for r in rows:
        merged.setdefault((r["system"], r["from"], r["to"]), []).append(r)
    for (system, a, b), same in merged.items():
        places = ", ".join(dict.fromkeys(r["environment"] for r in same if r["environment"]))
        known = ", ".join(sorted({r["basis"] for r in same}, key=BASIS.index))
        evidence = min(same, key=lambda r: BASIS.index(r["basis"]) or len(BASIS))["evidence"]
        out.append(f"| {system} | {a} | {b} | {places or 'all'} | {known} | `{evidence}` |")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wiki", type=Path)
    ap.add_argument("--uses")
    ap.add_argument("--used-by")
    a = ap.parse_args()
    rows = collect(a.wiki)
    if a.uses or a.used_by:
        rows = [r for r in rows if (not a.uses or r["from"].lower() == a.uses.lower())
                and (not a.used_by or a.used_by.lower() in r["to"].lower())]
        print(page(rows) if rows else "No known connection. That means none was found, not that none exists.")
        return
    (a.wiki / "connections.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    (a.wiki / "connections.md").write_text(page(rows))
    print(f"{len(rows)} connections -> {a.wiki / 'connections.md'}")


if __name__ == "__main__":
    main()
