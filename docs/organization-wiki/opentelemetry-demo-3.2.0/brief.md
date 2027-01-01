# Checkout: what can hurt the business

OpenTelemetry demo 3.2.0. An AI read the code and wrote its predictions down; scripts then broke the running shop to
check them. No person reviewed this.

**Checkout can charge customers twice, charge them for orders that do not exist, and lose orders it confirmed.**

| | What happens | Seen when we broke it | Cause | Fix |
| --- | --- | --- | --- | --- |
| 1 | Customer charged, no order | Shipping died after payment: error shown, 1 charge, 0 orders. Retry: 2 charges, 1 order | Card charged at [main.go:260](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L260), before shipping at [main.go:283](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L283), with no refund | Refund or resume when shipping fails |
| 2 | "Failed" order is charged later | Shipping hung: error after 15 s, then charged and recorded once it recovered | No time limit on calls to shipping, [main.go:109](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L109) | Add a time limit; stop when the shopper's request ends |
| 3 | Double click buys twice | 2 requests at once: 2 charges, 2 orders | Nothing marks a repeat of the same order | Send an order key; charge each key once |
| 4 | Cart keeps items already bought | Cart store refused writes: order confirmed, item still there, second checkout charged again | Error ignored at [main.go:297](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L297) | Report or retry the failure ([issue 4157](https://github.com/open-telemetry/opentelemetry-demo/issues/4157)) |
| 5 | Confirmed orders missing after Kafka restarts | 5 confirmed, 0 recorded. After restarting checkout: 5 of 5 | Checkout does not wait for Kafka to confirm, [producer.go:52](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/kafka/producer.go#L52) | Upgrade once released ([change 4234](https://github.com/open-telemetry/opentelemetry-demo/pull/4234), not tested here) |
| 6 | Confirmed orders missing after a database error | Order confirmed, never recorded, even after the database recovered | Message marked as done even if saving fails, [Consumer.cs:169](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Consumer.cs#L169) | Mark as done only after saving ([issue 4155](https://github.com/open-telemetry/opentelemetry-demo/issues/4155)) |

## Do first

1. **Order key (3).** It also makes retries safe in 1, 2 and 4.
2. **Refund or resume after a failed shipment (1).**
3. **Alert when orders confirmed and orders recorded differ.** It would catch 5 and 6 today.

Stopping `astronomy-db` broke product pages, recommendations, the cart and checkout, as the map predicted.

## How sure

- All six predictions held. Test 1 ran twice; the others once, on one laptop.
- The first try at test 1 stopped shipping too early, before payment, so it was fixed and rerun.
- The AI had seen the titles of issues 4155, 4156 and 4157 first, so 4, 5 and 6 are confirmations, not discoveries.
- Not covered: load, security, recovery from backup, and every path other than checkout.

Evidence: [predictions](brief-predictions.json), sealed before the tests, and [results](brief-results.json).
