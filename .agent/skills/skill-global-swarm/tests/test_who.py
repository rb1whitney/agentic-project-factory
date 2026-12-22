#!/usr/bin/env python3
"""`bin/swarm who` with fake harnesses: what it lists, and that every command it shows is one `up` accepts."""

import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import who  # noqa: E402

AGY = "print('Fetching...\\nclaude-opus-5-high\\tOpus\\ngem-4-high\\tGem\\ngem-4-medium\\tGem\\ngem-3-low\\tOld')"
PI = "print('provider  model  context\\nacme  small-1  200K\\nacme  small-2  200K\\nzed  big  1M')"


class WhoTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="who-test-")
        self.addCleanup(tmp.cleanup)
        self.bin = Path(tmp.name)
        patch = mock.patch.dict(os.environ, {"PATH": str(self.bin)})
        patch.start()
        self.addCleanup(patch.stop)

    def have(self, **tools):
        for name, body in tools.items():
            path = self.bin / name
            path.write_text(f"#!{sys.executable}\n{body}\n", encoding="utf-8")
            path.chmod(stat.S_IRWXU)

    def test_lists_the_newest_models_and_a_command_for_each_way(self):
        self.have(claude="", agy=AGY, pi=PI)
        text = "\n".join(who.describe("claude", "t1"))
        for line in ("  claude  haiku (small), sonnet (medium), opus (large)",
                     "  agy     claude-opus-5-high, gem-4-(medium|high)",
                     "  pi      acme/: small-2", "          zed/: big",
                     "  2. only claude: open more sessions of it and have each join the topic",
                     "     bin/comm lead claim --topic t1 --name claude",
                     "  `up agy` also needs herdr, which is not on PATH.",
                     "     bin/swarm up agy --topic t1 --model gem-4-medium",
                     "     bin/swarm up agy --topic t1 --model gem-4-medium --read-only"):
            self.assertIn(f"{line}\n", text)

    def test_pi_needs_write_to_build(self):
        self.have(claude="", pi=PI)
        lines = who.describe("claude", "t1")
        up = "     bin/swarm up pi --topic t1 --model acme/small-2"
        self.assertIn(f"{up} --write", lines)
        self.assertIn(up, lines)

    def test_one_harness_and_none(self):
        self.have(claude="")
        self.assertFalse([line for line in who.describe(None, "t1") if "bin/swarm up" in line])
        (self.bin / "claude").unlink()
        self.assertEqual(who.describe(None, "t1"), ["None of claude, agy or pi is on PATH."])

    def test_a_harness_that_is_too_slow_is_not_said_to_have_no_models(self):
        self.have(claude="", agy="import time; time.sleep(9)")
        with mock.patch.object(who, "SECONDS", 0.2):
            self.assertIn("  agy     did not list its models in time; run this again", who.describe("claude", "t1"))

    def test_a_harness_that_gives_no_list_is_still_offered(self):
        self.have(claude="", agy="raise SystemExit(3)")
        lines = who.describe("claude", "t1")
        self.assertIn("  agy     its own default (it gave no list)", lines)
        self.assertIn("     bin/swarm up agy --topic t1", lines)


if __name__ == "__main__":
    unittest.main()
