# What could go wrong

**How current is this?** Built from `a062719f84`, 2026-12-29. That includes the newest code in the local copy.

Found by reading the code, by fixed rules. Nothing was run, so treat each as likely, not proven.

21 services, 216 files.

## Lost money, orders or data

| Risk | Service | What happens | Chosen on purpose? | Fix | Where |
| --- | --- | --- | --- | --- | --- |
| Paid, but no order | checkout | If "ship order" fails after "charge" succeeds, the customer has paid and gets an error, and nothing gives the money back | Reason not recorded | Refund, or finish the order later, when a step after payment fails | [main.go:267](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/checkout/main.go#L267), [main.go:290](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/checkout/main.go#L290) |
| Charged twice | checkout | Sending "charge" twice charges twice: nothing in the request marks a repeat | Reason not recorded | Send a key for each order, and charge each key once | [main.go:519](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/checkout/main.go#L519) |
| Failed messages never retried | accounting | Messages are marked as done on a timer, even if handling them failed, so a failed one is never retried | Reason not recorded | Mark a message as done only after its work is saved | [Consumer.cs:169](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/accounting/Consumer.cs#L169) |
| Failure nobody sees | checkout | If "empty cart" fails, nobody is told and the work carries on as if it succeeded | Reason not recorded | Retry it, or record the failure | [main.go:304](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/checkout/main.go#L304) |

## Slow services that hold up others

| Service | Calls with no time limit | Customer actions that need it | First place |
| --- | --- | --- | --- |
| frontend | 13 | 6 | [Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/frontend/gateways/rpc/Cart.gateway.ts#L19) |
| checkout | 7 | 1 | [main.go:473](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/checkout/main.go#L473) |

A clean result means these rules found nothing, not that nothing is wrong.
