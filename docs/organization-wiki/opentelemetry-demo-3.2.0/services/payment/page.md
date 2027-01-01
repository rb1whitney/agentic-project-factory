# payment

[Start here](../../start-here.md)

> This service is responsible for processing and validating payments through the application.

From its own README, [src/payment/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/checkout` (seen in an outage test) |
| Importance label | critical |
| Called by | [checkout](../checkout/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

- [checkout](../checkout/page.md), needs payment

## What it offers

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `PaymentService.Charge` | gRPC | [src/payment/index.js:46](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/index.js#L46) | [checkout](../checkout/page.md) [src/checkout/main.go:512](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L512) |

## What it needs

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | gcr.io/distroless/nodejs24-debian13:nonroot | [src/payment/Dockerfile:16](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/Dockerfile#L16) |
| Memory limit | 140M | [compose.yaml:487](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L487) |
| Health check | yes | [compose.yaml:504](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L504) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
