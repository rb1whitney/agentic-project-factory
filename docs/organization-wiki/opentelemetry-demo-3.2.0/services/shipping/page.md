# shipping

[Start here](../../start-here.md)

> The Shipping service queries `quote` for price quote, provides tracking IDs, and the impression of order fulfillment & shipping processes.

From its own README, [src/shipping/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/checkout` (predicted from code) |
| Technology | Rust, Actix Web |
| Importance label | high |
| Called by | [checkout](../checkout/page.md), [frontend](../frontend/page.md) |
| Needs | [quote](../quote/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  shipping["shipping"]
  style shipping stroke-width:4px
  checkout["checkout"]
  frontend["frontend"]
  quote["quote"]
  checkout --> shipping
  frontend --> shipping
  shipping --> quote
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers POST /get-quote, then answers POST /ship-order, then POST /getquote (quote) |

## How a journey reaches it

- [checkout](../checkout/page.md), needs shipping

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `POST /get-quote` | HTTP | [src/shipping/src/shipping_service.rs:29](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service.rs#L29) | [checkout](../checkout/page.md) [src/checkout/main.go:424](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L424), [frontend](../frontend/page.md) [src/frontend/gateways/http/Shipping.gateway.ts:31](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/http/Shipping.gateway.ts#L31) |
| `POST /ship-order` | HTTP | [src/shipping/src/shipping_service.rs:68](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service.rs#L68) | [checkout](../checkout/page.md) [src/checkout/main.go:561](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L561) |

## What is inside

757 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/shipping/src/shipping_service.rs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service.rs) | `ship_order`, `get_quote`, `test_ship_order_rejects_invalid_slowdown`, `test_ship_order_international_flag_on`, `call_ship_order`, `test_destination_country`, `on_event`, `mock_provider`, ... |
| [src/shipping/src/shipping_service/quote.rs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service/quote.rs) | `request_quote`, `test_create_quote_from_float`, `create_quote_from_count`, `test_quote_display`, `create_quote_from_float`, `fmt` |
| [src/shipping/src/telemetry_conf.rs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/telemetry_conf.rs) | `init_logger_provider`, `init_tracer_provider`, `init_meter_provider`, `shutdown`, `get_resource`, `init_otel` |
| [src/shipping/src/main.rs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/main.rs) | `main` |
| [src/shipping/src/healthcheck.rs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/healthcheck.rs) | `main` |
| [src/shipping/src/shipping_service/tracking.rs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service/tracking.rs) | `create_tracking_id` |

Which file uses which:

```mermaid
flowchart LR
  p0["main.rs"]
  p1["telemetry_conf.rs"]
  p2["shipping_service.rs"]
  p3["quote.rs"]
  p4["tracking.rs"]
  p0 --> p1
  p2 --> p3
  p2 --> p4
```

## What goes out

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
