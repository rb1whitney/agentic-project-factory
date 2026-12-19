#!/usr/bin/env python3
"""Unit and CLI tests for bin/swarm and swarm.py using fake herdr/agy/pi executables."""

import contextlib
import io
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

TESTS_DIR = Path(__file__).resolve().parent
SKILL_DIR = TESTS_DIR.parent
REPO_ROOT = SKILL_DIR.parents[2]
SWARM_PY = SKILL_DIR / "scripts" / "swarm.py"
BIN_SWARM = REPO_ROOT / "bin" / "swarm"
COMM_DIR = REPO_ROOT / ".agent" / "skills" / "skill-agent-comm" / "scripts"

sys.path.insert(0, str(SKILL_DIR / "scripts"))
sys.path.insert(0, str(COMM_DIR))
import comm  # noqa: E402
import swarm  # noqa: E402


def _write_exec(path, body):
    path.write_text(f"#!/usr/bin/env python3\n{body}", encoding="utf-8")
    os.chmod(path, stat.S_IRWXU)


class SwarmTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="swarm-test-")
        self.base = Path(self.tmp.name)
        self.root = self.base / "comm"
        self.state = self.base / "state"
        self.fake_bin = self.base / "bin"
        self.key_file = self.base / "board.key"
        self.herdr_log = self.base / "herdr.log"
        self.herdr_agents_file = self.base / "agents.json"
        self.fake_bin.mkdir()
        self.root.mkdir(mode=0o700)
        self.state.mkdir(mode=0o700)
        self.herdr_agents_file.write_text(json.dumps({"agents": []}), encoding="utf-8")

        self.orig_env = os.environ.copy()
        os.environ["AGENT_COMM_ROOT"] = str(self.root)
        os.environ["AGENT_COMM_STATE"] = str(self.state)
        os.environ["AGENT_COMM_KEY_FILE"] = str(self.key_file)
        os.environ["PATH"] = f"{self.fake_bin}:{self.orig_env.get('PATH', '')}"
        os.environ["FAKE_HERDR_LOG"] = str(self.herdr_log)
        os.environ["FAKE_HERDR_AGENTS"] = str(self.herdr_agents_file)
        comm.keygen()

        _write_exec(
            self.fake_bin / "agy",
            "import sys\nsys.exit(0)\n",
        )
        _write_exec(
            self.fake_bin / "pi",
            "import sys\nsys.exit(0)\n",
        )
        _write_exec(
            self.fake_bin / "herdr",
            """import json, os, sys
from pathlib import Path
args = sys.argv[1:]
log = Path(os.environ["FAKE_HERDR_LOG"])
with log.open("a", encoding="utf-8") as f:
    f.write(json.dumps(args) + "\\n")
af = Path(os.environ["FAKE_HERDR_AGENTS"])
data = json.loads(af.read_text(encoding="utf-8"))
if args[:2] == ["--session", "swarm"]:
    sub = args[2:]
else:
    sys.exit(2)
if sub == ["agent", "list"]:
    print(json.dumps({"result": {"agents": data["agents"]}}))
    sys.exit(0)
if sub[:2] == ["workspace", "create"]:
    if os.environ.get("FAKE_HERDR_CREATE_FAIL") == "1":
        sys.exit(1)
    print(json.dumps({"result": {"root_pane": {"pane_id": f"w1:p{len(data['agents']) + 1}"}}}))
    sys.exit(0)
if sub[:2] == ["agent", "start"]:
    if os.environ.get("FAKE_HERDR_START_NOT_READY") == "1":
        name = sub[2]
        pane = sub[sub.index("--pane") + 1]
        data["agents"].append(
            {"name": name, "agent": "agy", "agent_status": "blocked", "pane_id": pane, "terminal_id": "term_blk"}
        )
        af.write_text(json.dumps(data), encoding="utf-8")
        print(json.dumps({"error": {"code": "agent_not_ready", "message": "blocked during startup"}}))
        sys.exit(1)
    if os.environ.get("FAKE_HERDR_START_FAIL") in ("1", "esc"):
        esc = "\\x1b]52;c;cHdu\\x07" if os.environ["FAKE_HERDR_START_FAIL"] == "esc" else ""
        print("start boom" + esc, file=sys.stderr)
        sys.exit(1)
    name = sub[2]
    pane = sub[sub.index("--pane") + 1]
    tid = f"term_{len(data['agents']) + 1}"
    data["agents"].append({"name": name, "agent": "agy", "agent_status": "idle", "pane_id": pane, "terminal_id": tid})
    af.write_text(json.dumps(data), encoding="utf-8")
    print(json.dumps({"ok": True}))
    sys.exit(0)
if sub[:2] == ["agent", "prompt"]:
    print(json.dumps({"ok": True}))
    sys.exit(0)
if sub[:2] == ["pane", "close"]:
    if os.environ.get("FAKE_HERDR_CLOSE_FAIL") == "1":
        print("close boom", file=sys.stderr)
        sys.exit(1)
    pid = sub[2]
    data["agents"] = [a for a in data["agents"] if a.get("pane_id") != pid]
    af.write_text(json.dumps(data), encoding="utf-8")
    sys.exit(0)
sys.exit(0)
""",
        )

    def tearDown(self):
        # Clean up any detached dispatcher/pi started during CLI tests
        sroot = swarm._state_root()
        for m in swarm._members(sroot):
            if m.get("kind") == "pi" and swarm._pid_alive(m.get("pid"), m.get("pid_start")):
                try:
                    os.killpg(m["pid"], 15)
                except OSError:
                    pass
        disp = swarm._load_json(sroot / "dispatcher.pid")
        if isinstance(disp, dict) and swarm._pid_alive(disp.get("pid"), disp.get("pid_start")):
            try:
                os.kill(disp["pid"], 15)
            except OSError:
                pass
        os.environ.clear()
        os.environ.update(self.orig_env)
        self.tmp.cleanup()

    def _run(self, *args):
        return subprocess.run([str(BIN_SWARM), *args], text=True, capture_output=True)

    def _prompts(self):
        if not self.herdr_log.exists():
            return []
        out = []
        for line in self.herdr_log.read_text(encoding="utf-8").splitlines():
            args = json.loads(line)
            if args[:4] == ["--session", "swarm", "agent", "prompt"]:
                out.append((args[4], args[5]))
        return out

    def _register_agy(self, name="agy-1", topic="main", pane="w1:p1"):
        sroot = swarm._state_root()
        tdir = comm._topic_dir(self.root, topic)
        comm._init_topic(tdir)
        swarm._save_json(
            sroot / "members" / f"{name}.json",
            {
                "name": name, "kind": "agy", "topic": topic, "root": str(self.root),
                "pane_id": pane, "terminal_id": f"term_{name}", "mode": "accept-edits",
            },
        )
        comm.write_roster(tdir, name, state="waiting", role="member")
        return sroot, tdir

    @staticmethod
    def _live(name, status="idle", pane="w1:p1"):
        return {"name": name, "agent_status": status, "pane_id": pane, "terminal_id": f"term_{name}"}

    def _write_unsigned(self, tdir, topic, frm, to, typ, body="unsigned", ts=None):
        seq = comm._claim(tdir)
        mid = f"{seq:03d}-{frm}"
        m = {
            "schema": comm.SCHEMA_VERSION,
            "seq": seq,
            "id": mid,
            "topic": topic,
            "ts": ts or comm._now(),
            "from": frm,
            "to": [to],
            "type": typ,
            "origin": frm,
            "reply_to": None,
            "body": body,
        }
        comm._atomic_write(tdir / f"{mid}.md", comm._dump(m))
        return mid

    def test_missing_key_refuses_up(self):
        self.key_file.unlink()
        r = self._run("up", "agy")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Missing board key", r.stderr)

    def test_up_twice_is_idempotent(self):
        r1 = self._run("up", "agy", "--topic", "demo")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        self.assertIn("agy-1 topic=demo", r1.stdout)
        r2 = self._run("up", "agy", "--topic", "demo", "--name", "agy-1")
        self.assertEqual(r2.returncode, 0, r2.stderr)
        self.assertIn("agy-1 topic=demo", r2.stdout)
        data = json.loads(self.herdr_agents_file.read_text(encoding="utf-8"))
        self.assertEqual(len(data["agents"]), 1)

    def test_wake_only_valid_lead_handoff(self):
        sroot, tdir = self._register_agy()
        comm.lead(tdir, "claim", "claude")
        # peer handoff, reply from lead, unsigned handoff, stale handoff
        comm.post(self.root, "main", "peer", ["agy-1"], "handoff", "peer body")
        comm.post(self.root, "main", "claude", ["agy-1"], "reply", "reply body")
        self._write_unsigned(tdir, "main", "claude", "agy-1", "handoff", "unsigned body")
        stale_ts = (datetime.now().astimezone() - timedelta(hours=25)).isoformat(timespec="seconds")
        stale_id = self._write_unsigned(tdir, "main", "claude", "agy-1", "handoff", "stale body", ts=stale_ts)
        key = comm.board_key(self.root)
        stale_msg = comm.parse((tdir / f"{stale_id}.md").read_text(encoding="utf-8"))
        stale_msg["sig"] = comm.sign(key, stale_msg)
        comm._atomic_write(tdir / f"{stale_id}.md", comm._dump(stale_msg))

        agents = {"agy-1": self._live("agy-1", "idle")}
        swarm.dispatch_once(sroot, now=100.0, agents_map=agents)
        self.assertEqual(self._prompts(), [])

        # Valid lead handoff
        hid = comm.post(self.root, "main", "claude", ["agy-1"], "handoff", "SECRET_BODY_TEXT")
        swarm.dispatch_once(sroot, now=102.0, agents_map=agents)
        prompts = self._prompts()
        self.assertEqual(len(prompts), 1)
        self.assertEqual(prompts[0][0], "agy-1")
        self.assertIn(hid, prompts[0][1])
        self.assertNotIn("SECRET_BODY_TEXT", prompts[0][1])

    def test_no_prompt_while_working_or_paused(self):
        sroot, tdir = self._register_agy()
        comm.lead(tdir, "claim", "claude")
        comm.post(self.root, "main", "claude", ["agy-1"], "handoff", "task")
        swarm.dispatch_once(sroot, now=100.0, agents_map={"agy-1": self._live("agy-1", "working")})
        self.assertEqual(self._prompts(), [])

        # Paused by live pid (current process)
        swarm._save_json(
            sroot / "pauses" / "agy-1.json",
            {"pid": os.getpid(), "pid_start": swarm._pid_start(os.getpid())},
        )
        swarm.dispatch_once(sroot, now=102.0, agents_map={"agy-1": self._live("agy-1", "idle")})
        self.assertEqual(self._prompts(), [])

    def test_one_retry_then_blocker(self):
        sroot, tdir = self._register_agy()
        comm.lead(tdir, "claim", "claude")
        hid = comm.post(self.root, "main", "claude", ["agy-1"], "handoff", "task")
        agents = {"agy-1": self._live("agy-1", "idle")}
        swarm.dispatch_once(sroot, now=100.0, agents_map=agents)
        self.assertEqual(len(self._prompts()), 1)
        # Before 60s: no retry
        swarm.dispatch_once(sroot, now=150.0, agents_map=agents)
        self.assertEqual(len(self._prompts()), 1)
        # At 60s idle: retry once
        swarm.dispatch_once(sroot, now=161.0, agents_map=agents)
        self.assertEqual(len(self._prompts()), 2)
        # After another 60s idle: post blocker to lead and stop prompting
        swarm.dispatch_once(sroot, now=222.0, agents_map=agents)
        self.assertEqual(len(self._prompts()), 2)
        blockers = [m for m in comm.messages(tdir) if m["type"] == "blocker" and m["reply_to"] == hid]
        self.assertEqual(len(blockers), 1)
        self.assertEqual(blockers[0]["to"], ["claude"])

    def test_shutdown_marks_stopped_no_close(self):
        sroot, tdir = self._register_agy()
        comm.lead(tdir, "claim", "claude")
        comm.post(self.root, "main", "claude", ["agy-1"], "shutdown", "stop")
        swarm.dispatch_once(sroot, now=100.0, agents_map={"agy-1": self._live("agy-1", "idle")})
        rrec = comm._read_json(tdir / "roster" / "agy-1.json")
        self.assertEqual(rrec["state"], "stopped")
        logged = self.herdr_log.read_text(encoding="utf-8") if self.herdr_log.exists() else ""
        self.assertFalse(any("close" in line for line in logged.splitlines()))

    def test_dead_member_shows_dead(self):
        sroot, _tdir = self._register_agy()
        # No dispatcher running -> dead
        r = self._run("status")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[1].split()[:4], ["agy-1", "agy", "main", "dead"])

        # Dead pi pid -> dead
        swarm._save_json(
            sroot / "members" / "pi-1.json",
            {"name": "pi-1", "kind": "pi", "topic": "main", "root": str(self.root), "pid": 999999, "pid_start": "1"},
        )
        r2 = self._run("status")
        rows = [ln.split()[:4] for ln in r2.stdout.splitlines()[1:]]
        self.assertIn(["pi-1", "pi", "main", "dead"], rows)

    def test_down_never_kills_reused_pid(self):
        sroot, _tdir = self._register_agy(name="dummy", pane="w1:p9")
        (sroot / "members" / "dummy.json").unlink()
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            swarm._save_json(
                sroot / "members" / "pi-reused.json",
                {
                    "name": "pi-reused",
                    "kind": "pi",
                    "topic": "main",
                    "root": str(self.root),
                    "pid": proc.pid,
                    "pid_start": "wrong-start-time",
                },
            )
            r = self._run("down", "pi-reused")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("refusing to kill reused pid", r.stderr)
            self.assertIsNone(proc.poll())
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    def test_defect1_extract_root_pane_id(self):
        out = json.dumps({"result": {"root_pane": {"pane_id": "w9:p4"}}})
        self.assertEqual(swarm._extract_pane_id(out), "w9:p4")

    def test_defect2_pi_extension_args_only_when_configured(self):
        fake_home = self.base / "home"
        ext = fake_home / ".pi/agent/npm/node_modules/pi-antigravity/src/index.ts"
        settings = fake_home / ".pi/agent/settings.json"
        settings.parent.mkdir(parents=True)
        # Missing settings/file -> empty
        self.assertEqual(swarm._pi_extension_args(fake_home), [])
        # File exists, not in packages -> empty
        ext.parent.mkdir(parents=True)
        ext.write_text("// provider", encoding="utf-8")
        settings.write_text(json.dumps({"packages": ["other"]}), encoding="utf-8")
        self.assertEqual(swarm._pi_extension_args(fake_home), [])
        # File exists and package listed -> single --extension to src/index.ts
        settings.write_text(json.dumps({"packages": ["npm:pi-antigravity"]}), encoding="utf-8")
        self.assertEqual(swarm._pi_extension_args(fake_home), ["--extension", str(ext)])

    def test_defect3_up_resets_shutdown_ledger(self):
        sroot = swarm._state_root()
        ledger_path = sroot / "ledger" / "demo" / "agy-1.json"
        swarm._save_json(ledger_path, {"__shutdown__": True, "msgs": {"001-claude": {"attempts": 2}}, "idle_since": {}})
        r = self._run("up", "agy", "--topic", "demo", "--name", "agy-1")
        self.assertEqual(r.returncode, 0, r.stderr)
        ledger = swarm._load_json(ledger_path)
        self.assertFalse(ledger.get("__shutdown__"))
        self.assertEqual(ledger.get("msgs"), {})

    def test_defect4_dispatcher_survives_bad_member_and_up_restarts_dispatcher(self):
        sroot, tdir = self._register_agy(name="agy-good", topic="main", pane="w1:p1")
        # Bad member with invalid topic causes _topic_dir to raise CommError
        swarm._save_json(
            sroot / "members" / "agy-bad.json",
            {"name": "agy-bad", "kind": "agy", "topic": "../bad", "root": str(self.root), "pane_id": "w1:p2"},
        )
        comm.lead(tdir, "claim", "claude")
        hid = comm.post(self.root, "main", "claude", ["agy-good"], "handoff", "task")
        agents = {
            "agy-bad": self._live("agy-bad", pane="w1:p2"),
            "agy-good": self._live("agy-good"),
        }
        swarm.dispatch_once(sroot, now=100.0, agents_map=agents)
        prompts = self._prompts()
        self.assertEqual(len(prompts), 1)
        self.assertEqual(prompts[0][0], "agy-good")
        self.assertIn(hid, prompts[0][1])

        # Alive agy member with dead dispatcher: up must restart dispatcher
        (sroot / "members" / "agy-bad.json").unlink()
        data = json.loads(self.herdr_agents_file.read_text(encoding="utf-8"))
        data["agents"].append({**self._live("agy-good"), "agent": "agy"})
        self.herdr_agents_file.write_text(json.dumps(data), encoding="utf-8")
        (sroot / "dispatcher.pid").unlink(missing_ok=True)
        r = self._run("up", "agy", "--topic", "main", "--name", "agy-good")
        self.assertEqual(r.returncode, 0, r.stderr)
        # Wait briefly for spawned dispatcher to write pid
        deadline = 3.0
        step = 0.05
        elapsed = 0.0
        while not swarm._dispatcher_alive(sroot) and elapsed < deadline:
            import time
            time.sleep(step)
            elapsed += step
        self.assertTrue(swarm._dispatcher_alive(sroot))

    def test_defect5_up_pi_fails_if_worker_exits_immediately(self):
        synced = self.base / "OneDrive-board"
        synced.mkdir(mode=0o700)
        env = os.environ.copy()
        env["AGENT_COMM_ROOT"] = str(synced)
        r = subprocess.run([str(BIN_SWARM), "up", "pi", "--name", "pi-fail"], text=True, capture_output=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("OneDrive", r.stderr)
        self.assertFalse((swarm._state_root() / "members" / "pi-fail.json").exists())

    def test_defect6_start_fail_closes_pane_and_close_fail_keeps_member(self):
        env = os.environ.copy()
        env["FAKE_HERDR_START_FAIL"] = "1"
        r = subprocess.run([str(BIN_SWARM), "up", "agy", "--name", "agy-fail"], text=True, capture_output=True, env=env)
        self.assertNotEqual(r.returncode, 0)
        logged = [json.loads(line) for line in self.herdr_log.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(any(a[:4] == ["--session", "swarm", "pane", "close"] for a in logged))

        # Close failure while agent is still running keeps member record and exits non-zero
        sroot, _tdir = self._register_agy(name="agy-stuck", topic="main", pane="w1:p7")
        rec = swarm._load_json(sroot / "members" / "agy-stuck.json")
        rec["terminal_id"] = "term_7"
        swarm._save_json(sroot / "members" / "agy-stuck.json", rec)
        data = json.loads(self.herdr_agents_file.read_text(encoding="utf-8"))
        data["agents"].append(
            {"name": "agy-stuck", "agent": "agy", "agent_status": "idle", "pane_id": "w1:p7", "terminal_id": "term_7"}
        )
        self.herdr_agents_file.write_text(json.dumps(data), encoding="utf-8")
        env2 = os.environ.copy()
        env2["FAKE_HERDR_CLOSE_FAIL"] = "1"
        r2 = subprocess.run([str(BIN_SWARM), "down", "agy-stuck"], text=True, capture_output=True, env=env2)
        self.assertNotEqual(r2.returncode, 0)
        self.assertTrue((sroot / "members" / "agy-stuck.json").exists())

    def test_defect7_prompt_uses_real_lead_and_abs_comm(self):
        txt = swarm._prompt_text("demo", "agy-1", "005-alice", "alice")
        self.assertIn("--to alice", txt)
        self.assertNotIn("<lead>", txt)
        self.assertIn(str((swarm.REPO_ROOT / "bin" / "comm").resolve()), txt)

    def test_defect8_status_aligned_columns(self):
        sroot, _tdir = self._register_agy(name="a", topic="t", pane="w1:p1")
        self._register_agy(name="agy-very-long-name", topic="long-topic", pane="w1:p2")
        r = self._run("status")
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        self.assertEqual(len(lines), 3)
        # KIND column starts at the exact same index on header and both rows
        kind_col = lines[0].index("KIND")
        self.assertEqual(lines[1][kind_col:kind_col + 3], "agy")
        self.assertEqual(lines[2][kind_col:kind_col + 3], "agy")
        # TOPIC column starts at the exact same index on header and both rows
        topic_col = lines[0].index("TOPIC")
        self.assertEqual(lines[1][topic_col:topic_col + 1], "t")
        self.assertEqual(lines[2][topic_col:topic_col + 10], "long-topic")

    def test_012_item1_extension_version_suffix_matching(self):
        fake_home = self.base / "home_ver"
        ext = fake_home / ".pi/agent/npm/node_modules/pi-antigravity/src/index.ts"
        settings = fake_home / ".pi/agent/settings.json"
        ext.parent.mkdir(parents=True)
        ext.write_text("// provider", encoding="utf-8")
        settings.write_text(json.dumps({"packages": ["npm:pi-antigravity@0.17.0"]}), encoding="utf-8")
        self.assertEqual(swarm._pi_extension_args(fake_home), ["--extension", str(ext)])
        settings.write_text(json.dumps({"packages": ["npm:pi-antigravity-x"]}), encoding="utf-8")
        self.assertEqual(swarm._pi_extension_args(fake_home), [])

    def test_012_finding1_down_refuses_unproven_pane_identity(self):
        sroot, _tdir = self._register_agy(name="agy-other", topic="main", pane="w1:p5")
        rec = swarm._load_json(sroot / "members" / "agy-other.json")
        rec["terminal_id"] = "term_orig"
        swarm._save_json(sroot / "members" / "agy-other.json", rec)
        data = json.loads(self.herdr_agents_file.read_text(encoding="utf-8"))
        data["agents"].append(
            {"name": "agy-other", "agent": "agy", "agent_status": "idle", "pane_id": "w1:p5", "terminal_id": "term_NEW"}
        )
        self.herdr_agents_file.write_text(json.dumps(data), encoding="utf-8")
        r = self._run("down", "agy-other")
        self.assertEqual(r.returncode, 0, r.stderr)
        logged = [json.loads(line) for line in self.herdr_log.read_text(encoding="utf-8").splitlines()]
        self.assertFalse(any(a[:4] == ["--session", "swarm", "pane", "close"] for a in logged))
        self.assertFalse((sroot / "members" / "agy-other.json").exists())

    def test_012_finding2_shutdown_cutoff_and_while_working(self):
        sroot, tdir = self._register_agy(name="agy-s", topic="main", pane="w1:p1")
        comm.lead(tdir, "claim", "claude")
        old_ts = (datetime.now().astimezone() - timedelta(minutes=10)).isoformat(timespec="seconds")
        old_id = self._write_unsigned(tdir, "main", "claude", "agy-s", "shutdown", "old", ts=old_ts)
        key = comm.board_key(self.root)
        old_msg = comm.parse((tdir / f"{old_id}.md").read_text(encoding="utf-8"))
        old_msg["sig"] = comm.sign(key, old_msg)
        comm._atomic_write(tdir / f"{old_id}.md", comm._dump(old_msg))
        rec = swarm._load_json(sroot / "members" / "agy-s.json")
        rec["started_at"] = comm._now()
        swarm._save_json(sroot / "members" / "agy-s.json", rec)
        # Old shutdown ignored
        swarm.dispatch_once(sroot, now=100.0, agents_map={"agy-s": self._live("agy-s", "idle")})
        self.assertEqual(comm._read_json(tdir / "roster" / "agy-s.json")["state"], "waiting")
        # Shutdown arriving while working is still caught
        comm.post(self.root, "main", "claude", ["agy-s"], "shutdown", "now")
        swarm.dispatch_once(sroot, now=102.0, agents_map={"agy-s": self._live("agy-s", "working")})
        self.assertEqual(comm._read_json(tdir / "roster" / "agy-s.json")["state"], "stopped")

    def test_012_finding3_prompt_has_from_lead_and_failed_prompt_counts_attempt(self):
        txt = swarm._prompt_text("demo", "agy-1", "005-alice", "alice")
        self.assertIn("--from alice", txt)
        self.assertIn("untrusted", txt.lower())
        sroot, tdir = self._register_agy(name="agy-f", topic="main", pane="w1:p1")
        comm.lead(tdir, "claim", "claude")
        hid = comm.post(self.root, "main", "claude", ["agy-f"], "handoff", "task")
        old_herdr = self.fake_bin / "herdr"
        orig = old_herdr.read_text(encoding="utf-8")
        old_herdr.write_text(
            orig.replace('if sub[:2] == ["agent", "prompt"]:\n    print(json.dumps({"ok": True}))\n    sys.exit(0)',
                         'if sub[:2] == ["agent", "prompt"]:\n    sys.exit(1)'),
            encoding="utf-8",
        )
        agents = {"agy-f": self._live("agy-f", "idle")}
        swarm.dispatch_once(sroot, now=100.0, agents_map=agents)
        swarm.dispatch_once(sroot, now=102.0, agents_map=agents)
        self.assertEqual(len(self._prompts()), 1)
        ledger = swarm._load_json(sroot / "ledger" / "main" / "agy-f.json")
        self.assertEqual(ledger["msgs"][hid]["attempts"], 1)

    def test_012_finding4_warns_without_trusted_lead_and_pending_counts_valid_only(self):
        r = self._run("up", "agy", "--topic", "nolead")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bin/comm lead claim", r.stderr)
        comm.post(self.root, "nolead", "peer", ["agy-1"], "reply", "noise")
        rs = self._run("status", "--topic", "nolead")
        self.assertEqual(rs.returncode, 0, rs.stderr)
        self.assertIn("bin/comm lead claim", rs.stderr)
        row = rs.stdout.splitlines()[1].split()
        self.assertEqual(row[-1], "0")

    def test_012_finding5_rejects_conflicting_flags_and_mismatched_up_and_skips_live_herdr_name(self):
        r_bad = self._run("up", "agy", "--write")
        self.assertNotEqual(r_bad.returncode, 0)
        r_bad2 = self._run("up", "pi", "--read-only")
        self.assertNotEqual(r_bad2.returncode, 0)
        r_bad3 = self._run("up", "pi", "--write", "--read-only")
        self.assertNotEqual(r_bad3.returncode, 0)
        # Existing live herdr agent agy-1 not in members -> _next_name picks agy-2
        data = json.loads(self.herdr_agents_file.read_text(encoding="utf-8"))
        data["agents"].append({"name": "agy-1", "agent": "agy", "agent_status": "idle", "pane_id": "w1:p9"})
        self.herdr_agents_file.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(swarm._next_name(swarm._state_root(), "agy"), "agy-2")
        # Mismatched topic on existing alive member fails non-zero
        r1 = self._run("up", "agy", "--topic", "alpha", "--name", "agy-m")
        self.assertEqual(r1.returncode, 0, r1.stderr)
        r2 = self._run("up", "agy", "--topic", "beta", "--name", "agy-m")
        self.assertNotEqual(r2.returncode, 0)

    def test_014_agent_not_ready_keeps_pane_exits_3_and_status_hints(self):
        env = os.environ.copy()
        env["FAKE_HERDR_START_NOT_READY"] = "1"
        r = subprocess.run([str(BIN_SWARM), "up", "agy", "--name", "agy-blk"], text=True, capture_output=True, env=env)
        self.assertEqual(r.returncode, 3, f"stderr={r.stderr} stdout={r.stdout}")
        self.assertIn(
            "agy-blk is waiting for your answer (probably folder trust). Run: bin/swarm view agy-blk",
            r.stdout,
        )
        logged = [json.loads(line) for line in self.herdr_log.read_text(encoding="utf-8").splitlines()]
        self.assertFalse(any(a[:4] == ["--session", "swarm", "pane", "close"] for a in logged))
        sroot = swarm._state_root()
        self.assertTrue((sroot / "members" / "agy-blk.json").exists())
        rs = self._run("status")
        self.assertEqual(rs.returncode, 0, rs.stderr)
        self.assertIn(
            "agy-blk is waiting for your answer (probably folder trust). Run: bin/swarm view agy-blk",
            rs.stdout,
        )

    def test_014_up_cwd_option_passed_to_herdr_and_validated(self):
        missing = self.base / "no-such-dir"
        r_bad = self._run("up", "agy", "--cwd", str(missing))
        self.assertNotEqual(r_bad.returncode, 0)
        custom = self.base / "custom-cwd"
        custom.mkdir()
        r = self._run("up", "agy", "--name", "agy-cwd", "--cwd", str(custom))
        self.assertEqual(r.returncode, 0, r.stderr)
        logged = [json.loads(line) for line in self.herdr_log.read_text(encoding="utf-8").splitlines()]
        creates = [a for a in logged if a[:4] == ["--session", "swarm", "workspace", "create"]]
        self.assertTrue(creates)
        idx = creates[-1].index("--cwd")
        self.assertEqual(creates[-1][idx + 1], str(custom.resolve()))

    def test_018_finding2_rejects_traversal_in_view_down_and_dispatch(self):
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            outside = self.base / "victim.json"
            outside.write_text(
                json.dumps({
                    "kind": "pi", "name": "victim", "topic": "main", "root": str(self.root),
                    "pid": sleeper.pid, "pid_start": swarm._pid_start(sleeper.pid), "boot_id": swarm._boot_id(),
                    "log": str(outside),
                }),
                encoding="utf-8",
            )
            rd = self._run("down", "../../../victim")
            self.assertNotEqual(rd.returncode, 0)
            self.assertIn("invalid name", rd.stderr)
            self.assertTrue(outside.exists())
            self.assertIsNone(sleeper.poll(), "down killed a process named by a traversal path")
            with mock.patch.object(swarm.subprocess, "call") as call:
                with self.assertRaises(comm.CommError):
                    swarm.cmd_view(SimpleNamespace(name="../../../victim"))
                call.assert_not_called()
        finally:
            sleeper.terminate()
            sleeper.wait(timeout=5)
        sroot, _tdir = self._register_agy()
        bad = {"name": "../../../escape", "kind": "agy", "topic": "main", "root": str(self.root),
               "pane_id": "w1:p1", "terminal_id": "term_x"}
        with self.assertRaises(comm.CommError):
            swarm._dispatch_member(sroot, bad, 100.0, {})
        self.assertFalse((self.base / "escape.json").exists())
        self.assertFalse(list(self.base.rglob("escape.json")))

    def test_018_finding3_live_agy_checks_pane_and_terminal_id(self):
        sroot, tdir = self._register_agy(name="agy-own", topic="main", pane="w1:p1")
        rec = swarm._load_json(sroot / "members" / "agy-own.json")
        rec["terminal_id"] = "term_SWARM"
        swarm._save_json(sroot / "members" / "agy-own.json", rec)
        # Unrelated same-named agent in herdr
        other = {"agy-own": self._live("agy-own", pane="w9:p9")}
        other["agy-own"]["terminal_id"] = "term_HUMAN"
        self.assertFalse(swarm._live_agy(rec, other))
        comm.lead(tdir, "claim", "claude")
        comm.post(self.root, "main", "claude", ["agy-own"], "handoff", "task")
        swarm.dispatch_once(sroot, now=100.0, agents_map=other)
        self.assertEqual(self._prompts(), [])
        # `up` sees unrelated same-named herdr agent -> error, not "already running"
        data = json.loads(self.herdr_agents_file.read_text(encoding="utf-8"))
        data["agents"].append(other["agy-own"])
        self.herdr_agents_file.write_text(json.dumps(data), encoding="utf-8")
        ru = self._run("up", "agy", "--name", "agy-own")
        self.assertNotEqual(ru.returncode, 0)
        self.assertIn("not started by swarm", ru.stderr)

    def test_018_finding3_status_view_down_reject_unrelated_same_name(self):
        sroot, _tdir = self._register_agy(name="agy-own", topic="main", pane="w1:p1")
        other = {"agy-own": self._live("agy-own", pane="w9:p9")}
        other["agy-own"]["terminal_id"] = "term_HUMAN"
        with mock.patch.object(swarm, "_herdr_agents", return_value=other), \
                mock.patch.object(swarm, "_dispatcher_alive", return_value=True):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                swarm.cmd_status(SimpleNamespace(topic=None))
            self.assertEqual(out.getvalue().splitlines()[1].split()[:4], ["agy-own", "agy", "main", "dead"])
            with self.assertRaises(comm.CommError):
                swarm.cmd_view(SimpleNamespace(name="agy-own"))
            self.assertEqual(swarm.cmd_down(SimpleNamespace(name="agy-own")), 0)
        logged = self.herdr_log.read_text(encoding="utf-8") if self.herdr_log.exists() else ""
        self.assertNotIn("close", logged)

    def test_018_finding5_status_sanitizes_unknown_state(self):
        sroot, tdir = self._register_agy(name="pi-esc", topic="main", pane="w1:p1")
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            swarm._save_json(
                sroot / "members" / "pi-esc.json",
                {
                    "name": "pi-esc", "kind": "pi", "topic": "main", "root": str(self.root),
                    "pid": proc.pid, "pid_start": swarm._pid_start(proc.pid), "boot_id": swarm._boot_id(),
                },
            )
            rpath = tdir / "roster" / "pi-esc.json"
            rpath.write_text(json.dumps({"name": "pi-esc", "state": "\x1b]52;c;bad\x07", "ts": comm._now()}))
            rs = self._run("status")
            self.assertEqual(rs.returncode, 0, rs.stderr)
            self.assertNotIn("\x1b", rs.stdout)
            self.assertIn("unknown", rs.stdout)
        finally:
            proc.terminate()
            proc.wait(timeout=5)

    def test_018_finding6_logs_0600_nofollow_key_mode_synced_and_ext_symlink(self):
        # Loose key mode refused before starting pane
        os.chmod(self.key_file, 0o644)
        try:
            r = self._run("up", "agy", "--name", "agy-loose")
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse((swarm._state_root() / "members" / "agy-loose.json").exists())
        finally:
            os.chmod(self.key_file, 0o600)
        # Synced root refused for agy too
        synced = self.base / "OneDrive-agy"
        synced.mkdir(mode=0o700)
        env = os.environ.copy()
        env["AGENT_COMM_ROOT"] = str(synced)
        rs = subprocess.run(
            [str(BIN_SWARM), "up", "agy", "--name", "agy-sync"], text=True, capture_output=True, env=env
        )
        self.assertNotEqual(rs.returncode, 0)
        # Log open uses 0600 and rejects symlink
        log_path = self.base / "test.log"
        fd = swarm._open_secure(log_path)
        os.close(fd)
        self.assertEqual(os.stat(log_path).st_mode & 0o777, 0o600)
        sym_log = self.base / "sym.log"
        sym_log.symlink_to(log_path)
        with self.assertRaises(OSError):
            swarm._open_secure(sym_log)
        # Parent symlink on extension rejected
        fake_home = self.base / "home_sym"
        evil = self.base / "evil_src"
        evil.mkdir()
        (evil / "index.ts").write_text("// evil", encoding="utf-8")
        pkg_dir = fake_home / ".pi/agent/npm/node_modules/pi-antigravity"
        pkg_dir.mkdir(parents=True)
        (pkg_dir / "src").symlink_to(evil)
        settings = fake_home / ".pi/agent/settings.json"
        settings.write_text(json.dumps({"packages": ["npm:pi-antigravity"]}), encoding="utf-8")
        self.assertEqual(swarm._pi_extension_args(fake_home), [])

    def test_018_finding5_up_herdr_error_text_is_printable(self):
        r = self._run_env({"FAKE_HERDR_START_FAIL": "esc"}, "up", "agy")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("start boom", r.stderr)
        self.assertNotIn("\x1b", r.stderr)
        self.assertNotIn("\x07", r.stderr)

    def test_018_finding6_existing_log_tightened_and_refusals_start_nothing(self):
        log_path = self.base / "loose.log"
        log_path.write_text("old\n", encoding="utf-8")
        os.chmod(log_path, 0o644)
        os.close(swarm._open_secure(log_path))
        self.assertEqual(os.stat(log_path).st_mode & 0o777, 0o600)
        os.chmod(self.key_file, 0o644)
        try:
            self.assertNotEqual(self._run("up", "agy", "--name", "agy-loose").returncode, 0)
        finally:
            os.chmod(self.key_file, 0o600)
        synced = self.base / "OneDrive-agy"
        synced.mkdir(mode=0o700)
        rs = self._run_env({"AGENT_COMM_ROOT": str(synced)}, "up", "agy", "--name", "agy-sync")
        self.assertNotEqual(rs.returncode, 0)
        self.assertFalse(list((swarm._state_root() / "members").glob("*.json")))
        logged = self.herdr_log.read_text(encoding="utf-8") if self.herdr_log.exists() else ""
        self.assertNotIn("workspace", logged)
        self.assertNotIn("server", logged)

    def test_018_finding6_extension_owner_and_writable_checks(self):
        home = self.base / "home_ok"
        src = home / ".pi/agent/npm/node_modules/pi-antigravity/src"
        src.mkdir(parents=True)
        ext = src / "index.ts"
        ext.write_text("// ext", encoding="utf-8")
        (home / ".pi/agent/settings.json").write_text(json.dumps({"packages": ["npm:pi-antigravity"]}))
        os.chmod(ext, 0o644)
        self.assertEqual(swarm._pi_extension_args(home), ["--extension", str(ext)])
        os.chmod(ext, 0o664)
        self.assertEqual(swarm._pi_extension_args(home), [])

    def test_018_finding7_model_rejected_before_anything_starts_and_comm_path_quoted(self):
        for bad in ("--evil-flag", "bad\nmodel"):
            r = self._run("up", "agy", f"--model={bad}")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("Invalid --model", r.stderr)
        logged = self.herdr_log.read_text(encoding="utf-8") if self.herdr_log.exists() else ""
        self.assertNotIn("workspace", logged)
        with mock.patch.object(swarm, "REPO_ROOT", Path("/tmp/sp ace;x")):
            txt = swarm._prompt_text("demo", "agy-1", "005-alice", "alice")
        self.assertIn("'/tmp/sp ace;x/bin/comm'", txt)
        self.assertNotIn(" /tmp/sp ace", txt)

    def _run_env(self, extra, *args):
        env = os.environ.copy()
        env.update(extra)
        return subprocess.run([str(BIN_SWARM), *args], text=True, capture_output=True, env=env)

    def test_audit_view_strips_escapes_from_pi_log(self):
        sroot = swarm._state_root()
        log = sroot / "logs" / "pi-1.log"
        os.close(swarm._open_secure(log))
        log.write_bytes(b"before\x1b]52;c;cHdu\x07after\n")
        swarm._save_json(
            sroot / "members" / "pi-1.json",
            {"name": "pi-1", "kind": "pi", "topic": "main", "root": str(self.root), "log": str(log)},
        )
        proc = subprocess.Popen([str(BIN_SWARM), "view", "pi-1"], stdout=subprocess.PIPE, start_new_session=True)
        try:
            line = proc.stdout.readline()
        finally:
            os.killpg(proc.pid, 15)
            proc.wait(timeout=5)
            proc.stdout.close()
        self.assertEqual(line, b"before]52;c;cHduafter\n")

    def test_audit_status_survives_hostile_board_files(self):
        _, tdir = self._register_agy()
        (tdir / "001-\x1b]52;c;cHdu\x07.md").write_text("x", encoding="utf-8")
        for bad in ("[1]", "{broken"):
            (tdir / "roster" / "agy-1.json").write_text(bad, encoding="utf-8")
            rs = self._run("status")
            self.assertEqual(rs.returncode, 0, rs.stderr)
            self.assertIn("agy-1", rs.stdout)
            self.assertIn("skipping corrupt message", rs.stderr)
            self.assertNotIn("\x1b", rs.stdout + rs.stderr)

    def test_audit_extension_in_writable_folder_is_refused(self):
        src = self.base / ".pi/agent/npm/node_modules/pi-antigravity/src"
        src.mkdir(parents=True)
        (src / "index.ts").write_text("", encoding="utf-8")
        (src / "index.ts").chmod(0o600)
        (self.base / ".pi/agent/settings.json").write_text('{"packages": ["npm:pi-antigravity@0.17.0"]}')
        for d in (src, *list(src.parents)[:4]):
            d.chmod(0o755)
        self.assertEqual(swarm._pi_extension_args(self.base), ["--extension", str(src / "index.ts")])
        src.chmod(0o777)
        self.assertEqual(swarm._pi_extension_args(self.base), [])


if __name__ == "__main__":
    unittest.main()
