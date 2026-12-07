#!/usr/bin/env python3
"""Local bookkeeping for repo <-> claude.ai artifact sync.

Reads and writes only artifact-manifest.json beside this skill. Never calls the
network: publishing and exporting happen through the claude-artifacts and
Claude Docs MCP tools, then `record` stores the result here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
MANIFEST = SKILL_DIR / "artifact-manifest.json"
REPO_ROOT = SKILL_DIR.parents[2]
STAGING = REPO_ROOT / "agentic-google-staging-area"
MAX_STAGE_BYTES = 10 * 1024 * 1024
BLOCKED_NAMES = re.compile(r"(^\.env|client_secret|credentials|id_rsa|\.pem$|\.key$|\.p12$|\.pfx$|token)", re.I)
SECRET_PATTERNS = {
    "private-key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "aws-access-key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "github-token": re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    "google-api-key": re.compile(r"AIza[0-9A-Za-z_\-]{35}"),
    "assignment": re.compile(r"(?i)(password|passwd|secret|api[_-]?key|token)\s*[:=]\s*['\"]?[^\s'\"]{8,}"),
}


def load() -> dict:
    if not MANIFEST.is_file():
        return {"version": 1, "entries": []}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save(data: dict) -> None:
    MANIFEST.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classify(entry: dict, remote: dict[str, str]) -> str:
    local = sha256(REPO_ROOT / entry["path"])
    if local is None:
        return "missing-local"
    synced = entry.get("last_synced_sha")
    if synced is None:
        return "linked-unverified"
    local_changed = local != synced
    remote_ver = remote.get(entry["slug"])
    remote_changed = remote_ver is not None and remote_ver != entry.get("last_synced_version")
    if local_changed and remote_changed:
        return "conflict"
    if local_changed:
        return "push"
    if remote_changed:
        return "pull"
    return "in-sync"


def parse_remote(pairs: list[str]) -> dict[str, str]:
    out = {}
    for pair in pairs:
        slug, _, ver = pair.partition("=")
        if not ver:
            sys.exit(f"--remote expects slug=version, got: {pair}")
        out[slug] = ver
    return out


def cmd_status(args) -> int:
    remote = parse_remote(args.remote)
    for e in load()["entries"]:
        print(f"{classify(e, remote):18} {e['path']} <-> {e['slug']} ({e.get('type', '?')})")
    return 0


NEXT = {
    "push": "diff local vs artifact, publish via edit_version/publish_version (private), then `record`",
    "pull": "export artifact to markdown (Docs export), diff vs local, write file, then `record`",
    "conflict": "both sides changed: stop, show both diffs, USER picks side (references/conflict-resolution.md)",
    "linked-unverified": "no baseline: read artifact, diff vs local, USER picks side, then `record`",
    "missing-local": "local file gone: pull, or `unlink` if intentional",
    "in-sync": "nothing to do",
}


def cmd_plan(args) -> int:
    remote = parse_remote(args.remote)
    for e in load()["entries"]:
        state = classify(e, remote)
        print(f"{e['path']} | {state} | {NEXT[state]}")
    return 0


def scan_file(f: Path) -> list[str]:
    """Return reasons a file must not be staged; empty list means no known pattern matched."""
    reasons = []
    if BLOCKED_NAMES.search(f.name):
        reasons.append("blocked-name")
    if f.stat().st_size > MAX_STAGE_BYTES:
        reasons.append("too-large")
    else:
        text = f.read_bytes().decode("utf-8", errors="ignore")
        reasons += [name for name, rx in SECRET_PATTERNS.items() if rx.search(text)]
    return reasons


def load_stage() -> dict:
    mf = STAGING / "manifest.json"
    return json.loads(mf.read_text(encoding="utf-8")) if mf.is_file() else {"version": 1, "entries": []}


def save_stage(data: dict) -> None:
    (STAGING / "manifest.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def cmd_stage(args) -> int:
    src = Path(args.src).resolve()
    if not src.is_file():
        sys.exit(f"not a file: {args.src}")
    reasons = scan_file(src)
    if reasons:
        shutil.copy2(src, STAGING / "quarantine" / src.name)
        print(f"FLAG  {src.name} | {', '.join(reasons)} | copied to quarantine/, not staged")
        return 1
    dest = STAGING / "outbound" / src.name
    shutil.copy2(src, dest)
    data = load_stage()
    data["entries"] = [e for e in data["entries"] if e["name"] != src.name]
    origin = str(src.relative_to(REPO_ROOT)) if REPO_ROOT in src.parents else "external"
    data["entries"].append({
        "name": src.name,
        "sha256": sha256(dest),
        "status": "staged",
        "drive_id": None,
        "origin": origin,
    })
    save_stage(data)
    print(f"staged {src.name} sha={sha256(dest)[:12]}")
    return 0


def cmd_push_plan(args) -> int:
    """Print gws upload commands. Never runs them: USER confirms, then the agent runs each."""
    data = load_stage()
    pending = [e for e in data["entries"] if e["status"] == "staged"]
    if not pending:
        print("nothing staged")
        return 0
    for e in pending:
        f = STAGING / "outbound" / e["name"]
        if sha256(f) != e["sha256"]:
            print(f"STALE {e['name']} | changed since staging | re-run stage")
            continue
        meta = {"name": e["name"]}
        if args.folder_id:
            meta["parents"] = [args.folder_id]
        print(f"gws drive files create --json {shlex.quote(json.dumps(meta))} --upload {shlex.quote(str(f))} | bin/rtk")
    print("# after each upload succeeds: sync_artifacts.py mark-pushed --name <name> --drive-id <id>")
    return 0


def cmd_mark_pushed(args) -> int:
    data = load_stage()
    for e in data["entries"]:
        if e["name"] == args.name:
            e["status"], e["drive_id"] = "pushed", args.drive_id
            save_stage(data)
            print(f"pushed {args.name} drive_id={args.drive_id}")
            return 0
    sys.exit(f"not staged: {args.name}")


def cmd_pull_plan(args) -> int:
    """Print the gws download command into inbound/. Native Docs/Sheets/Slides need files export instead."""
    dest = STAGING / "inbound" / args.name
    params = json.dumps({"fileId": args.drive_id, "alt": "media"})
    print(f"gws drive files get --params {shlex.quote(params)} --output {shlex.quote(str(dest))} | bin/rtk")
    print("# Google-native Docs/Sheets/Slides: use `gws drive files export` (see gws schema drive.files.export)")
    print("# then review the file; it never enters the repo without USER approval")
    return 0


def cmd_preflight(args) -> int:
    """Scan outbound/ for credential-like names or content. Read-only; prints hits, never matched text."""
    out = STAGING / "outbound"
    if not out.is_dir():
        sys.exit(f"staging area missing: {out}")
    flagged = 0
    for f in sorted(p for p in out.rglob("*") if p.is_file() and p.name != ".gitkeep"):
        rel = f.relative_to(STAGING)
        reasons = scan_file(f)
        if reasons:
            flagged += 1
            print(f"FLAG  {rel} | {', '.join(reasons)} | move to quarantine/")
        else:
            print(f"clean {rel}")
    print(f"{flagged} flagged")
    return 1 if flagged else 0


def cmd_link(args) -> int:
    data = load()
    if any(e["slug"] == args.slug or e["path"] == args.path for e in data["entries"]):
        sys.exit("slug or path already linked")
    if not (REPO_ROOT / args.path).is_file():
        sys.exit(f"local file not found: {args.path}")
    data["entries"].append(
        {"path": args.path, "slug": args.slug, "type": args.type, "last_synced_sha": None,
         "last_synced_version": None, "shared": "owner"}
    )
    save(data)
    print(f"linked {args.path} <-> {args.slug}")
    return 0


def cmd_record(args) -> int:
    data = load()
    for e in data["entries"]:
        if e["slug"] == args.slug:
            digest = sha256(REPO_ROOT / e["path"])
            if digest is None:
                sys.exit(f"local file missing: {e['path']}")
            e["last_synced_sha"] = digest
            e["last_synced_version"] = args.version
            save(data)
            print(f"recorded {e['path']} version={args.version} sha={digest[:12]}")
            return 0
    sys.exit(f"slug not linked: {args.slug}")


def cmd_unlink(args) -> int:
    data = load()
    kept = [e for e in data["entries"] if e["slug"] != args.slug]
    if len(kept) == len(data["entries"]):
        sys.exit(f"slug not linked: {args.slug}")
    data["entries"] = kept
    save(data)
    print(f"unlinked {args.slug}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn in (("status", cmd_status), ("plan", cmd_plan)):
        s = sub.add_parser(name)
        s.add_argument("--remote", action="append", default=[], metavar="SLUG=VERSION",
                       help="live artifact version from list_artifacts; repeatable")
        s.set_defaults(fn=fn)
    s = sub.add_parser("preflight", help="scan agentic-google-staging-area/outbound for secrets")
    s.set_defaults(fn=cmd_preflight)
    s = sub.add_parser("stage", help="scan one file, copy to outbound/ and record it")
    s.add_argument("--src", required=True)
    s.set_defaults(fn=cmd_stage)
    s = sub.add_parser("push-plan", help="print gws upload commands for staged files (does not run them)")
    s.add_argument("--folder-id", default=None, help="target Drive folder id")
    s.set_defaults(fn=cmd_push_plan)
    s = sub.add_parser("mark-pushed", help="record Drive id after a confirmed upload")
    s.add_argument("--name", required=True)
    s.add_argument("--drive-id", required=True)
    s.set_defaults(fn=cmd_mark_pushed)
    s = sub.add_parser("pull-plan", help="print the gws download command into inbound/")
    s.add_argument("--drive-id", required=True)
    s.add_argument("--name", required=True)
    s.set_defaults(fn=cmd_pull_plan)
    s = sub.add_parser("link")
    s.add_argument("--path", required=True, help="repo-relative file")
    s.add_argument("--slug", required=True)
    s.add_argument("--type", default="docs", choices=["docs", "slides", "html", "other"])
    s.set_defaults(fn=cmd_link)
    s = sub.add_parser("record", help="store hash+version after a successful push or pull")
    s.add_argument("--slug", required=True)
    s.add_argument("--version", required=True)
    s.set_defaults(fn=cmd_record)
    s = sub.add_parser("unlink")
    s.add_argument("--slug", required=True)
    s.set_defaults(fn=cmd_unlink)
    args = p.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
