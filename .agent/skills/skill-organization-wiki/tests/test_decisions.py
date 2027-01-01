import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import decisions

REVIEW = Path(decisions.__file__).with_name("review.py")
SHIP = """package main
func Ship(ctx C) error {
\tctx, stop := context.WithTimeout(ctx, limit)
\t_, err := shipClient.ShipOrder(ctx, r)
\treturn err
}
"""
ACKS = "package main\nfunc Queue() {\n\tc.Producer.RequiredAcks = sarama.WaitForAll\n}\n"
FILES = {
    "a/go.mod": "module a\n",
    "a/main.go": SHIP,
    "a/queue.go": ACKS,
    "b/pom.xml": "",
    "b/Order.java": '@Entity\n@Table(name = "orders", schema = "sales")\nclass Order {}\n',
    "pb/s.proto": "service S { rpc ShipOrder(A) returns (B) {} }\n",
}


class Decisions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "r"
        self.root.mkdir()
        self.git("init", "-q")
        self.commit(FILES)

    def git(self, *a):
        cmd = ["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@example.com", *a]
        subprocess.run(cmd, check=True, capture_output=True)

    def commit(self, files):
        for f, t in files.items():
            (self.root / f).parent.mkdir(exist_ok=True)
            (self.root / f).write_text(t)
        self.git("add", ".")
        self.git("commit", "-qm", "change things")

    def review(self, *extra):
        cmd = [sys.executable, "-B", REVIEW, self.root, "HEAD~1..HEAD", *extra]
        done = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        return done.returncode, done.stdout

    def test_harmless_change_is_quiet(self):
        self.commit({"a/main.go": SHIP + "// tidy\n"})
        self.assertEqual(self.review("--fail"), (0, "## Architecture changes\n\nNone found by these rules.\n\n"))

    def test_bad_change_warns_and_drafts_a_record(self):
        loose = SHIP.replace("\tctx, stop := context.WithTimeout(ctx, limit)\n", "")
        loose += 'func Save() { db.Exec("INSERT INTO sales.orders (id) VALUES (1)") }\n'
        weak = ACKS.replace("\tc.P", "\t// Intentional: a broker restart hangs otherwise\n\tc.P").replace(
            "WaitForAll", "NoResponse"
        )
        self.commit({"a/main.go": loose, "a/queue.go": weak})
        folder = self.root.parent / "records"
        code, out = self.review("--fail", "--record", folder)
        self.assertEqual(code, 1)
        self.assertIn('the time limit on "ship order" was removed', out)
        self.assertIn("**a** and **b** now both use table `sales.orders`", out)
        self.assertIn("Messages lost in an outage", out)
        record = next(folder.glob("0001-*.md")).read_text()
        self.assertIn("> Intentional: a broker restart hangs otherwise", record)
        self.assertEqual(self.review()[0], 0)  # a warning unless asked to fail
        self.review("--record", folder)
        self.assertEqual(len(list(folder.iterdir())), 2)  # never overwritten

    def test_missing_reason_is_left_to_the_author(self):
        self.commit({"a/queue.go": ACKS.replace("WaitForAll", "NoResponse")})
        self.assertIn("Reason not recorded", self.review()[1])

    def test_tables_from_sql_and_classes_but_not_from_prose(self):
        text = {
            "x.py": "# select the best from others\nq = 'select a from Stock.items where b'\n",
            "Y.java": "@Entity\nclass OrderLine {}",
        }
        self.assertEqual(decisions.tables(text.get, text), {"stock.items": "x.py:2", "order_line": "Y.java:1"})
        self.assertFalse(decisions.same("sales.orders", "stock.orders"))
        self.assertTrue(decisions.same("orders", "stock.orders"))


if __name__ == "__main__":
    unittest.main()
