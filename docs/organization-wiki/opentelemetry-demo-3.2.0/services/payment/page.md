# payment

[Start here](../../start-here.md)

> This service is responsible for processing and validating payments through the application.

From its own README, [src/payment/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/checkout` (seen in an outage test) |
| Technology | JavaScript, gRPC |
| Importance label | critical |
| Called by | [checkout](../checkout/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  payment["payment"]
  style payment stroke-width:4px
  checkout["checkout"]
  checkout --> payment
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers Charge |

## How a journey reaches it

- [checkout](../checkout/page.md), needs payment

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `PaymentService.Charge` | gRPC | [src/payment/index.js:46](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/index.js#L46) | [checkout](../checkout/page.md) [src/checkout/main.go:512](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L512) |

## What is inside

238 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/payment/charge.js](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/charge.js) | `charge`, `newFeatureFlagProvider`, `random` |
| [src/payment/index.js](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/index.js) | `chargeServiceHandler`, `closeGracefully` |
| [src/payment/logger.js](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/logger.js) | `mixin`, `formatters` |

Which file uses which:

```mermaid
flowchart LR
  p0["index.js"]
  p1["charge.js"]
  p0 --> p1
```

## What goes out

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | gcr.io/distroless/nodejs24-debian13:nonroot | [src/payment/Dockerfile:16](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/Dockerfile#L16) |
| Memory limit | 140M | [compose.yaml:487](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L487) |
| Health check | yes | [compose.yaml:504](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L504) |

22 direct libraries read from [src/payment/package.json](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/payment/package.json).

<details><summary>Libraries</summary>

- @grpc/grpc-js 1.14.7
- @grpc/proto-loader 0.8.1
- @openfeature/flagd-provider 0.18.0
- @openfeature/ofrep-provider 0.2.5
- @openfeature/server-sdk 1.23.0
- @opentelemetry/api 1.10.0
- @opentelemetry/auto-instrumentations-node 0.84.1
- @opentelemetry/core 3.1.2
- @opentelemetry/instrumentation-runtime-node 0.39.1
- @opentelemetry/resource-detector-alibaba-cloud 0.41.1
- @opentelemetry/resource-detector-aws 3.2.1
- @opentelemetry/resource-detector-container 0.9.3
- @opentelemetry/resource-detector-gcp 0.61.1
- @opentelemetry/resources 3.1.2
- @opentelemetry/sdk-metrics 3.1.2
- @opentelemetry/sdk-node 0.302.0
- @opentelemetry/semantic-conventions 1.45.0
- grpc-js-health-check 1.2.2
- pino 10.4.0
- pino-opentelemetry-transport 5.0.0
- simple-card-validator 1.1.0
- uuid 14.0.3

</details>

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
