# kafka

[Start here](../../start-here.md)

> This is used as a message queue service to connect the checkout service with the accounting and fraud detection services.

From its own README, [src/kafka/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/kafka/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks no shopper action (seen in an outage test) |
| Technology | kafka:4.4.0 |
| Importance label | low |
| Called by | [checkout](../checkout/page.md), [accounting](../accounting/page.md), [fraud-detection](../fraud-detection/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  kafka["kafka"]
  style kafka stroke-width:4px
  checkout["checkout"]
  accounting["accounting"]
  fraud_detection["fraud-detection"]
  checkout --> kafka
  kafka -.-> accounting
  kafka -.-> fraud_detection
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers publish, then read later (accounting), then read later (fraud-detection) |

## How a journey reaches it

- [checkout](../checkout/page.md), needs kafka

## What comes in

No endpoint found by the scanner.

## What goes out

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | apache/kafka:4.4.0 | [src/kafka/Dockerfile:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/kafka/Dockerfile#L5) |
| Memory limit | 620M | [compose.full.yaml:111](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L111) |
| Health check | yes | [compose.full.yaml:126](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L126) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.
- Labelled low importance, but losing it breaks `POST /api/checkout`.
- The outage test disagreed with the prediction. Trust the test.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
