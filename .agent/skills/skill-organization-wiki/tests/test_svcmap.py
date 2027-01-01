import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import svcmap

PAIRS = ("frontend", "checkout"), ("checkout", "payment"), ("checkout", "email"), ("payment", "db")
E = [{"from": a, "to": b} for a, b in PAIRS]
TRIPS = [
    {"name": "buy", "calls": ["checkout"], "sometimes": []},
    {"name": "browse", "calls": ["catalog"], "sometimes": ["currency"]},
]


class SvcMap(unittest.TestCase):
    def test_failure_spreads_to_callers_of_callers(self):
        self.assertEqual(svcmap.affected(E, "db"), {"payment", "checkout", "frontend"})
        self.assertEqual(svcmap.broken_actions(TRIPS, E, "db", ()), (["buy"], []))

    def test_tolerated_failure_stops_there(self):
        soft = {("checkout", "email")}
        self.assertEqual(svcmap.affected(E, "email", soft), set())
        self.assertEqual(svcmap.broken_actions(TRIPS, E, "email", soft), ([], []))
        self.assertEqual(svcmap.broken_actions(TRIPS, E, "email", ()), (["buy"], []))

    def test_frontend_down_breaks_everything_and_conditions_are_kept_apart(self):
        self.assertEqual(svcmap.broken_actions(TRIPS, E, "frontend", ())[0], ["buy", "browse"])
        self.assertEqual(svcmap.broken_actions(TRIPS, E, "currency", ()), ([], ["browse"]))

    def test_handler_keeps_only_the_verb_asked_for(self):
        t = "import A from './a';\nimport B from './b';\n"
        t += "switch (m) {\n case 'GET': {\n A.x(); }\n case 'POST': {\n B.y(); }\n}"
        self.assertIn("./a", svcmap.handler(t, "GET"))
        self.assertNotIn("./b", svcmap.handler(t, "GET"))

    def test_stale_note_stops_the_build(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "f.go").write_text("one\ntwo\n")
            svcmap.quoted(Path(d), {"evidence": "f.go:2", "text": "two"})
            for bad in ({"evidence": "f.go:1", "text": "two"}, {"evidence": "f.go:9", "text": "two"}):
                with self.assertRaises(SystemExit):
                    svcmap.quoted(Path(d), bad)


if __name__ == "__main__":
    unittest.main()
