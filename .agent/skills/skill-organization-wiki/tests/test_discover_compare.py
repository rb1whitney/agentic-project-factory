import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare
import connections
import deploy
import discover
import fixture
import refresh
import snapshot

ORDERS, PLATFORM = "projects/orders", "projects/platform"
TOOLS = shutil.which("helm") and shutil.which("kubectl")
if os.environ.get("CI") and not TOOLS:
    raise SystemExit("CI must have helm and kubectl, or these tests would pass by skipping")


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.root)
        fixture.both(self.root)

    def found(self):
        return discover.discover(self.root, ORDERS, [PLATFORM])

    def databases(self, data):
        return {f"{r['route']} {r['environment']}": deploy.database(r)["provider"] for r in data["deployments"]}


class Discover(Base):
    def test_every_route_is_found(self):
        spec = self.found()
        self.assertEqual([r["kind"] for r in spec["routes"]], ["crossplane", "helm", "kustomize"])
        self.assertEqual(spec["routes"][1]["values"], {"chart defaults": [], "local": ["chart/values-local.yaml"]})
        kustomize = spec["routes"][2]
        self.assertEqual((kustomize["choices"], kustomize["variable"], kustomize["base"]),
                         ("workspaces/{cloud}/envs/*.tfvars", "components", "base/shop"))
        self.assertEqual(kustomize["overlays"], {"local": "overlays/local"})
        self.assertNotIn("check_by_hand", spec)

    def test_examples_are_questioned_when_nothing_chooses_components(self):
        shutil.rmtree(self.root / PLATFORM / "workspaces")
        self.assertIn("only examples?", " ".join(self.found()["check_by_hand"]))

    def test_a_platform_without_the_app_is_reported(self):
        fixture.commit(self.root / "projects/other", {"README.md": "x"})
        spec = discover.discover(self.root, ORDERS, ["projects/other"])
        self.assertIn("projects/other: no Kustomize overlay", spec["check_by_hand"][0])

    def test_no_spring_app_stops(self):
        with self.assertRaises(SystemExit):
            discover.discover(self.root, PLATFORM)


@unittest.skipUnless(TOOLS, "needs helm and kubectl")
class Environments(Base):
    def test_found_routes_give_the_right_database_everywhere(self):
        self.assertEqual(self.databases(deploy.read_commits(self.found(), self.root)), {
            "Crossplane aws": "AWS RDS (postgres)", "Helm release.yaml": "set by db-conn Secret",
            "Helm chart defaults": "H2, in memory",
            "Helm local": "orders-db, not defined in these files", "Kustomize local": "orders-db, in the cluster",
            "Kustomize aws dev": "orders-db, in the cluster", "Kustomize aws prod": "H2, in memory"})

    def test_loose_edits_are_not_read(self):
        spec = self.found()
        fixture.write(self.root / PLATFORM, {"workspaces/aws/envs/prod.tfvars": 'components = ["postgres"]\n'})
        self.assertEqual(self.databases(deploy.read_commits(spec, self.root))["Kustomize aws prod"], "H2, in memory")


@unittest.skipUnless(TOOLS, "needs helm and kubectl")
class Compare(Base):
    def run_it(self, files, *flags, repo=PLATFORM):
        (self.root / "d.yaml").write_text(yaml.safe_dump(self.found()))
        base = fixture.git(self.root / repo, "rev-parse", "HEAD")
        head = fixture.commit(self.root / repo, files)
        argv = ["compare.py", "d.yaml", "--change", f"{repo}={base}..{head}", *flags]
        out = io.StringIO()
        with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out):
            code = compare.main()
        return code, out.getvalue()

    def test_losing_the_database_fails(self):
        code, text = self.run_it({"workspaces/aws/envs/dev.tfvars": 'components = ["small"]\n'}, "--fail")
        self.assertEqual(code, 1)
        self.assertIn("| Kustomize aws dev | spring.datasource.url | orders-db, in the cluster | "
                      "**worse:** H2, in memory |", text)
        self.assertNotIn("aws prod", text)

    def test_gaining_one_passes(self):
        code, text = self.run_it({"workspaces/aws/envs/prod.tfvars": 'components = ["small", "postgres"]\n'}, "--fail")
        self.assertEqual(code, 0)
        self.assertIn("| H2, in memory | orders-db, in the cluster |", text)
        self.assertNotIn("worse", text)

    def test_a_new_environment_in_memory_fails(self):
        code, text = self.run_it({"workspaces/aws/envs/test.tfvars": 'components = ["small"]\n'}, "--fail")
        self.assertEqual(code, 1)
        self.assertIn("No lasting database in new environments:** Kustomize aws test", text)

    def test_unrelated_change_says_nothing(self):
        code, text = self.run_it({"README.md": "hello\n"}, "--fail")
        self.assertEqual(code, 0)
        self.assertIn("Nothing: it connects to the same things", text)

    def test_app_change_reports_the_build_and_new_warnings(self):
        pom = "<project>\n<dependency>org.springframework.kafka</dependency>\n</project>\n"
        files = {"pom.xml": pom, "chart/values.yaml": "profile: pg\nhost: ''\nurl: ''\n"}
        code, text = self.run_it(files, repo=ORDERS)
        self.assertEqual(code, 0)
        self.assertIn("added Kafka (messaging), removed PostgreSQL (database driver)", text)
        self.assertIn("points at localhost because no host is set", text)

    def test_a_repository_the_app_does_not_use_stops(self):
        fixture.commit(self.root / "projects/other", {"README.md": "x"})
        with self.assertRaises(SystemExit) as stop:
            self.run_it({"README.md": "y"}, repo="projects/other")
        self.assertIn("does not use projects/other", str(stop.exception))


