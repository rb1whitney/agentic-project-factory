# OpenTelemetry demo shop 3.2.0

Generated from commit `a099e92e31`. Built by a program; notes name their author.

## Journeys

- [Place an order](journeys/place-order.md)

## What could go wrong

- **Paid, but no order** ([checkout](services/checkout/page.md)): If "ship order" fails after "charge" succeeds, the customer has paid and gets an error, and nothing gives the money back.
- **Charged twice** ([checkout](services/checkout/page.md)): Sending "charge" twice charges twice: nothing in the request marks a repeat.
- **Messages lost in an outage** ([checkout](services/checkout/page.md)): Messages are sent without waiting for the queue to confirm them, so an outage loses them silently.
- **Failed messages never retried** ([accounting](services/accounting/page.md)): Messages are marked as done on a timer, even if handling them failed, so a failed one is never retried.
- **Failure nobody sees** ([checkout](services/checkout/page.md)): If "empty cart" fails, nobody is told and the work carries on as if it succeeded.

Found by reading the code. [Fixes, places in the code and slow calls](what-could-go-wrong.md).

[What happened when it was broken on purpose](brief.md).

## Services

| Service | If it stops | Label | Gaps |
| --- | --- | --- | --- |
| [ad](services/ad/page.md) | Breaks `GET /api/data` (predicted from code) | medium | 2 |
| [cart](services/cart/page.md) | Breaks `GET /api/cart`, `POST /api/cart`, `POST /api/checkout` (predicted from code) | high | 3 |
| [checkout](services/checkout/page.md) | Breaks `POST /api/checkout` (predicted from code) | critical | 7 |
| [currency](services/currency/page.md) | Breaks `POST /api/checkout` (predicted from code) | high | 3 |
| [email](services/email/page.md) | Breaks no shopper action (seen in an outage test) | medium | 3 |
| [frontend](services/frontend/page.md) | Breaks `GET /api/cart`, `GET /api/data`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/cart`, `POST /api/checkout` (predicted from code) | critical | 4 |
| [frontend-proxy](services/frontend-proxy/page.md) | Breaks `GET /api/cart`, `GET /api/data`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/cart`, `POST /api/checkout` (predicted from code) | critical | 3 |
| [image-provider](services/image-provider/page.md) | Breaks no shopper action (predicted from code) | low | 2 |
| [load-generator](services/load-generator/page.md) | Breaks no shopper action (predicted from code) | low | 2 |
| [payment](services/payment/page.md) | Breaks `POST /api/checkout` (seen in an outage test) | critical | 2 |
| [product-catalog](services/product-catalog/page.md) | Breaks `GET /api/cart`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/checkout` (predicted from code) | high | 2 |
| [quote](services/quote/page.md) | Breaks `POST /api/checkout` (seen in an outage test) | low | 3 |
| [recommendation](services/recommendation/page.md) | Breaks `GET /api/recommendations` (predicted from code) | medium | 2 |
| [shipping](services/shipping/page.md) | Breaks `POST /api/checkout` (predicted from code) | high | 3 |
| [flagd](services/flagd/page.md) | Not worked out: the map leaves out telemetry and feature flag links | low | 1 |
| [flagd-ui](services/flagd-ui/page.md) | Not worked out: the map leaves out telemetry and feature flag links | low | 1 |
| [telemetry-docs](services/telemetry-docs/page.md) | Breaks no shopper action (predicted from code) | none | 2 |
| [astronomy-db](services/astronomy-db/page.md) | Breaks `GET /api/cart`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/checkout` (predicted from code) | none | 1 |
| [valkey-cart](services/valkey-cart/page.md) | Breaks `POST /api/cart`, `GET /api/cart`, `POST /api/checkout` (seen in an outage test) | none | 0 |
| [otel-collector](services/otel-collector/page.md) | Not worked out: the map leaves out telemetry and feature flag links | none | 1 |
| [accounting](services/accounting/page.md) | No prediction: nothing on the map calls it | low | 3 |
| [fraud-detection](services/fraud-detection/page.md) | No prediction: nothing on the map calls it | low | 2 |
| [kafka](services/kafka/page.md) | Breaks no shopper action (seen in an outage test) | low | 4 |
| [jaeger](services/jaeger/page.md) | Not worked out: the map leaves out telemetry and feature flag links | none | 1 |
| [grafana](services/grafana/page.md) | Not worked out: the map leaves out telemetry and feature flag links | none | 1 |
| [prometheus](services/prometheus/page.md) | Not worked out: the map leaves out telemetry and feature flag links | none | 1 |
| [opensearch](services/opensearch/page.md) | Not worked out: the map leaves out telemetry and feature flag links | none | 2 |
| [opamp-server](services/opamp-server/page.md) | Not worked out: the map leaves out telemetry and feature flag links | none | 2 |

The [full map](service-map.md) has every connection.
