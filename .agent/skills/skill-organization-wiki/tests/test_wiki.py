import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import wiki

FILES = {
    "src/front/gw.ts": "const a = 1;\nfetch(`${SHIP_ADDR}/get-quote`);\nclient.placeOrder(x);\n",
    "src/ship/main.rs": '// one\n\n#[post("/get-quote")]\nfn q() {}\n',
    "src/ship/build/generated/x.pb.cc": "OrderService::Service\n",
    "src/order/main.go": "package main\npb.RegisterOrderServiceServer(s, x)\n",
    "src/order/main_test.go": 'x.Post("/get-quote")\n',
    "pb/demo.proto": "service OrderService {\n  rpc PlaceOrder(A) returns (B) {}\n}\n"
    "service ShipService {\n  rpc GetQuote(A) returns (B) {}\n}\n",
    "compose.yaml": "services:\n  ship:\n    image: x\n",
    ".github/CODEOWNERS": "# all\n* @team\n",
}


def conn(a, b):
    return {"from": a, "to": b, "setting": "X_ADDR", "configured": "compose.yaml:2", "used": "compose.yaml:3"}


class WikiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name) / "r"
        for f, t in FILES.items():
            (root / f).parent.mkdir(parents=True, exist_ok=True)
            (root / f).write_text(t)
        git = ["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@example.com"]
        remote = ["remote", "add", "origin", "https://example.com/r.git"]
        for a in (["init", "-q"], remote, ["add", "."], ["commit", "-qm", "x"]):
            subprocess.run([*git, *a], check=True, capture_output=True)
        self.repo, self.out = wiki.Repo(root), Path(self.tmp.name) / "w"
        self.out.mkdir()
        svc = {n: {"importance": "low", "src": f"src/{n}"} for n in ("front", "ship", "order")}
        buy = {"name": "POST /buy"}
        self.map = {"commit": self.repo.commit, "files": ["compose.yaml"], "services": svc}
        self.map |= {"soft": [], "actions": [buy]}
        self.map["connections"] = [conn("front", "ship"), conn("front", "order"), conn("order", "ship")]
        self.map["predictions"] = [{"down": "ship", "shopper_actions_broken": ["POST /buy"]}]
        self.journeys = [{"id": "buy", "name": "Buy", "action": "POST /buy", "entry": "order"}]

    def build(self, only=()):
        (self.out / "service-map.json").write_text(json.dumps(self.map))
        (self.out / "service-map.md").write_text("map")
        w = wiki.Wiki(self.repo, self.out, self.journeys)
        w.write("T", only)
        return w

    def page(self, x):
        return (self.out / "services" / x / "page.md").read_text()

    def test_service_name_in_an_old_map_cannot_write_to_another_folder(self):
        away = Path(self.tmp.name) / "away"
        for name in ("../../away", str(away)):
            (self.out / "services").mkdir(exist_ok=True)
            self.map["services"] = {name: {"importance": "low", "src": "src/ship"}}
            self.map |= {"connections": [], "predictions": [], "actions": []}
            self.journeys = []
            with self.subTest(name), self.assertRaises(SystemExit) as stop:
                self.build()
            self.assertFalse(away.exists(), name)
            self.assertIn("is not a service name", str(stop.exception))

    def test_offers_ignore_generated_code_and_cite_the_exact_line(self):
        w = self.build()
        got = [(o["name"], o["at"]) for o in w.facts["ship"]["offers"]]
        self.assertEqual(got, [("POST /get-quote", "src/ship/main.rs:3")])
        self.assertEqual([o["name"] for o in w.facts["order"]["offers"]], ["OrderService.PlaceOrder"])

    def test_finds_calls_in_templates_and_lower_case_but_not_in_tests(self):
        w = self.build()
        front, order, ship = (w.facts[x] for x in ("front", "order", "ship"))
        self.assertEqual(wiki.uses(self.repo, front, ship)[0]["at"], "src/front/gw.ts:2")
        self.assertEqual(wiki.uses(self.repo, front, order)[0]["at"], "src/front/gw.ts:3")
        self.assertEqual(wiki.uses(self.repo, order, ship), [])
        self.assertTrue(any("order is connected to it, but no call" in g for g in w.gaps("ship")))
        self.assertFalse(any("front is connected" in g for g in w.gaps("ship")))

    def test_contract_mismatch_and_shared_owner_are_gaps(self):
        gaps = " ".join(self.build().gaps("ship"))
        self.assertIn("gRPC `ShipService`", gaps)
        self.assertIn("Everything unclaimed falls to @team", gaps)
        self.assertNotIn("as gRPC", " ".join(self.build().gaps("order")))

    def test_people_notes_survive_a_rebuild(self):
        self.build()
        p = self.out / "services/ship/notes.yaml"
        p.write_text("purpose: Ships things\nnotes: [{text: odd, basis: ai-suggestion}]\n")
        before = p.read_bytes()
        self.build()
        self.assertEqual(p.read_bytes(), before)
        self.assertIn("**Ships things**", self.page("ship"))
        self.assertIn("AI suggestion, unconfirmed:** odd", self.page("ship"))

    def test_bad_notes_wrong_commit_and_broken_links_are_refused(self):
        self.build()
        p = self.out / "services/ship/notes.yaml"
        p.write_text("notes: [{text: x, basis: rumour}]\n")
        with self.assertRaises(SystemExit):
            self.build()
        p.write_text('notes: [{text: x, basis: person, evidence: "src/ship/main.rs:1", text_at_line: gone}]\n')
        with self.assertRaises(SystemExit):
            self.build()
        p.write_text("")
        self.build()
        self.assertEqual(wiki.broken_links(self.repo, self.out)[1], [])
        page = self.out / "services/ship/page.md"
        past_the_end = f"{self.repo.url}/blob/{self.repo.commit}/src/ship/main.rs#L99"
        page.write_text(self.page("ship") + f"[a]({past_the_end}) [b](../no/page.md)")
        self.assertEqual(len(wiki.broken_links(self.repo, self.out)[1]), 2)
        self.map["commit"] = "0" * 40
        with self.assertRaises(SystemExit):
            self.build()

    def test_a_test_result_overrides_the_prediction(self):
        ok = [[True, 200, 0.1]]
        (self.out / "outages.json").write_text(json.dumps({"ship": {"POST /buy": ok}}))
        w = self.build()
        self.assertIn("no shopper action (seen in an outage test)", self.page("ship"))
        self.assertTrue(any("disagreed" in g for g in w.gaps("ship")))
        self.assertIn("| [ship](../services/ship/page.md) | no |", (self.out / "journeys/buy.md").read_text())


    def test_an_image_gets_a_page_and_no_invented_prediction(self):
        root = self.repo.root
        (root / ".env").write_text("DB_IMAGE=postgres:19.0@sha256:abc\n")
        row = "  db:\n    image: ${DB_IMAGE}\n    deploy:\n      resources:\n        limits:\n          memory: 80M\n"
        with (root / "compose.yaml").open("a") as f:
            f.write(row)
        git = ["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@example.com"]
        for a in (["add", "."], ["commit", "-qm", "y"]):
            subprocess.run([*git, *a], check=True, capture_output=True)
        self.repo = wiki.Repo(root)
        self.map["commit"] = self.repo.commit
        self.map["services"]["db"] = {"importance": None, "src": None}
        self.build()
        page = self.page("db")
        self.assertIn("| Runs on | postgres:19.0 | [compose.yaml:5]", page)
        self.assertIn("| Memory limit | 80M |", page)
        self.assertIn("Not worked out", page)
        self.assertNotIn("predicted from code", page)
        self.assertIn("- No health check", page)
        self.assertIn("No prediction: nothing on the map calls it", self.page("front"))
        self.assertIn("[db](services/db/page.md)", (self.out / "start-here.md").read_text())
        self.assertEqual(wiki.broken_links(self.repo, self.out)[1], [])


if __name__ == "__main__":
    unittest.main()
