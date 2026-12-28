"""agy inbox hook (agy_hook.py) tests: fail-open, topic discovery, Stop semantics, installation."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_conformance import REPO_ROOT, SKILL, Base, run

# Where agy loads the hook from, the folder its commands run in, and the named block holding it.
HOOKS_JSON = REPO_ROOT / ".agent" / "hooks" / "hooks.json"
HOOK_CWD = REPO_ROOT / ".agents"
HOOK_BLOCK = "agent-comm-inbox"


class TestAgyHookFailOpen(Base):
    HOOK = SKILL / "scripts" / "agy_hook.py"

    def hook(self, event, topic):
        env = {**os.environ, "AGENT_COMM_TOPIC": topic, "AGENT_COMM_ROOT": str(self.root)}
        ev = json.dumps({"cwd": str(self.root), "artifactDirectoryPath": str(self.root)})
        return subprocess.run([sys.executable, "-B", str(self.HOOK), event], input=ev,
                              capture_output=True, text=True, env=env, timeout=30)

    def test_board_error_never_breaks_agy_session(self):
        # A symlinked topic makes comm.py exit 64; the hook must still answer valid protojson.
        (self.root / "elsewhere").mkdir()
        (self.root / "t9").symlink_to(self.root / "elsewhere")
        for event, want in (("session-start", {}), ("pre-invocation", {}), ("stop", {"decision": "allow"})):
            with self.subTest(event=event):
                r = self.hook(event, "t9")
                self.assertIn("board read failed for t9", r.stderr)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(json.loads(r.stdout), want)
                self.assertNotIn("Traceback", r.stderr)

    def test_hook_reports_unread_ids_only(self):
        self.post(to="agy", body="SECRET-BODY-TEXT")
        r = self.hook("stop", "t1")
        self.assertEqual(json.loads(r.stdout)["decision"], "continue")
        self.assertIn("001-claude", r.stdout)
        self.assertNotIn("SECRET-BODY-TEXT", r.stdout)


class TestAgyInboxHook(Base):
    """agy_hook.py topic discovery, opt-out and installation (DEC-011)."""

    HOOK = SKILL / "scripts" / "agy_hook.py"

    def hook(self, event, **env):
        e = {k: v for k, v in os.environ.items() if k != "AGENT_COMM_TOPIC"}
        e.update(AGENT_COMM_ROOT=str(self.root), **env)
        ev = json.dumps({"cwd": str(self.root), "artifactDirectoryPath": str(self.root / "art")})
        r = subprocess.run([sys.executable, "-B", str(self.HOOK), event], input=ev,
                           capture_output=True, text=True, env=e, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_topics_come_from_roster_when_unset(self):
        self.post(to="agy", body="BODY-NOT-INJECTED")
        self.assertEqual(self.hook("pre-invocation"), {})
        run(self.root, "roster", "--topic", "t1", "--name", "agy", "--state", "waiting")
        out = self.hook("pre-invocation")
        msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("001-claude", msg)
        self.assertIn(f"python3 -B {self.HOOK.parent / 'comm.py'} --root {self.root} read --topic t1 --to agy "
                      "--cursor agy --full", msg)
        self.assertNotIn("BODY-NOT-INJECTED", msg)
        self.assertEqual(self.hook("pre-invocation"), {})

    def test_stopped_roster_is_not_watched(self):
        run(self.root, "roster", "--topic", "t1", "--name", "agy", "--state", "stopped")
        self.post(to="agy")
        self.assertEqual(self.hook("stop"), {"decision": "allow"})

    def test_stop_holds_until_agy_reads_not_until_notified(self):
        # Live agy (parity-check step 4): PreInvocation fires mid-turn after a tool call, so being
        # notified must not let agy stop before it has read the message with its own cursor.
        run(self.root, "roster", "--topic", "t1", "--name", "agy", "--state", "working")
        self.post(to="agy")
        self.assertEqual(self.hook("stop")["decision"], "continue")
        self.assertIn("injectSteps", self.hook("pre-invocation"))
        self.assertEqual(self.hook("stop")["decision"], "continue")
        run(self.root, "read", "--topic", "t1", "--to", "agy", "--cursor", "agy")
        self.assertEqual(self.hook("stop"), {"decision": "allow"})

    def test_relative_root_resolves_against_repo(self):
        run(self.root, "roster", "--topic", "t1", "--name", "agy", "--state", "working")
        self.post(to="agy")
        elsewhere = Path(tempfile.mkdtemp(prefix="comm-cwd-"))
        try:
            # agy runs hooks from the folder holding hooks.json; the board must still be found under the repo.
            e = {k: v for k, v in os.environ.items() if k != "AGENT_COMM_TOPIC"}
            e["AGENT_COMM_ROOT"] = "."
            ev = json.dumps({"cwd": str(self.root), "artifactDirectoryPath": str(self.root / "art")})
            r = subprocess.run([sys.executable, "-B", str(self.HOOK), "stop"], input=ev, capture_output=True,
                               text=True, env=e, timeout=30, cwd=elsewhere)
            self.assertEqual(json.loads(r.stdout)["decision"], "continue", r.stderr)
        finally:
            shutil.rmtree(elsewhere, ignore_errors=True)

    def test_opt_out_and_explicit_topics(self):
        self.post(to="agy")
        self.assertEqual(self.hook("stop", AGENT_COMM_TOPIC="t1", AGENT_COMM_HOOKS="0"), {"decision": "allow"})
        self.assertEqual(self.hook("stop", AGENT_COMM_TOPIC="t1, BAD TOPIC")["decision"], "continue")

    def test_hook_is_installed_for_agy(self):
        hooks = json.loads(HOOKS_JSON.read_text())
        block = hooks[HOOK_BLOCK] if HOOK_BLOCK else hooks
        self.assertIs(block["enabled"], True)
        for event, arg in (("SessionStart", "session-start"), ("PreInvocation", "pre-invocation"), ("Stop", "stop")):
            (handler,) = block[event]
            self.assertLessEqual(handler["timeout"], 10)
            script = handler["command"].split()[2]
            self.assertTrue(handler["command"].endswith(arg))
            # agy runs hooks with cwd = the folder holding the hooks.json it loads.
            self.assertTrue((HOOK_CWD / script).resolve() == self.HOOK.resolve(), script)


if __name__ == "__main__":
    unittest.main()
