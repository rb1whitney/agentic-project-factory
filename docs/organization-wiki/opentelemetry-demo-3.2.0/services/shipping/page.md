# shipping

[Start here](../../start-here.md)

> The Shipping service queries `quote` for price quote, provides tracking IDs, and the impression of order fulfillment & shipping processes.

From its own README, [src/shipping/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/checkout` (predicted from code) |
| Importance label | high |
| Called by | [checkout](../checkout/page.md), [frontend](../frontend/page.md) |
| Needs | [quote](../quote/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

- [checkout](../checkout/page.md), needs shipping

## What it offers

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `POST /get-quote` | HTTP | [src/shipping/src/shipping_service.rs:29](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service.rs#L29) | [checkout](../checkout/page.md) [src/checkout/main.go:424](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L424), [frontend](../frontend/page.md) [src/frontend/gateways/http/Shipping.gateway.ts:31](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/http/Shipping.gateway.ts#L31) |
| `POST /ship-order` | HTTP | [src/shipping/src/shipping_service.rs:68](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service.rs#L68) | [checkout](../checkout/page.md) [src/checkout/main.go:561](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L561) |

## What it needs

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [quote](../quote/page.md) | breaks, seen in a test | [compose.yaml:678](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L678) | [src/shipping/src/shipping_service/quote.rs:52](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service/quote.rs#L52) | `POST /getquote` [src/shipping/src/shipping_service/quote.rs:56](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service/quote.rs#L56) | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | Rust edition 2021 | [src/shipping/Cargo.toml:6](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/Cargo.toml#L6) |
| Runs on | gcr.io/distroless/cc-debian13:nonroot | [src/shipping/Dockerfile:38](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/Dockerfile#L38) |
| Memory limit | 20M | [compose.yaml:671](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L671) |
| Health check | yes | [compose.yaml:687](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L687) |

17 direct libraries read from [src/shipping/Cargo.toml](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/Cargo.toml).

<details><summary>Libraries</summary>

- edition 2021
- actix-web 4.22.0
- anyhow 1.0.104
- awc 3.11.0
- open-feature 0.3
- open-feature-flagd 0.3.0
- serde 1.0.229
- tonic 0.14.9
- tracing 0.1.44
- tracing-subscriber 0.3.23
- opentelemetry 0.33.1
- opentelemetry_sdk 0.33.1
- opentelemetry-otlp 0.33.1
- opentelemetry-instrumentation-actix-web 0.25.0
- opentelemetry-appender-tracing 0.33.1
- opentelemetry-resource-detectors 0.13.0
- version 1.29.2

</details>

## Tests

- [src/shipping/src/shipping_service.rs:134](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service.rs#L134)
- [src/shipping/src/shipping_service/quote.rs:105](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service/quote.rs#L105)

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- The predicted impact has never been tested.
- The shared API file describes it as gRPC `ShippingService` ([pb/demo.proto:107](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/pb/demo.proto#L107)), but it serves HTTP.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
