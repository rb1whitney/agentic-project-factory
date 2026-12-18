#!/usr/bin/env python3
"""Antigravity (agy) synchronous hook helper for skill-agent-comm.

Usage:
    python3 -B agy_hook.py <session-start|pre-invocation|stop>

Reads hook protojson (camelCase) from stdin and emits camelCase protojson on stdout.
Never injects raw message bodies into systemMessage or Stop reason (IDs only).
Stdlib only (Python >=3.11).
"""

import json
import os
import subprocess
import sys
from pathlib import Path

COMM_PY = Path(__file__).resolve().parent / "comm.py"


def _read_messages(repo: str, topic: str, cursor: Path | None) -> list[dict]:
    cmd = ["python3", "-B", str(COMM_PY), "read", "--topic", topic, "--to", "agy", "--json"]
    if cursor is not None:
        cmd.extend(["--cursor", str(cursor)])
    # Fail open: a board fault must never block or crash the agy session, so report and act as empty.
    try:
        raw = subprocess.check_output(cmd, cwd=repo, text=True, timeout=30)
        return json.loads(raw) if raw.strip() else []
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError) as e:
        print(f"agy_hook.py: warning: board read failed, continuing without board: {e}", file=sys.stderr)
        return []


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0] not in ("session-start", "pre-invocation", "stop"):
        print("Usage: python3 -B agy_hook.py <session-start|pre-invocation|stop>", file=sys.stderr)
        return 2
    event = args[0]

    stdin_text = sys.stdin.read().strip()
    try:
        ev = json.loads(stdin_text) if stdin_text else {}
    except json.JSONDecodeError as e:
        print(f"agy_hook.py: warning: unreadable hook input: {e}", file=sys.stderr)
        ev = {}
    if not isinstance(ev, dict):
        ev = {}
    repo = ev.get("cwd") or "."
    art = ev.get("artifactDirectoryPath") or repo
    cursor = Path(art) / "scratch" / "agy.cursor"
    topic = os.environ.get("AGENT_COMM_TOPIC", "cross-harness-swarm-comm")

    if event in ("session-start", "pre-invocation"):
        msgs = _read_messages(repo, topic, cursor)
        if not msgs:
            print("{}")
            return 0
        ids = ", ".join(str(m.get("id", "?")) for m in msgs)
        summary = f"{len(msgs)} unread board message(s): {ids}"
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": summary}}]}))
        return 0

    # event == "stop": peek without advancing cursor.
    if ev.get("continuationActive"):
        print(json.dumps({"decision": "allow"}))
        return 0
    seen = set(cursor.read_text(encoding="utf-8").split()) if cursor.exists() else set()
    msgs = _read_messages(repo, topic, cursor=None)
    unread = [str(m.get("id", "?")) for m in msgs if m.get("id") and m["id"] not in seen]
    if unread:
        reason = f"{len(unread)} unread board message(s): {', '.join(unread)}"
        print(json.dumps({"decision": "continue", "reason": reason}))
    else:
        print(json.dumps({"decision": "allow"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
