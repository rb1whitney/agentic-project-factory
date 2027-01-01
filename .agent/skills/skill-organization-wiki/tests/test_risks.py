import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import risks

GO = """package main
func (s *svc) Buy(ctx context.Context) error {
\tif err := s.charge(ctx); err != nil {
\t\treturn err
\t}
\tif err := s.ship(ctx); err != nil {
\t\t%s
\t}
\treturn nil
}
func (s *svc) charge(ctx context.Context) error { _, err := s.payClient.Charge(ctx, r); return err }
func (s *svc) ship(ctx context.Context) error { _, err := s.shipClient.ShipOrder(ctx, r); return err }
"""
PROTO = "service P { rpc Charge(Ask) returns (B) {} rpc ShipOrder(C) returns (D) {} rpc GetCart(E) returns (F) {} }\n"
JAVA = """class OrderService {
  @Transactional
  @PostMapping("/orders")
  public Order place(Order o) {
    repo.save(o);
    kafkaTemplate.send("orders", o);
    return o;
  }
  @PostMapping("/pay")
  public void pay(Order o) {
    paymentClient.charge(o.total());
    shippingClient.createShipment(o);
  }
}
interface PaymentClient { void charge(Money m); }
"""
KOTLIN = """class Orders(val paymentClient: PaymentClient, val stockClient: StockClient) {
  fun pay(o: Order) {
    paymentClient.charge(o.total)
    stockClient.reserve(o)
  }
}
"""


class Risks(unittest.TestCase):
    def scan(self, files, services=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for f, t in files.items():
                (root / f).parent.mkdir(parents=True, exist_ok=True)
                (root / f).write_text(t)
            subprocess.run(["git", "-C", root, "init", "-q"], check=True)
            subprocess.run(["git", "-C", root, "add", "."], check=True)
            return {(r["rule"], r["service"]): r["at"] for r in risks.scan(root, services)[0]}

    def go(self, body="return err", ask="string card = 1;"):
        proto = PROTO + f"message Ask {{ {ask} }}\n"
        return self.scan({"buy/go.mod": "module x\n", "buy/main.go": GO % body, "pb/a.proto": proto})

    def test_payment_then_a_step_that_can_fail(self):
        got = self.go()
        self.assertEqual(got[("paid-then-failed", "buy")], ["buy/main.go:3", "buy/main.go:6"])
        self.assertEqual(got[("repeat-charges", "buy")], ["buy/main.go:11"])
        self.assertEqual(len(got[("no-time-limit", "buy")]), 2)

    def test_quiet_when_the_failure_is_survived_or_refunded(self):
        self.assertNotIn(("paid-then-failed", "buy"), self.go("log.Print(err)"))
        self.assertNotIn(("paid-then-failed", "buy"), self.go("s.refund(ctx)\n\t\treturn err"))

    def test_quiet_when_the_request_carries_a_key(self):
        self.assertNotIn(("repeat-charges", "buy"), self.go(ask="string idempotency_key = 1;"))

    def test_spring_and_kotlin(self):
        got = self.scan({"a/pom.xml": "", "a/OrderService.java": JAVA, "b/build.gradle.kts": "", "b/Orders.kt": KOTLIN})
        self.assertEqual(got[("saved-and-sent", "a")], ["a/OrderService.java:6"])
        self.assertEqual(got[("paid-then-failed", "a")], ["a/OrderService.java:11", "a/OrderService.java:12"])
        self.assertEqual(got[("paid-then-failed", "b")], ["b/Orders.kt:3", "b/Orders.kt:4"])

    def test_outbox_and_configured_timeouts_are_trusted(self):
        safe = {"a/pom.xml": "", "a/OrderService.java": "import io.eventuate.tram.events;\n" + JAVA}
        safe["a/application.yml"] = "feign:\n  client:\n    config:\n      default:\n        readTimeout: 2000\n"
        got = self.scan(safe)
        self.assertNotIn(("saved-and-sent", "a"), got)
        self.assertNotIn(("no-time-limit", "a"), got)
        self.assertIn(("paid-then-failed", "a"), got)

    def test_queue_settings(self):
        bad = "spring:\n  kafka:\n    producer:\n      acks: 0\n    consumer:\n      enable-auto-commit: true\n"
        got = self.scan(
            {
                "a/pom.xml": "",
                "a/application.yml": bad,
                "b/pom.xml": "",
                "b/application.yml": bad.replace("acks: 0", "acks: all").replace("true", "false"),
            }
        )
        self.assertEqual(set(got), {("unconfirmed-messages", "a"), ("messages-marked-done-early", "a")})

    def test_ignored_write_but_not_ignored_read(self):
        body = "package main\nfunc f() {\n\t_ = cartClient.ShipOrder(ctx, r)\n\t_, _ = cartClient.GetCart(ctx, r)\n}\n"
        got = self.scan({"a/go.mod": "", "a/main.go": body, "pb/a.proto": PROTO})
        self.assertEqual(got[("ignored-failure", "a")], ["a/main.go:3"])

    def test_test_code_is_skipped(self):
        self.assertEqual(self.scan({"a/go.mod": "", "a/main_test.go": GO % "return err", "pb/a.proto": PROTO}), {})


if __name__ == "__main__":
    unittest.main()
