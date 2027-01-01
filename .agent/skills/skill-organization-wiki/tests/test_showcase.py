import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import showcase
import svcmap

OK, BAD = [[True, 200, 0.1]] * 4, [[False, 500, 0.1]] * 4


def link(a, b, used=True):
    return {"from": a, "to": b, "setting": "X", "configured": "compose.yaml:1", "used": "src/a.go:7" if used else None}


def wiki(folder):
    names = ("web", "web-proxy", "orders", "payment", "kafka", "stats", "grafana")
    guess = [{"down": n, "connected": ["orders", "web"], "fails": ["orders"], "broken_sometimes": [],
              "shopper_actions_broken": ["POST /api/orders"]} for n in ("payment", "kafka")]
    data = {
        "service-map.json": {
            "commit": "abc", "services": {n: {"importance": None, "src": None} for n in names}, "soft": [],
            "connections": [link("web-proxy", "web"), link("web", "orders"), link("orders", "payment"),
                            link("orders", "kafka"), link("orders", "stats", used=False)],
            "actions": [{"name": "POST /api/orders", "calls": ["orders"], "sometimes": [], "route": "src/w.ts"}],
            "predictions": guess},
        "what-could-go-wrong.json": {"risks": [
            {"rule": "unconfirmed-messages", "service": "orders", "fix": "Wait",
             "what": "Messages can be lost </script><b>", "at": ["src/a.go:9"], "why": None,
             "customer_actions": ["POST /api/orders"]}]},
        "outages.json": {"(nothing)": {"POST /api/orders": OK}, "payment": {"POST /api/orders": BAD},
                         "kafka": {"POST /api/orders": OK}},
    }
    for name, body in data.items():
        (folder / name).write_text(json.dumps(body))
    (folder / "what-could-go-wrong.md").write_text("[a](https://example.com/o/r/blob/abc/src/a.go#L9)")


