# What could go wrong

**How current is this?** Built from 3.2.0 (`a099e92e31`, 2026-12-10). Newer code (`a062719f84`, 2026-12-29) has 85 commits that this page does not cover. No longer found there: messages lost in an outage (checkout).

Found by reading the code, by fixed rules. Nothing was run, so treat each as likely, not proven.

21 services, 215 files.

## Lost money, orders or data

| Risk | Service | What happens | Chosen on purpose? | Fix | Where |
| --- | --- | --- | --- | --- | --- |
| Paid, but no order | checkout | If "ship order" fails after "charge" succeeds, the customer has paid and gets an error, and nothing gives the money back | Reason not recorded | Refund, or finish the order later, when a step after payment fails | [main.go:260](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L260), [main.go:283](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L283) |
| Charged twice | checkout | Sending "charge" twice charges twice: nothing in the request marks a repeat | Reason not recorded | Send a key for each order, and charge each key once | [main.go:512](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L512) |
| Messages lost in an outage | checkout | Messages are sent without waiting for the queue to confirm them, so an outage loses them silently | Yes: "Sarama has an issue in a single broker kafka if the kafka broker is restarted. This setting is to prevent that issue from manifesting itself, but may swallow failed messages." [producer.go:50](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/kafka/producer.go#L50) | Wait for confirmation (acks=all) and retry | [producer.go:52](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/kafka/producer.go#L52) |
| Failed messages never retried | accounting | Messages are marked as done on a timer, even if handling them failed, so a failed one is never retried | Reason not recorded | Mark a message as done only after its work is saved | [Consumer.cs:169](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Consumer.cs#L169) |
| Failure nobody sees | checkout | If "empty cart" fails, nobody is told and the work carries on as if it succeeded | Reason not recorded | Retry it, or record the failure | [main.go:297](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L297) |

## Slow services that hold up others

| Service | Calls with no time limit | Customer actions that need it | First place |
| --- | --- | --- | --- |
| frontend | 13 | 6 | [Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L19) |
| checkout | 7 | 1 | [main.go:466](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L466) |

A clean result means these rules found nothing, not that nothing is wrong.
