"""Unit tests for hydrate_skills, SKILL_ALIASES, and hydrate_pi in scripts/hydrate.py."""

import importlib.util
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
HYDRATE_PY = REPO_ROOT / "scripts/hydrate.py"


def _load_hydrate_module():
    stub_added = "yaml" not in sys.modules
    if stub_added:
        try:
            importlib.import_module("yaml")
            stub_added = False
        except ImportError:
            sys.modules["yaml"] = types.ModuleType("yaml")
    spec = importlib.util.spec_from_file_location("hydrate_under_test", HYDRATE_PY)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    finally:
        if stub_added:
            sys.modules.pop("yaml", None)
    return mod


hydrate = _load_hydrate_module()


class TestHydrateSkills(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="test-hydrate-skills-")
        self.root = Path(self._tmp.name)
        self.skills_src = self.root / ".agent" / "skills"
        self.skills_src.mkdir(parents=True)
        self.dest = self.root / ".claude" / "skills"

        for name in ("skill-agent-comm", "skill-global-swarm"):
            d = self.skills_src / name
            d.mkdir()
            (d / "SKILL.md").write_text(f"---\nname: {name}\n---\n", encoding="utf-8")

        # Directory without SKILL.md should be ignored.
        (self.skills_src / "not-a-skill").mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_creates_relative_symlinks_for_canonical_skills_only(self):
        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src):
            hydrate.hydrate_skills(self.dest)

        for name in ("skill-agent-comm", "skill-global-swarm"):
            link = self.dest / name
            self.assertTrue(link.is_symlink(), f"{link} must be a symlink")
            raw_target = os.readlink(link)
            self.assertFalse(os.path.isabs(raw_target), f"expected relative symlink, got {raw_target}")
            self.assertEqual((self.dest / raw_target).resolve(), (self.skills_src / name).resolve())
        self.assertFalse((self.dest / "not-a-skill").exists())

    def test_creates_alias_symlink_from_skill_aliases(self):
        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src):
            hydrate.hydrate_skills(self.dest)

        self.assertIn("global-swarm", hydrate.SKILL_ALIASES)
        alias = self.dest / "global-swarm"
        self.assertTrue(alias.is_symlink())
        raw_target = os.readlink(alias)
        self.assertFalse(os.path.isabs(raw_target))
        self.assertEqual(
            (self.dest / raw_target).resolve(),
            (self.skills_src / "skill-global-swarm").resolve(),
        )

    def test_prunes_unrelated_stale_symlink(self):
        self.dest.mkdir(parents=True)
        stale = self.dest / "skill-removed"
        stale.symlink_to("../../.agent/skills/skill-removed")

        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src):
            hydrate.hydrate_skills(self.dest)

        self.assertFalse(stale.is_symlink())
        self.assertFalse(stale.exists())

    def test_does_not_prune_valid_alias_symlink_on_rerun(self):
        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src):
            hydrate.hydrate_skills(self.dest)
            hydrate.hydrate_skills(self.dest)

        alias = self.dest / "global-swarm"
        self.assertTrue(alias.is_symlink())
        self.assertEqual(
            (self.dest / os.readlink(alias)).resolve(),
            (self.skills_src / "skill-global-swarm").resolve(),
        )

    def test_raises_system_exit_when_non_symlink_exists_at_target(self):
        self.dest.mkdir(parents=True)
        blocker = self.dest / "skill-agent-comm"
        blocker.mkdir()

        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src):
            with self.assertRaises(SystemExit) as ctx:
                hydrate.hydrate_skills(self.dest)
        self.assertEqual(ctx.exception.code, 1)

    def test_hydrate_pi_delegates_to_hydrate_skills_for_pi_dir(self):
        with mock.patch.object(hydrate, "hydrate_skills") as mock_hs:
            hydrate.hydrate_pi()
        mock_hs.assert_called_once_with(Path(".pi/skills"))

    def test_rejects_symlink_inside_skills_dir(self):
        outside = self.root / "outside-skill"
        outside.mkdir()
        (outside / "SKILL.md").write_text("---\nname: outside\n---\n", encoding="utf-8")
        (self.skills_src / "skill-evil").symlink_to(outside)

        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src):
            with self.assertRaises(SystemExit) as ctx:
                hydrate.hydrate_skills(self.dest)
        self.assertEqual(ctx.exception.code, 1)

    def test_rejects_invalid_or_traversal_alias_key(self):
        for bad_alias in ("../escape", "a/b", "a\\b", ".", ".."):
            with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src), mock.patch.object(
                hydrate, "SKILL_ALIASES", {bad_alias: "skill-global-swarm"}
            ):
                with self.assertRaises(SystemExit, msg=f"expected exit for {bad_alias!r}") as ctx:
                    hydrate.hydrate_skills(self.dest)
            self.assertEqual(ctx.exception.code, 1)

    def test_skips_alias_when_target_missing(self):
        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src), mock.patch.object(
            hydrate, "SKILL_ALIASES", {"ghost": "skill-does-not-exist"}
        ):
            hydrate.hydrate_skills(self.dest)
        self.assertFalse((self.dest / "ghost").is_symlink())
        self.assertFalse((self.dest / "ghost").exists())

    def test_prunes_broken_symlink(self):
        self.dest.mkdir(parents=True)
        broken = self.dest / "skill-dangling"
        broken.symlink_to("../../does/not/exist")
        self.assertTrue(broken.is_symlink())
        self.assertFalse(broken.exists())

        with mock.patch.object(hydrate, "SKILLS_DIR", self.skills_src):
            hydrate.hydrate_skills(self.dest)
        self.assertFalse(broken.is_symlink())


if __name__ == "__main__":
    unittest.main()
