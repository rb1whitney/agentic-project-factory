import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from infer import infer, named

NAMES = ["cart", "quote", "shipping", "product-catalog", "valkey-cart", "audit-service", "order-api", "order-worker"]


def http(path):
    return [{"kind": "HTTP", "name": f"POST {path}"}]


class Infer(unittest.TestCase):
    def one(self, text, offers=None, protos=(), me="shipping"):
        return infer({me: {"a.x": text}}, NAMES, offers or {}, protos)

    def test_each_clue_alone(self):
        rpc = {"cart": [{"kind": "gRPC", "name": "CartService.Get"}]}
        cases = [
            ('x\nos.Getenv("PRODUCT_CATALOG_ADDR")', "product-catalog", "setting", {}, ()),
            ('os.Getenv("AUDIT_SERVICE_URL")', "audit-service", "setting", {}, ()),
            ('get("http://quote.shop.svc.cluster.local:8090/x")', "quote", "address", {}, ()),
            ("pb.NewCartServiceClient(c)", "cart", "client", rpc, ("CartService",)),
            ('post(base + "/getquote")', "quote", "endpoint", {"quote": http("/getquote")}, ()),
        ]
        for text, to, clue, offers, protos in cases:
            with self.subTest(clue):
                got = self.one(text, offers, protos)
                self.assertEqual({k: list(v) for k, v in got.items()}, {("shipping", to): [clue]})
        self.assertEqual(self.one(cases[0][0])[("shipping", "product-catalog")]["setting"], "a.x:2")

    def test_writer_and_reader_of_a_topic(self):
        code = {"cart": {"w": "KAFKA_TOPIC ProducerMessage{"}, "quote": {"r": "KAFKA_TOPIC _consumer.Subscribe(t)"}}
        self.assertEqual(list(infer(code, NAMES, {}, ())), [("cart", "quote")])
        code["quote"] = {"r": "OTHER_TOPIC _consumer.Subscribe(t)"}
        self.assertEqual(infer(code, NAMES, {}, ()), {})

    def test_refuses_to_guess(self):
        two = {"quote": http("/health"), "cart": http("/health")}
        self.assertEqual(self.one('get("/health")', two), {})  # two services offer it
        self.assertIsNone(named("ORDER", NAMES))  # order-api or order-worker?
        self.assertIsNone(named("DB", NAMES))
        self.assertEqual(self.one('os.Getenv("DATABASE_HOST")'), {})  # says nothing about which one
        self.assertEqual(self.one('get("http://example.com/")'), {})

    def test_calling_itself_is_not_a_dependency(self):
        self.assertEqual(self.one('os.Getenv("SHIPPING_ADDR")'), {})


if __name__ == "__main__":
    unittest.main()
