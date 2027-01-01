"""Each guard is shown failing on bad input as well as passing on good input."""

import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import extract  # noqa: E402
import gate  # noqa: E402

ARGO = """apiVersion: argoproj.io/v1alpha1
kind: Application
metadata: {name: demo}
spec:
  source:
    targetRevision: v1.0.0
    path: helm/demo
    helm:
      valueFiles:
      - values.yaml
"""
APP = """spring:
  config:
    activate:
      on-profile: h2
spring.datasource:
  url: jdbc:h2:mem:x
---
spring:
  config:
    activate:
      on-profile: postgres
spring.datasource:
  url: jdbc:postgresql://db/x
"""
CTRL = """package x;
@RestController
@RequestMapping("/a")
public class AController {
  private BService b;
  @GetMapping("/real") public String real() { return b.go(); }
  @GetMapping("/fake") public Map fake() { m.put("grade", "A+"); m.put("ok", true); return m; }
}
"""
SVC = "package x;\n@Service\npublic class BService {\n  public String go() { return repo.find(); }\n}\n"


def git(tmp, *a):
    who = ["-c", "user.name=T", "-c", "user.email=t@example.com"]
    subprocess.run(["git", "-C", tmp, *who, *a], check=True, capture_output=True)


def repo(tmp, profile="h2", readme="# Demo\n", argo=ARGO):
    files = {
        "argocd/app.yaml": argo,
        "helm/demo/values.yaml": "replicaCount: 2\nimage:\n  repository: reg.example/demo\nenv:\n"
        f'  spring_profiles_active: "{profile}"\n',
        "src/main/resources/application.yml": APP,
        "src/main/java/x/AController.java": CTRL,
        "src/main/java/x/BService.java": SVC,
        "README.md": readme,
        "conf/dev.tfvars": 'db_password = "hunter2-not-real"\n',
    }
    for f, t in files.items():
        p = Path(tmp) / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    git(tmp, "init", "-q"), git(tmp, "add", "-A"), git(tmp, "commit", "-qm", "feat: start")
    return extract.build(
        tmp,
        "demo",
        {
            "commit": subprocess.check_output(["git", "-C", tmp, "rev-parse", "HEAD"], text=True).strip(),
            "status": {},
            "findings": [],
        },
    )


class Rules(unittest.TestCase):
    def risks(self, **k):
        with tempfile.TemporaryDirectory() as t:
            return {x["id"]: x for x in repo(t, **k)[1].d["risks"]}

    def test_in_memory_database_fires_only_for_the_in_memory_profile(self):
        self.assertIn("in-memory-production", self.risks(profile="h2,dev"))
        self.assertNotIn("in-memory-production", self.risks(profile="postgres"))

    def test_inline_argo_override_is_respected(self):
        for extra in (
            "      valuesObject: {env: {spring_profiles_active: postgres}}\n",
            "      values: |\n        env: {spring_profiles_active: postgres}\n",
            "      parameters: [{name: env.spring_profiles_active, value: postgres}]\n",
        ):
            self.assertNotIn("in-memory-production", self.risks(argo=ARGO + extra), extra)
        self.assertIn(
            "in-memory-production", self.risks(argo=ARGO + "      parameters: [{name: replicaCount, value: '3'}]\n")
        )

    def test_document_outside_the_repository_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            repo(t)
            for bad in ("/etc/hosts", "../../x.md", ".env"):
                with self.assertRaises(SystemExit):
                    extract.build(t, "demo", None, [bad])

    def test_fixed_answer_endpoint_is_flagged_and_real_one_is_not(self):
        r = self.risks()
        self.assertIn("placeholder-a-fake", r)
        self.assertNotIn("placeholder-a-real", r)

    def test_unsupported_claim_is_flagged(self):
        self.assertIn("docs-drift", self.risks(readme="Runs on Kafka.\n"))
        self.assertNotIn("docs-drift", self.risks(readme="Runs on a laptop.\n"))

    def test_password_is_reported_without_its_value(self):
        with tempfile.TemporaryDirectory() as t:
            d = repo(t)[1].d
        self.assertIn("password-in-config", [x["id"] for x in d["risks"]])
        self.assertNotIn("hunter2", str(d))

    def test_scan_of_another_commit_is_refused(self):
        with tempfile.TemporaryDirectory() as t:
            repo(t)
            with self.assertRaises(SystemExit):
                extract.build(t, "demo", {"commit": "0" * 40, "status": {}, "findings": []})

    def test_submodule_entry_does_not_stop_the_build(self):
        with tempfile.TemporaryDirectory() as t:
            repo(t)
            (
                git(t, "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},vendor.tf"),
                git(t, "commit", "-qm", "chore: sub"),
            )
            self.assertNotIn("vendor.tf", extract.build(t, "demo")[0].files)


class Gates(unittest.TestCase):
    good = {
        "nodes": [{"id": "a", "basis": "measured", "evidence": [{"path": "f", "line": 1}]}],
        "edges": [],
        "risks": [],
        "metrics": {"n": {"value": 1, "basis": "measured", "method": "count"}},
    }
    lines = staticmethod(lambda p: {"f": 3}.get(p))

    def broken(self, change):
        d = copy.deepcopy(self.good)
        change(d)
        return " ".join(gate.check_model(d, self.lines))

    def test_good_model_passes(self):
        self.assertEqual(gate.check_model(self.good, self.lines), [])

    def test_bad_models_are_refused(self):
        def ev(d, **k):
            d["nodes"][0]["evidence"][0].update(k)

        self.assertIn("no evidence", self.broken(lambda d: d["nodes"][0].update(evidence=[])))
        self.assertIn("no line 9", self.broken(lambda d: ev(d, line=9)))
        self.assertIn("no such file", self.broken(lambda d: ev(d, path="gone")))
        self.assertIn(
            "missing zz",
            self.broken(
                lambda d: d["edges"].append(
                    {"src": "a", "rel": "contains", "dst": "zz", "basis": "assumed", "evidence": []}
                )
            ),
        )
        self.assertIn(
            "currency",
            self.broken(lambda d: d["metrics"].update(run_cost={"value": 5, "basis": "declared", "method": "owner"})),
        )
        self.assertIn(
            "currency",
            self.broken(
                lambda d: d["metrics"].update(
                    annual_total={"value": 5, "unit": "money", "basis": "declared", "method": "owner"}
                )
            ),
        )
        self.assertIn("no line 0", self.broken(lambda d: ev(d, line=0)))
        self.assertIn("no line 1", " ".join(gate.check_model(self.good, lambda p: 0)))

    def test_report_must_cite_real_facts_and_numbers(self):
        f = {"F1": "5 endpoints work"}
        self.assertEqual(gate.check_report("# Title\n\nWe have 5 endpoints [F1]\n", f), [])
        self.assertIn("no fact cited", gate.check_report("All is well.", f)[0])
        self.assertIn("no such fact F9", gate.check_report("Fine [F9]", f)[0])
        self.assertIn("no fact cited", gate.check_report("# Revenue is $999M", f)[0])
        two = {"F1": "5 endpoints", "F2": "2 risks"}
        self.assertEqual(gate.check_report("5 endpoints [F1] and 2 risks [F2]", two), [])
        self.assertIn("numbers not in", gate.check_report("2 endpoints [F1] and 5 risks [F2]", two)[0])
        self.assertIn("numbers not in", gate.check_report("We have 7 endpoints [F1]", f)[0])


if __name__ == "__main__":
    unittest.main()
