# valkey-cart

[Start here](../../start-here.md)

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/cart`, `GET /api/cart`, `POST /api/checkout` (seen in an outage test) |
| Technology | valkey:9.2.1-alpine3.24 |
| Importance label | none |
| Called by | [cart](../cart/page.md) |
| Needs | nothing on the map |
| Owner | not ours: a ready-made image |
| Who to call | not filled in |

```mermaid
flowchart LR
  valkey_cart["valkey-cart"]
  style valkey_cart stroke-width:4px
  cart["cart"]
  cart --> valkey_cart
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers read, then answers save |
| [Get cart](../../workflows.md#get-cart) | answers read |
| [Add item](../../workflows.md#add-item) | answers read, then answers save |

## How a journey reaches it

- [checkout](../checkout/page.md), needs [cart](../cart/page.md), needs valkey-cart

## What comes in

Not known: its source is not here.

## What goes out

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | ghcr.io/valkey-io/valkey:9.2.1-alpine3.24 | [compose.yaml:828](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L828) |
| Memory limit | 20M | [compose.yaml:835](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L835) |
| Health check | yes | [compose.yaml:841](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L841) |

A ready-made image, so there is no source, library list or test to read here.

## Gaps

None found by these checks.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
