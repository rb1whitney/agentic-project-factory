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


if __name__ == "__main__":
    unittest.main()
