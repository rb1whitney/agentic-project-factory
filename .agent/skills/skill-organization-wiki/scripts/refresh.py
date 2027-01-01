#!/usr/bin/env python3
"""Rebuild the whole wiki from one list of systems. Reads commits, not working copies, and calls no model.

  refresh.py [WIKI_DIR/wiki.yaml] [--only NAME]     (default: docs/organization-wiki/wiki.yaml)

See examples/wiki.yaml for the list. Answers and notes that people wrote are kept. If one system fails, the rest are
still built and the exit code is 1.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import discover
import freshness
import snapshot
import yaml

HERE = Path(__file__).resolve().parent


def step(script, *args):
    done = subprocess.run([sys.executable, "-B", str(HERE / script), *map(str, args)], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"{script}: {(done.stderr or done.stdout).strip()[-600:]}")
    print("  " + done.stdout.strip().replace("\n", "\n  "))


def current(system, out, root, commit, prepare=None):
    """Mark the pages with how far the code has moved on, and which risks a scan of the newest code adds or drops."""
    found = freshness.look(root / system["repo"], commit)
    if found["behind"]:
        was = json.loads((out / "what-could-go-wrong.json").read_text())["risks"]
        try:
            newest = snapshot.many(root, {system["repo"]: found["newest"]})
            with newest as (copy, _), tempfile.TemporaryDirectory() as tmp:
                if prepare:
                    prepare(copy / system["repo"], tmp)
                step("risks.py", copy / system["repo"], tmp)
                now = json.loads((Path(tmp) / "what-could-go-wrong.json").read_text())["risks"]
        except (RuntimeError, SystemExit) as error:  # a moved Compose file must not stop the pages for this version
            now = None
            print(f"  the newest code could not be scanned: {error}")
        found |= freshness.changed(was, now)
    freshness.write(out, found)
    print(f"  {freshness.say(found)}")


def app(system, folder, out, root):
    """One application: its brief, its environments, and how it can be deployed."""
    repo, refs = system["repo"], {system["repo"]: system.get("ref", "HEAD"), **system.get("platform", {})}
    spec_file = out / "deployments.yaml"
    with snapshot.many(root, refs) as (copy, commits):
        found = discover.discover(copy, repo, [r for r in refs if r != repo])
        scan = copy / "scan.json"
        step("scan.py", copy / repo, scan)
        docs = [x for d in system.get("docs", []) for x in ("--docs", d)]
        step("risks.py", copy / repo, out)
        step("orgwiki.py", "build", copy / repo, "--scan", scan, "--out", folder, "--name", system["name"], *docs)
    current(system, out, root, commits[system["repo"]])
    # People own this file once it exists, so a new route is reported and never added behind their back
    if not spec_file.exists():
        spec_file.write_text("# Found by discover.py. Correct it by hand if needed; it is never overwritten.\n"
                             + yaml.safe_dump(found, sort_keys=False))
    spec = yaml.safe_load(spec_file.read_text())
    for kind, where in sorted({(r["kind"], r["repo"]) for r in found["routes"]}
                              - {(r["kind"], r["repo"]) for r in spec["routes"]}):
        print(f"  NEW, not in {spec_file.name}: {kind} files in {where}")
    for question in spec.get("check_by_hand", []):
        print(f"  CHECK BY HAND: {question}")
    step("deploy.py", spec_file, out, *(x for r, ref in refs.items() for x in ("--ref", f"{r}={ref}")))


def shop(system, out, root):
    """A system of services described by Compose files."""
    notes = ["--notes", root / system["notes"]] if "notes" in system else []

    def draw(repo, to, *more):
        step("svcmap.py", repo, to, *(x for f in system["compose"] for x in ("-f", f)), *more)

    with snapshot.many(root, {system["repo"]: system.get("ref", "HEAD")}) as (copy, commits):
        repo = copy / system["repo"]
        draw(repo, out, *notes)
        step("infer.py", repo, out)
        step("risks.py", repo, out)
        if "journeys" in system:
            only = [x for s in system.get("only", []) for x in ("--only", s)]
            step("wiki.py", repo, out, "--journeys", root / system["journeys"], *only)
        # Notes point at lines of this version, so the scan of newer code goes without them
        current(system, out, root, commits[system["repo"]], draw)
        step("showcase.py", out, "--repo", repo)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("manifest", type=Path, nargs="?", default=Path("docs/organization-wiki/wiki.yaml"))
    ap.add_argument("--only")
    a = ap.parse_args()
    if not a.manifest.exists():
        sys.exit(f"stopped: {a.manifest} not found. Copy examples/wiki.yaml there and list your systems.")
    root, folder, failed = Path.cwd(), a.manifest.resolve().parent, []
    systems = [s for s in yaml.safe_load(a.manifest.read_text())["systems"] if a.only in (None, s["name"])]
    if not systems:
        sys.exit(f"stopped: no system called {a.only} in {a.manifest}")
    # Risk pages list weaknesses, so nothing generated is committed unless someone decides it should be
    if not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n!.gitignore\n")
    for system in systems:
        print(system["name"])
        out = folder / system["name"]
        out.mkdir(exist_ok=True)
        try:
            shop(system, out, root) if "compose" in system else app(system, folder, out, root)
        except (RuntimeError, SystemExit, KeyError) as error:
            failed.append(system["name"])
            print(f"  FAILED, so some of its pages may be older than others: {error}")
    step("connections.py", folder)
    if failed:
        sys.exit(f"{len(failed)} of {len(systems)} failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
