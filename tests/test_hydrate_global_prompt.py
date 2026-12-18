"""Unit tests for hydrate_global_prompt in scripts/hydrate.py (writes outside the repo, so test on a temp HOME)."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

# Reuse the yaml-stubbing loader; importable whether run via discover or as tests.<module>.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_hydrate_skills import hydrate  # noqa: E402


class TestHydrateGlobalPrompt(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="test-hydrate-global-prompt-")
        self.root = Path(self._tmp.name)
        self.src = self.root / "global_prompt.md"
        self.src.write_text("# Baseline\n\nrule one\n", encoding="utf-8")
        self.targets = hydrate.global_prompt_targets(self.root / "home")
        self.rendered = hydrate.render_global_prompt(self.src)

    def tearDown(self):
        self._tmp.cleanup()

    def run_hydrate(self, **kw):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return hydrate.hydrate_global_prompt(targets=self.targets, src=self.src, **kw)

    def backups(self, dest):
        return sorted(dest.parent.glob(f"{dest.name}.bak-*"))

    def test_targets_cover_claude_agy_pi(self):
        rel = [str(t.relative_to(self.root / "home")) for t in self.targets]
        self.assertEqual(rel, [".claude/CLAUDE.md", ".gemini/GEMINI.md", ".pi/agent/AGENTS.md"])

    def test_render_starts_with_banner(self):
        self.assertTrue(self.rendered.startswith(hydrate.GLOBAL_PROMPT_MARK))
        self.assertIn("rule one", self.rendered)

    def test_fresh_write_creates_all_targets(self):
        self.assertEqual(self.run_hydrate(), 3)
        for t in self.targets:
            self.assertEqual(t.read_text(encoding="utf-8"), self.rendered)

    def test_second_run_is_noop(self):
        self.run_hydrate()
        mtimes = [t.stat().st_mtime_ns for t in self.targets]
        self.assertEqual(self.run_hydrate(), 0)
        self.assertEqual(mtimes, [t.stat().st_mtime_ns for t in self.targets])

    def test_unmanaged_file_is_backed_up_every_time(self):
        dest = self.targets[0]
        dest.parent.mkdir(parents=True)
        dest.write_text("hand written v1\n", encoding="utf-8")
        self.run_hydrate()
        dest.write_text("hand written v2\n", encoding="utf-8")
        self.run_hydrate()
        saved = {b.read_text(encoding="utf-8") for b in self.backups(dest)}
        self.assertEqual(saved, {"hand written v1\n", "hand written v2\n"})
        self.assertEqual(dest.read_text(encoding="utf-8"), self.rendered)

    def test_managed_file_is_overwritten_without_backup(self):
        self.run_hydrate()
        self.src.write_text("# Baseline\n\nrule two\n", encoding="utf-8")
        self.run_hydrate()
        self.assertEqual(self.backups(self.targets[0]), [])
        self.assertIn("rule two", self.targets[0].read_text(encoding="utf-8"))

    def test_symlink_replaced_target_untouched(self):
        dest = self.targets[1]
        dest.parent.mkdir(parents=True)
        real = self.root / "real.md"
        real.write_text("linked content\n", encoding="utf-8")
        dest.symlink_to(real)
        self.run_hydrate()
        self.assertFalse(dest.is_symlink())
        self.assertEqual(real.read_text(encoding="utf-8"), "linked content\n")

    def test_dry_run_writes_nothing(self):
        self.assertEqual(self.run_hydrate(dry_run=True), 3)
        self.assertFalse(any(t.exists() for t in self.targets))

    def test_check_reports_drift_without_writing(self):
        self.assertEqual(self.run_hydrate(check=True), 3)
        self.assertFalse(any(t.exists() for t in self.targets))
        self.run_hydrate()
        self.assertEqual(self.run_hydrate(check=True), 0)

    def test_missing_source_exits_nonzero(self):
        self.src.unlink()
        with self.assertRaises(SystemExit) as cm:
            self.run_hydrate()
        self.assertEqual(cm.exception.code, 1)

    def test_no_temp_files_left(self):
        self.run_hydrate()
        for t in self.targets:
            self.assertEqual([p.name for p in t.parent.glob(".*.tmp-*")], [])


    def test_backup_never_writes_through_planted_symlink(self):
        dest = self.targets[0]
        dest.parent.mkdir(parents=True)
        dest.write_text("hand written\n", encoding="utf-8")
        victim = self.root / "victim.txt"
        victim.write_text("untouched\n", encoding="utf-8")
        stamp = "20260101T000000"
        (dest.parent / f"{dest.name}.bak-{stamp}").symlink_to(victim)
        real = hydrate.time.strftime
        hydrate.time.strftime = lambda fmt: stamp
        try:
            self.run_hydrate()
        finally:
            hydrate.time.strftime = real
        self.assertEqual(victim.read_text(encoding="utf-8"), "untouched\n")
        self.assertEqual((dest.parent / f"{dest.name}.bak-{stamp}-1").read_text(encoding="utf-8"), "hand written\n")

    def test_dry_run_shows_unified_diff(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            hydrate.hydrate_global_prompt(targets=self.targets[:1], src=self.src, dry_run=True)
        self.assertIn("+rule one", out.getvalue())

if __name__ == "__main__":
    unittest.main()
