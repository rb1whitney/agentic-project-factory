"""Offline unit tests for temporal_fleet.py using a stub temporal binary."""

import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "temporal_fleet.py"

STUB_TEMPORAL = """#!/usr/bin/env python3
import json, os, sys
log = os.environ["TEMPORAL_CALLS"]
with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
mode = os.environ.get("STUB_MODE", "ok")
if mode == "empty_describe" and "describe" in sys.argv:
    sys.exit(0)
if mode == "fail_execute" and "execute" in sys.argv:
    print("context deadline exceeded", file=sys.stderr)
    sys.exit(1)
if "describe" in sys.argv:
    wf_id = sys.argv[sys.argv.index("--workflow-id") + 1]
    print(json.dumps({"workflowExecutionInfo": {"execution": {"workflowId": wf_id}}}))
sys.exit(0)
"""


class TestTemporalFleet(unittest.TestCase):
    def _run(self, args: list[str], stub_mode: str = "ok") -> tuple[subprocess.CompletedProcess, list[list[str]]]:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            stub = tdir / "temporal"
            stub.write_text(STUB_TEMPORAL, encoding="utf-8")
            stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
            calls_file = tdir / "calls.jsonl"
            env = {
                **os.environ,
                "PATH": f"{tdir}:{os.environ.get('PATH', '')}",
                "TEMPORAL_CALLS": str(calls_file),
                "STUB_MODE": stub_mode,
            }
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--mode", "local", *args],
                env=env,
                capture_output=True,
                text=True,
            )
            calls = (
                [json.loads(line) for line in calls_file.read_text(encoding="utf-8").splitlines() if line]
                if calls_file.exists()
                else []
            )
            return proc, calls

    def test_smoke_rejects_empty_describe_stub(self):
        proc, _ = self._run(["smoke", "--workflow-id", "smoke-1"], stub_mode="empty_describe")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("did not confirm workflow 'smoke-1'", proc.stderr)

    def test_smoke_server_only_reports_no_worker_checked(self):
        proc, calls = self._run(["smoke", "--workflow-id", "smoke-2"], stub_mode="ok")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("no worker checked", proc.stdout)
        self.assertNotIn("completed and cleaned up", proc.stdout)
        self.assertTrue(any(c[:2] == ["workflow", "terminate"] for c in calls))

    def test_smoke_require_completion_runs_workflow_execute(self):
        proc, calls = self._run(["smoke", "--workflow-id", "smoke-3", "--require-completion"], stub_mode="fail_execute")
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(any(c[:2] == ["workflow", "execute"] for c in calls))
        self.assertFalse(any(c[:2] == ["workflow", "terminate"] for c in calls))

    def test_workflow_history_maps_to_show(self):
        proc, calls = self._run(["workflow", "history", "-w", "wf-123"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(calls[0][:2], ["workflow", "show"])
        self.assertIn("--workflow-id", calls[0])

    def test_workflow_update_maps_to_update_execute(self):
        proc, calls = self._run(["workflow", "update", "-w", "wf-123", "--name", "approve"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(calls[0][:3], ["workflow", "update", "execute"])
        self.assertIn("--workflow-id", calls[0])
        self.assertIn("--name", calls[0])

    def test_down_preserves_namespace_and_includes_project_tfvars(self):
        proc, _ = self._run(["down", "--include-infra"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("kubectl delete -k gitops-platform/fleet/apps/temporal-fleet/", proc.stdout)
        self.assertIn("worker-deployment.yaml", proc.stdout)
        self.assertIn("-var-file=../../config/project.tfvars", proc.stdout)

    def test_up_includes_project_tfvars_and_render_platform_values(self):
        proc, _ = self._run(["up"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("-var-file=../../config/project.tfvars", proc.stdout)
        self.assertIn("render_platform_values.sh gcp", proc.stdout)


if __name__ == "__main__":
    unittest.main()