class Snapshot(Base):
    def test_the_original_is_untouched_and_bad_input_stops(self):
        repo = self.root / ORDERS
        (repo / "loose.txt").write_text("x")
        before = fixture.git(repo, "status", "--porcelain"), fixture.git(repo, "branch", "-a")
        with snapshot.many(self.root, {ORDERS: "HEAD"}) as (copy, commits):
            self.assertFalse((copy / ORDERS / "loose.txt").exists())
            self.assertEqual(commits[ORDERS], fixture.git(repo, "rev-parse", "HEAD"))
        self.assertEqual(before, (fixture.git(repo, "status", "--porcelain"), fixture.git(repo, "branch", "-a")))
        for bad in ({ORDERS: "no-such-ref"}, {ORDERS: "--upload-pack=x"}, {"../outside": "HEAD"}, {"/etc": "HEAD"}):
            with self.assertRaises(SystemExit), snapshot.many(self.root, bad):
                pass


class Connections(unittest.TestCase):
    def test_sources_are_merged_and_the_basis_is_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            wiki = Path(tmp)
            use = {"kind": "managed", "provider": "AWS RDS", "where": "a.yml:3"}
            memory = {"kind": "memory", "provider": "H2, in memory", "where": "a.yml:9"}
            rows = [{"route": "Helm", "environment": "prod", "uses": [use]},
                    {"route": "Helm", "environment": "dev", "uses": [memory]}]
            env = {"app": "orders", "deployments": rows, "commits": {"r": "abc"}, "source_repo": "r"}
            link = {"from": "cart", "to": "stock"}
            files = {"orders/environments.json": env, "shop/observed.json": [["cart", "stock", 4]],
                     "shop/inferred.json": {"commit": "d", "connections": [
                         {**link, "evidence": {"setting": "c.go:1"}}]},
                     "shop/service-map.json": {"commit": "d", "connections": [
                         {**link, "used": "c.go:2", "configured": "compose.yaml:5"}]}}
            fixture.write(wiki, {k: json.dumps(v) for k, v in files.items()})
            found = connections.collect(wiki)
            self.assertEqual(len([r for r in found if r["from"] == "cart"]), 3)
            self.assertNotIn("H2, in memory", [r["to"] for r in found])
            text = connections.page(found)
            self.assertIn("| shop | cart | stock | all | seen in traffic, configured and used in code, "
                          "inferred from code | `c.go:2` |", text)
            self.assertIn("| orders | orders | AWS RDS | Helm prod | deployment files | `a.yml:3` |", text)


@unittest.skipUnless(TOOLS, "needs helm and kubectl")
class Refresh(Base):
    def test_answers_survive_and_one_failure_does_not_hide_the_rest(self):
        wiki = self.root / "docs/organization-wiki"
        wiki.mkdir(parents=True)
        good = {"name": "orders", "repo": ORDERS, "platform": {PLATFORM: "HEAD"}}
        (wiki / "wiki.yaml").write_text(yaml.safe_dump({"systems": [{"name": "gone", "repo": "projects/gone"}, good]}))
        with mock.patch.object(sys, "argv", ["refresh.py"]):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as stop:
                refresh.main()
            self.assertIn("1 of 2 failed: gone", str(stop.exception))
            self.assertIn("Kustomize aws prod", (wiki / "connections.md").read_text() + (
                wiki / "orders/environments.md").read_text().replace("| Kustomize | aws prod |", "Kustomize aws prod"))
            self.assertTrue((wiki / "orders/README.md").exists())
            self.assertEqual((wiki / ".gitignore").read_text(), "*\n!.gitignore\n")
            own = wiki / "orders/deployments.yaml"
            edited = own.read_text().replace("name: Helm\n", "name: Chart\n")
            own.write_text(edited)
            (wiki / "orders/owner.yaml").write_text("business_owner: Ada\n")
            with contextlib.redirect_stdout(out), self.assertRaises(SystemExit):
                refresh.main()
        self.assertEqual(own.read_text(), edited)
        self.assertEqual((wiki / "orders/owner.yaml").read_text(), "business_owner: Ada\n")
        self.assertIn("| Chart | chart defaults |", (wiki / "orders/environments.md").read_text())


if __name__ == "__main__":
    unittest.main()
