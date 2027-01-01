# astronomy-db

[Start here](../../start-here.md)

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/cart`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/checkout` (predicted from code) |
| Importance label | none |
| Called by | [product-catalog](../product-catalog/page.md), [accounting](../accounting/page.md) |
| Needs | nothing on the map |
| Owner | not ours: a ready-made image |
| Who to call | not filled in |

## How a journey reaches it

- [checkout](../checkout/page.md), needs [product-catalog](../product-catalog/page.md), needs astronomy-db

## What it offers

Not known: its source is not here.

## What it needs

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | postgres:19.0 | [compose.yaml:804](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L804) |
| Memory limit | 80M | [compose.yaml:809](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L809) |
| Health check | yes | [compose.yaml:816](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L816) |

A ready-made image, so there is no source, library list or test to read here.

## Gaps

- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
