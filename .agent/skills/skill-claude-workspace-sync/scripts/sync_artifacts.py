#!/usr/bin/env python3
"""Local bookkeeping for repo <-> claude.ai artifact sync and confined Drive staging.

Reads and writes only artifact-manifest.json beside this skill and
agentic-google-staging-area/manifest.json. Never calls the network.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
MANIFEST = SKILL_DIR / "artifact-manifest.json"
REPO_ROOT = SKILL_DIR.parents[2]
STAGING = REPO_ROOT / "agentic-google-staging-area"
MAX_STAGE_BYTES = 10 * 1024 * 1024

SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
DRIVE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
ALLOWED_DOC_PREFIXES = ("docs/", "conductor/tracks/")
BLOCKED_DOC_PREFIXES = (".agent/", ".claude/", ".agents/", ".github/", "scripts/", "bin/")

BLOCKED_NAMES = re.compile(
    r"(^\.env|\.env(\.|$)|client_secret|credentials|id_rsa|id_ed25519|id_ecdsa|"
    r"\.pem(\.|$)|\.key(\.|$)|\.p12$|\.pfx$|\.der$|\.jks$|\.tfstate|\.tfvars$|"
    r"^secrets\.ya?ml$|kubeconfig|\.netrc$|\.npmrc$|\.pypirc$)",
    re.I,
)
SECRET_PATTERNS = {
    "private-key": re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"),
    "aws-access-key": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    "google-api-key": re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"),
    "google-oauth-secret": re.compile(r"\bGOCSPX-[0-9A-Za-z_\-]{20,}\b"),
    "google-oauth-token": re.compile(r"\bya29\.[0-9A-Za-z_\-\.]{20,}\b"),
    "anthropic-key": re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{20,}\b"),
    "openai-key": re.compile(r"\bsk-proj-[A-Za-z0-9_\-]{20,}\b"),
    "slack-token": re.compile(r"\bxox[baprs]-[0-9A-Za-z\-]{10,}\b"),
    "gitlab-token": re.compile(r"\bglpat-[0-9A-Za-z_\-]{20,}\b"),
    "age-key": re.compile(r"\bAGE-SECRET-KEY-[0-9A-Z]{50,}\b"),
    "dsn-creds": re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]{1,64}:[^/\s@]{6,64}@"),
    "assignment": re.compile(
        r"(?i)(?:[A-Z0-9_]*?(?:password|passwd|secret|api[_-]?key|"
        r"access[_-]?key|private[_-]?key|secret[_-]?key|token))"
        r"['\"]?\s*[:=]\s*['\"]?[^\s'\",}]{8,}"
    ),
}


def _require_feature_branch() -> None:
    try:
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "branch", "--show-current"],
            capture_output=True, text=True, check=False,
        )
        branch = res.stdout.strip()
    except OSError:
        return
    if branch in ("master", "main"):
        sys.exit(f"refused on protected branch '{branch}'; switch to a feature branch")


def _safe_name(name: str) -> str:
    if not name or "/" in name or "\\" in name or ".." in name or "\x00" in name:
        sys.exit(f"unsafe filename rejected: {name!r}")
    if not SAFE_NAME_RE.fullmatch(name):
        sys.exit(f"invalid filename (must match {SAFE_NAME_RE.pattern}): {name!r}")
    return name


def _safe_drive_id(drive_id: str) -> str:
    if not DRIVE_ID_RE.fullmatch(drive_id or ""):
        sys.exit(f"invalid Drive ID rejected: {drive_id!r}")
    return drive_id


def _safe_staging_path(sub: str, name: str) -> Path:
    safe = _safe_name(name)
    base = (STAGING / sub).resolve()
    target = base / safe
    if target.is_symlink():
        sys.exit(f"symlink rejected in staging: {target}")
    if not target.resolve().is_relative_to(base):
        sys.exit(f"staging path escape rejected: {name!r}")
    return target


def _safe_repo_doc_path(rel: str) -> Path:
    if not rel or rel.startswith("/") or "\\" in rel or ".." in rel or "\x00" in rel:
        sys.exit(f"unsafe repo path rejected: {rel!r}")
    norm = rel.lstrip("./")
    if any(norm.startswith(b) for b in BLOCKED_DOC_PREFIXES):
        sys.exit(f"protected directory cannot be linked: {rel!r}")
    if not any(norm.startswith(a) for a in ALLOWED_DOC_PREFIXES):
        sys.exit(f"path must be under {ALLOWED_DOC_PREFIXES}: {rel!r}")
    root = REPO_ROOT.resolve()
    target = root / norm
    if target.is_symlink():
        sys.exit(f"symlink rejected: {rel!r}")
    if not target.resolve().is_relative_to(root):
        sys.exit(f"repo path escape rejected: {rel!r}")
    return target


def load() -> dict:
    if not MANIFEST.is_file():
        return {"version": 1, "entries": []}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def save(data: dict) -> None:
    MANIFEST.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256(path: Path) -> str | None:
    if path.is_symlink() or not path.is_file():
        return None
    return sha256_bytes(path.read_bytes())


def classify(entry: dict, remote: dict[str, str]) -> str:
    target = _safe_repo_doc_path(entry["path"])
    local = sha256(target)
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


def _decode_scannable_text(raw: bytes) -> str | None:
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="ignore")
    if b"\x00" in raw:
        # Reject binary/archive payloads (ZIP/PPTX/PDF) from staging; allow UTF-16 heuristic check.
        try:
            decoded = raw.decode("utf-16-le")
            if sum(ch.isprintable() or ch in "\r\n\t" for ch in decoded) > len(decoded) * 0.8:
                return decoded
        except UnicodeDecodeError:
            pass
        return None
    return raw.decode("utf-8", errors="ignore")


def scan_bytes(filename: str, raw: bytes) -> list[str]:
    """Return reasons content must not be staged/pushed; empty list means clean."""
    reasons: list[str] = []
    if BLOCKED_NAMES.search(filename):
        reasons.append("blocked-name")
    if len(raw) > MAX_STAGE_BYTES:
        reasons.append("too-large")
        return reasons
    text = _decode_scannable_text(raw)
    if text is None:
        reasons.append("binary-or-archive")
        return reasons
    reasons += [name for name, rx in SECRET_PATTERNS.items() if rx.search(text)]
    return reasons


def scan_file(f: Path) -> list[str]:
    if f.is_symlink():
        return ["symlink-blocked"]
    return scan_bytes(f.name, f.read_bytes())


def cmd_plan(args) -> int:
    remote = parse_remote(args.remote)
    for e in load()["entries"]:
        state = classify(e, remote)
        if state in ("push", "linked-unverified"):
            reasons = scan_file(_safe_repo_doc_path(e["path"]))
            if reasons:
                print(f"{e['path']} | BLOCKED | secret-scan: {', '.join(reasons)}")
                continue
        print(f"{e['path']} | {state} | {NEXT[state]}")
    return 0


def load_stage() -> dict:
    mf = STAGING / "manifest.json"
    return json.loads(mf.read_text(encoding="utf-8")) if mf.is_file() else {"version": 1, "entries": []}


def save_stage(data: dict) -> None:
    STAGING.mkdir(parents=True, exist_ok=True)
    (STAGING / "manifest.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_no_follow(dest: Path, raw: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(dest, flags, 0o600)
    try:
        os.write(fd, raw)
    finally:
        os.close(fd)


def cmd_stage(args) -> int:
    _require_feature_branch()
    raw_src = Path(args.src)
    if raw_src.is_symlink():
        sys.exit(f"symlink source rejected: {args.src}")
    src = raw_src.resolve()
    if not src.is_relative_to(REPO_ROOT.resolve()):
        sys.exit(f"external source outside repo rejected: {args.src}")
    if not src.is_file():
        sys.exit(f"not a file: {args.src}")
    _safe_name(src.name)
    raw = src.read_bytes()
    reasons = scan_bytes(src.name, raw)
    if reasons:
        print(f"FLAG  {src.name} | {', '.join(reasons)} | fail-closed, not staged or copied")
        return 1
    dest = _safe_staging_path("outbound", src.name)
    origin = str(src.relative_to(REPO_ROOT.resolve()))
    data = load_stage()
    existing = [e for e in data["entries"] if e["name"] == src.name and e.get("origin") != origin]
    if existing and not args.force:
        sys.exit(f"basename collision with {existing[0].get('origin')}; pass --force to overwrite")
    _write_no_follow(dest, raw)
    digest = sha256_bytes(raw)
    data["entries"] = [e for e in data["entries"] if e["name"] != src.name]
    data["entries"].append({
        "name": src.name,
        "sha256": digest,
        "status": "staged",
        "drive_id": None,
        "origin": origin,
    })
    save_stage(data)
    print(f"staged {src.name} sha={digest[:12]}")
    return 0


def cmd_push_plan(args) -> int:
    """Print upload commands. Never runs them: USER confirms, then the agent runs each."""
    if args.folder_id:
        _safe_drive_id(args.folder_id)
    data = load_stage()
    pending = [e for e in data["entries"] if e["status"] == "staged"]
    if not pending:
        print("nothing staged")
        return 0
    for e in pending:
        f = _safe_staging_path("outbound", e["name"])
        if sha256(f) != e["sha256"]:
            print(f"STALE {e['name']} | changed since staging | re-run stage")
            continue
        reasons = scan_file(f)
        if reasons:
            print(f"BLOCKED {e['name']} | {', '.join(reasons)} | refused push-plan")
            continue
        meta = {"name": e["name"]}
        if args.folder_id:
            meta["parents"] = [args.folder_id]
        cmd = f"gws drive files create --json {shlex.quote(json.dumps(meta))} --upload {shlex.quote(str(f))}"
        print(f"bin/rtk {cmd}")
    print("# after each upload succeeds: sync_artifacts.py mark-pushed --name <name> --drive-id <id>")
    return 0


def cmd_mark_pushed(args) -> int:
    _require_feature_branch()
    _safe_name(args.name)
    _safe_drive_id(args.drive_id)
    data = load_stage()
    for e in data["entries"]:
        if e["name"] == args.name:
            e["status"], e["drive_id"] = "pushed", args.drive_id
            save_stage(data)
            print(f"pushed {args.name} drive_id={args.drive_id}")
            return 0
    sys.exit(f"not staged: {args.name}")


def cmd_pull_plan(args) -> int:
    """Print the download command into inbound/. Native Docs/Sheets/Slides need files export instead."""
    _safe_drive_id(args.drive_id)
    dest = _safe_staging_path("inbound", args.name)
    params = json.dumps({"fileId": args.drive_id, "alt": "media"})
    print(f"bin/rtk gws drive files get --params {shlex.quote(params)} --output {shlex.quote(str(dest))}")
    print("# verify mimeType & size via get_file_metadata before downloading; treat inbound/ as untrusted data")
    return 0


def cmd_preflight(args) -> int:
    """Scan outbound/ for credential-like names, symlinks, or content. Read-only."""
    out = STAGING / "outbound"
    if not out.is_dir():
        sys.exit(f"staging area missing: {out}")
    flagged = 0
    for f in sorted(out.rglob("*")):
        if f.name == ".gitkeep":
            continue
        if f.is_symlink():
            flagged += 1
            print(f"FLAG  {f.name} | symlink-blocked | remove from outbound/")
            continue
        if not f.is_file():
            continue
        rel = f.relative_to(STAGING)
        reasons = scan_file(f)
        if reasons:
            flagged += 1
            print(f"FLAG  {rel} | {', '.join(reasons)} | remove from outbound/")
        else:
            print(f"clean {rel}")
    print(f"{flagged} flagged")
    return 1 if flagged else 0


def cmd_link(args) -> int:
    _require_feature_branch()
    target = _safe_repo_doc_path(args.path)
    data = load()
    if any(e["slug"] == args.slug or e["path"] == args.path for e in data["entries"]):
        sys.exit("slug or path already linked")
    if not target.is_file():
        sys.exit(f"local file not found: {args.path}")
    data["entries"].append({
        "path": args.path, "slug": args.slug, "type": args.type,
        "last_synced_sha": None, "last_synced_version": None, "shared": "owner",
    })
    save(data)
    print(f"linked {args.path} <-> {args.slug}")
    return 0


def cmd_record(args) -> int:
    _require_feature_branch()
    data = load()
    for e in data["entries"]:
        if e["slug"] == args.slug:
            target = _safe_repo_doc_path(e["path"])
            digest = sha256(target)
            if digest is None:
                sys.exit(f"local file missing: {e['path']}")
            e["last_synced_sha"] = digest
            e["last_synced_version"] = args.version
            save(data)
            print(f"recorded {e['path']} version={args.version} sha={digest[:12]}")
            return 0
    sys.exit(f"slug not linked: {args.slug}")


def cmd_unlink(args) -> int:
    _require_feature_branch()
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
    s = sub.add_parser("stage", help="scan one repo file, copy to outbound/ and record it")
    s.add_argument("--src", required=True)
    s.add_argument("--force", action="store_true", help="allow overwriting same-basename staged entry")
    s.set_defaults(fn=cmd_stage)
    s = sub.add_parser("push-plan", help="print upload commands for staged files (does not run them)")
    s.add_argument("--folder-id", default=None, help="target Drive folder id")
    s.set_defaults(fn=cmd_push_plan)
    s = sub.add_parser("mark-pushed", help="record Drive id after a confirmed upload")
    s.add_argument("--name", required=True)
    s.add_argument("--drive-id", required=True)
    s.set_defaults(fn=cmd_mark_pushed)
    s = sub.add_parser("pull-plan", help="print download command into inbound/")
    s.add_argument("--drive-id", required=True)
    s.add_argument("--name", required=True)
    s.set_defaults(fn=cmd_pull_plan)
    s = sub.add_parser("link")
    s.add_argument("--path", required=True, help="repo-relative doc file (under docs/ or conductor/tracks/)")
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