class Showcase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        wiki(self.dir)
        self.model = showcase.build(self.dir)

    def ask(self, question):
        return showcase.ask(self.model, question)

    def text(self, question):
        return " ".join(row["text"] for a in self.ask(question) for row in a["rows"])

    def test_outage_answer_follows_links_to_callers_of_callers(self):
        answer = self.ask("What breaks if payments stops?")[0]
        self.assertEqual(answer["hit"], ["orders", "web", "web-proxy"])
        self.assertIn("src/a.go:7", [at for row in answer["rows"] for at in row["at"]])

    def test_a_test_result_wins_over_a_prediction_and_both_are_shown(self):
        kafka = self.ask("what happens when kafka is down")[0]
        self.assertEqual(kafka["broken"], [])
        self.assertIn("kept working", self.text("what happens when kafka is down"))
        self.assertIn("Messages can be lost", self.text("what happens when kafka is down"))
        self.assertEqual(self.ask("what breaks if payment stops")[0]["broken"], ["POST /api/orders"])

    def test_a_loop_does_not_add_links_that_lead_away(self):
        edges = [link("web", "orders"), link("orders", "payment"), link("web", "robot"), link("robot", "web")]
        rows = [r["text"] for r in showcase.toward("payment", edges, {"web", "orders", "robot"})]
        self.assertEqual(rows, ["orders uses payment", "web uses orders", "robot uses web"])

    def test_map_puts_a_reader_beside_what_it_reads(self):
        depth = showcase.layers([link("web", "orders"), link("orders", "kafka"), link("books", "kafka")])
        self.assertEqual(depth, {"web": 0, "orders": 1, "kafka": 2, "books": 1})

    def test_direction_of_use(self):
        self.assertIn("payment", self.text("what does orders use?"))
        self.assertNotIn("web", self.text("what does orders use?"))
        self.assertIn("web", self.text("what uses orders?"))
        self.assertNotIn("payment", self.text("what uses orders?"))

    def test_longer_name_is_not_read_as_the_shorter_one(self):
        self.assertEqual([a["service"] for a in self.ask("tell me about web proxy")], ["web-proxy"])

    def test_unknown_is_said_and_never_guessed(self):
        for q in ("what breaks if inventory stops?", "what are the risks in inventory?", "hello", ""):
            self.assertEqual([a["basis"] for a in self.ask(q)], ["unknown"], q)
        self.assertIn("No link", self.text("what breaks if grafana stops"))
        self.assertEqual(self.ask("who owns orders")[0]["basis"], "unknown")

    def test_unconfirmed_link_is_marked(self):
        rows = [r for r in self.ask("what does orders use")[0]["rows"] if "stats" in r["text"]]
        self.assertEqual(rows[0]["basis"], "configured")

    def test_page_cannot_be_broken_out_of_and_loads_nothing(self):
        page = showcase.page(self.model)
        self.assertNotIn("</script><b>", page)
        self.assertNotIn("innerHTML", page)
        self.assertIn("default-src 'none'", page)

    def test_missing_map_stops_with_a_reason(self):
        (self.dir / "service-map.json").unlink()
        with self.assertRaises(SystemExit) as stop:
            showcase.build(self.dir)
        self.assertIn("service-map.json", str(stop.exception))

    def change(self, **more):
        path = self.dir / "service-map.json"
        path.write_text(json.dumps(json.loads(path.read_text()) | more))
        return showcase.build(self.dir)

    def test_service_name_cannot_reach_another_folder(self):
        (self.dir / "services").mkdir()
        (self.dir / "private").mkdir()
        (self.dir / "private/facts.json").write_text('{"is": "SECRETFACT"}')
        for name in ("../private", str(self.dir / "private"), "..", "a/b", "a\nb"):
            with self.assertRaises(SystemExit, msg=name):
                self.change(services={name: {}})
        compose = self.dir / "compose.yaml"
        compose.write_text("services:\n  ../../x:\n    image: a\n")
        with self.assertRaises(SystemExit):
            svcmap.services(self.dir, ["compose.yaml"], {})

    def test_links_go_only_to_the_repository_and_carry_no_login(self):
        for given, want in {
            "https://user:ghp_X@github.com/o/r.git": "https://github.com/o/r",
            "git@github.com:o/r.git": "https://github.com/o/r",
            "https://git.example.com:8443/o/r?token=x#y": "https://git.example.com:8443/o/r",
            "javascript:alert(1)//": "", "http://github.com/o/r": "", "/srv/git/r": "", "": "",
        }.items():
            self.assertEqual(svcmap.web(given), want)
        (self.dir / "decisions.md").write_text("https://evil.example/blob/abc/x")
        self.assertEqual(showcase.build(self.dir)["source"], "")
        self.assertEqual(showcase.build(self.dir, "https://github.com/o/r")["source"], "https://github.com/o/r/blob/abc/")

    def test_git_ignores_the_page_unless_someone_decided(self):
        wiki_dir, rule = self.dir / "app", self.dir / ".gitignore"
        wiki_dir.mkdir()
        rule.write_text("*.pyc\n")  # an ordinary rule file is not a decision about wikis
        showcase.keep_private(wiki_dir)
        self.assertIn("*", (wiki_dir / ".gitignore").read_text().splitlines())
        (wiki_dir / ".gitignore").unlink()
        rule.write_text("*\n!app/\n")
        showcase.keep_private(wiki_dir)
        self.assertFalse((wiki_dir / ".gitignore").exists())

    def test_title_cannot_pull_in_the_data(self):
        (self.dir / "start-here.md").write_text("# A {{data}} B")
        self.assertIn("<title>A {{data}} B</title>", showcase.page(showcase.build(self.dir)))

    def test_only_the_page_script_may_run(self):
        policy = re.search(r'Content-Security-Policy" content="([^"]+)"', showcase.page(self.model))[1]
        self.assertRegex(policy, r"script-src 'sha256-[\w+/]+=*'")
        for part in ("base-uri 'none'", "form-action 'none'"):
            self.assertIn(part, policy)

    def test_capital_letters_in_a_name(self):
        model = self.change(services={"OrderService": {}})
        self.assertEqual(showcase.ask(model, "about OrderService")[0]["service"], "OrderService")

    def test_who_uses_it_is_not_turned_around(self):
        for q in ("Does anything use payment?", "do other services call payment"):
            self.assertEqual(self.ask(q)[0]["title"], "What uses payment", q)
        self.assertEqual(self.ask("what does the orders service depend on")[0]["title"], "What orders uses")

    def test_a_prediction_the_outage_test_missed_is_still_shown(self):
        (self.dir / "outages.json").write_text(json.dumps({"payment": {"GET /api/home": OK}, "kafka": {}}))
        model = showcase.build(self.dir)
        for name in ("payment", "kafka"):
            found = model["answers"][name]["breaks"]
            self.assertEqual((found["basis"], found["broken"]), ("predicted", ["POST /api/orders"]), name)
            self.assertNotIn("All 0", found["rows"][0]["text"])

    def test_no_known_customer_actions_is_unknown_not_zero(self):
        model = self.change(actions=[], predictions=[])
        stops = {b["name"]: b["stops"] for b in model["board"]}
        self.assertEqual((stops["payment"], stops["stats"]), (1, None))  # payment was tested, stats was not
        self.assertIn("unknown", model["answers"]["stats"]["breaks"]["rows"][0]["text"])

    def test_no_services_stops_and_no_links_does_not(self):
        with self.assertRaises(SystemExit):
            self.change(services={})
        self.assertEqual(self.change(services={"a": {}}, connections=[])["layers"], {})

    def test_hundreds_of_services_with_loops_are_quick(self):
        names = [f"s{i}" for i in range(300)]
        edges = [link(a, names[(i * k + 1) % 300]) for i, a in enumerate(names) for k in range(1, 6)]
        start = time.monotonic()
        model = self.change(services={n: {} for n in names}, connections=edges, predictions=[])
        self.assertEqual(len(model["layers"]), 300)
        self.assertLess(time.monotonic() - start, 20)

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_page_and_terminal_give_the_same_answers(self):
        html = showcase.page(self.model)
        ask = re.search(r"function ask\(question\) \{.*?\n\}", html, re.S)[0]
        qs = ["biggest risks", "risks in inventory", "", "what breaks if payment and kafka stop"]
        qs += ["Does anything use orders?"]
        qs += [f"{q} web-proxy" for q in ("about", "who owns", "what uses", "risks in")] + ["what does web use"]
        code = f"const D = {json.dumps(self.model)};{ask};console.log(JSON.stringify({json.dumps(qs)}.map(ask)))"
        done = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(done.stdout), [self.ask(q) for q in qs])


if __name__ == "__main__":
    unittest.main()
