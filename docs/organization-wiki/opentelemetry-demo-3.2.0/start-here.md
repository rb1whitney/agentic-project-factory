# OpenTelemetry demo shop 3.2.0

Generated from commit `a099e92e31`. Built by a program; notes name their author.

## Journeys

- [Place an order](journeys/place-order.md)

## Services

| Service | If it stops | Label | Gaps |
| --- | --- | --- | --- |
| [checkout](services/checkout/page.md) | Breaks `POST /api/checkout` (predicted from code) | critical | 2 |
| [quote](services/quote/page.md) | Breaks `POST /api/checkout` (seen in an outage test) | low | 3 |
| [shipping](services/shipping/page.md) | Breaks `POST /api/checkout` (predicted from code) | high | 3 |

On the map without a page yet: ad, cart, currency, email, frontend, frontend-proxy, image-provider, load-generator, payment, product-catalog, recommendation, flagd, flagd-ui, telemetry-docs, astronomy-db, valkey-cart, otel-collector, accounting, fraud-detection, kafka.

The [full map](service-map.md) has every connection.
