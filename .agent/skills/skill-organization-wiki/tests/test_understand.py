import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import risks
import understand
import wiki

FILES = {
    "src/web/api.ts": (
        "const handler = async ({ method }) => {\n"
        "  switch (method) {\n"
        "    case 'GET': {\n"
        "      await ShopGateway.look(1);\n"
        "    }\n"
        "    case 'POST': {\n"
        "      await ShopGateway.buy(1);\n"
        "    }\n"
        "  }\n"
        "};\n"
    ),
    "src/web/Shop.gateway.ts": (
        "const ShopGateway = () => ({\n"
        "  buy(x) { return new Promise((a, b) => client.placeOrder(x)); },\n"
        "  look(x) { return client.getOrder(x); },\n"
        "});\n"
    ),
    "src/web/package.json": ('{"dependencies": {"next": "^15.1.0"}}\n'),
    "src/order/main.go": (
        "package main\n"
        "func main() { pb.RegisterOrderServiceServer(s, x) }\n"
        "func (s *o) PlaceOrder(ctx C) error {\n"
        "\tensureDb()\n"
        "\tdb.ExecContext(ctx, q)\n"
        "\tcs.producer.Input() <- m\n"
        "\treturn nil\n"
        "}\n"
        "func (s *o) GetOrder(ctx C) error { return db.QueryContext(ctx, q) }\n"
        "func ensureDb() { db.QueryContext(ctx, one) }\n"
    ),
    "src/order/go.mod": ("module x\n\ngo 1.26\n\nrequire (\n\tgoogle.golang.org/grpc v1.85.0\n)\n"),
    "src/books/Reader.java": ("class Reader {\n  void handle(Order o) { orderRepository.save(o); }\n}\n"),
    "pb/shop.proto": (
        "service OrderService {\n  rpc PlaceOrder(A) returns (B) {}\n  rpc GetOrder(A) returns (B) {}\n}\n"
    ),
    "compose.yaml": ("services:\n  db:\n    image: postgres:19.0\n  events:\n    image: kafka:4\n"),
}


class Understand(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for f, t in FILES.items():
            (self.root / f).parent.mkdir(parents=True, exist_ok=True)
            (self.root / f).write_text(t)
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://example.com/r.git")
        self.commit()
        self.links = [
            {"from": a, "to": b, "used": "x:1", "configured": "x:1", "setting": "X"}
            for a, b in (("web", "order"), ("order", "db"), ("order", "events"), ("books", "events"), ("books", "db"))
        ]

    def git(self, *a):
        cmd = ["git", "-C", self.root, "-c", "user.name=t", "-c", "user.email=t@example.com", *a]
        subprocess.run(cmd, check=True, capture_output=True)

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "x")

    def trace(self):
        repo = wiki.Repo(self.root)
        m = {"connections": self.links, "files": ["compose.yaml"]}
        names = {"web": "src/web", "order": "src/order", "books": "src/books", "db": None, "events": None}
        protos = wiki.contracts(repo)
        facts = {n: wiki.collect(repo, n, {"src": f, "importance": None}, m, protos) for n, f in names.items()}
        return repo, facts, understand.Trace(repo, risks.Code(self.root), facts, self.links)

    def flow(self, name):
        flow = self.trace()[2].workflow({"name": name, "route": "src/web/api.ts"})
        return flow, [(s.src, s.dst, s.what, s.later) for s in flow["steps"]]

    def test_follows_an_order_through_services_queue_and_database(self):
        flow, steps = self.flow("POST /api")
        self.assertEqual(flow["name"], "Place order")
        want = [
            ("web", "order", "PlaceOrder", False),
            ("order", "db", "save", False),
            ("order", "events", "publish", False),
        ]
        want += [("events", "books", "read later", True), ("books", "db", "save", True)]
        self.assertEqual(steps, want)  # nothing from the GET branch, and no connection check

    def test_each_request_type_is_its_own_workflow(self):
        self.assertEqual(
            self.flow("GET /api")[1], [("web", "order", "GetOrder", False), ("order", "db", "read", False)]
        )

    def test_coupling_names_the_shared_database_but_not_the_queue(self):
        _, _, trace = self.trace()
        found = understand.coupling([self.flow("POST /api")[0]], self.links, trace, {"books": ["a"], "order": ["b"]})
        self.assertEqual([(k, n) for k, n, _ in found], [("Shared database", ["books", "order"])])

    def test_picture_shows_readers_after_the_queue(self):
        _, facts, trace = self.trace()
        picture = "\n".join(understand.setup(facts, self.links, trace))
        self.assertIn("events -.-> books", picture)
        self.assertNotIn("books --> events", picture)
        self.assertIn('db[("db")]', picture)

    def test_technology_and_libraries(self):
        repo, _, _ = self.trace()
        file, libs = understand.libraries(repo, "src/web")
        self.assertEqual((file, libs[0]["name"], libs[0]["version"]), ("src/web/package.json", "next", "15.1.0"))
        self.assertEqual(understand.technology(repo, "src/web", libs, "")[:2], ("TypeScript", ["Next.js"]))

    def test_change_history_needs_enough_commits(self):
        repo, facts, _ = self.trace()
        self.assertIsNone(understand.changed_together(repo, facts)[0])
        for i in range(50):
            for f in ("src/web/api.ts", "src/order/main.go") if i < 6 else ("src/books/Reader.java",):
                (self.root / f).write_text(FILES[f] + f"// {i}\n")
            self.commit()
        pairs, _ = understand.changed_together(wiki.Repo(self.root), facts)
        self.assertEqual([p[:3] for p in pairs], [("order", "web", 7)])


if __name__ == "__main__":
    unittest.main()
