"""Preserve mode in scripts/sap/compile_corpus.upgrade_agent_yaml keeps hand-authored agents intact."""
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts.sap.compile_corpus import upgrade_agent_yaml

SPEC = {
    "contract_id": "workspace-artifact-sync-gate",
    "preserve": True,
    "skills": ["skill-claude-workspace-sync"],
    "trigger": "sync",
    "required": {"action": "string"},
    "output": {"sync_state": "string"},
    "templates": ["echo ok | bin/rtk"],
}


def _agent(prompt: str) -> dict:
    return {
        "version": "2.2", "name": "demo-agent", "description": "d", "tier": "fast",
        "capabilities": ["read"], "skills": [],
        "contract": {"trigger": "mine", "side_effects": {"filesystem": "writes X", "network": "Drive via DMZ"}},
        "prompt": prompt,
    }


class TestPreserveMode(unittest.TestCase):
    def _run(self, prompt: str) -> dict:
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "demo-agent.yaml"
            f.write_text(yaml.safe_dump(_agent(prompt)), encoding="utf-8")
            upgrade_agent_yaml(f, SPEC)
            first = f.read_text(encoding="utf-8")
            upgrade_agent_yaml(f, SPEC)
            self.assertEqual(first, f.read_text(encoding="utf-8"), "second compile must be byte-identical")
            return yaml.safe_load(first)

    def test_contract_and_body_kept_with_h1(self):
        out = self._run("# Title\n## Rules\nKeep me\n")
        self.assertEqual(out["contract"]["trigger"], "mine")
        self.assertIn("Keep me", out["prompt"])
        self.assertEqual(out["prompt"].count("SAP_BUNDLE_START"), 1)

    def test_no_h1_keeps_first_body_line(self):
        out = self._run("First body line\nSecond\n")
        self.assertIn("First body line", out["prompt"])

    def test_side_effects_come_from_agent_contract(self):
        out = self._run("# Title\nbody\n")
        self.assertIn("writes X", out["prompt"])
        self.assertIn("Drive via DMZ", out["prompt"])
        self.assertNotIn("read-only agent", out["prompt"])


if __name__ == "__main__":
    unittest.main()
