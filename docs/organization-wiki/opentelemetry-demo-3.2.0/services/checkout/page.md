# checkout

[Start here](../../start-here.md)

> This service provides checkout services for the application.

From its own README, [src/checkout/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/checkout` (predicted from code) |
| Technology | Go, gRPC, Kafka client |
| Importance label | critical |
| Called by | [frontend](../frontend/page.md) |
| Needs | [cart](../cart/page.md), [currency](../currency/page.md), [email](../email/page.md), [payment](../payment/page.md), [product-catalog](../product-catalog/page.md), [shipping](../shipping/page.md), [kafka](../kafka/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  checkout["checkout"]
  style checkout stroke-width:4px
  cart["cart"]
  currency["currency"]
  email["email"]
  payment["payment"]
  product_catalog["product-catalog"]
  shipping["shipping"]
  kafka[("kafka")]
  frontend["frontend"]
  checkout --> cart
  checkout --> currency
  checkout --> email
  checkout --> payment
  checkout --> product_catalog
  checkout --> shipping
  checkout --> kafka
  frontend --> checkout
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers PlaceOrder, then GetCart (cart), then GetProduct (product-catalog), then Convert (currency), then POST /get-quote (shipping), then Charge (payment), then POST /ship-order (shipping), then EmptyCart (cart), then POST /send_order_confirmation (email), then publish (kafka) |

## How a journey reaches it

- checkout

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `CheckoutService.PlaceOrder` | gRPC | [src/checkout/main.go:155](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L155) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Checkout.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Checkout.gateway.ts#L14) |

## What is inside

1,091 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/checkout/main.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go) | `PlaceOrder`, `sendToPostProcessor`, `main`, `prepareOrderItemsAndShippingQuoteFromCart`, `quoteShipping`, `shipOrder`, `sendOrderConfirmation`, `createProducerSpan`, ... |
| [src/checkout/kafka/producer.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/kafka/producer.go) | `configureSecurity`, `CreateKafkaProducer`, `Begin`, `getTopic`, `Step`, `Printf`, `Println`, `Print`, ... |
| [src/checkout/money/money.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/money/money.go) | `Sum`, `AreEquals`, `Negate`, `signMatches`, `AreSameCurrency`, `MultiplySlow`, `IsPositive`, `IsNegative`, ... |
| [src/checkout/flags/flags_gen.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/flags/flags_gen.go) | `String` |

Which file uses which:

```mermaid
flowchart LR
  p0["main.go"]
  p1["money.go"]
  p2["producer.go"]
  p0 --> p1
  p0 --> p2
```

## What goes out

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [cart](../cart/page.md) | assumed to break | [compose.yaml:139](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L139) | [src/checkout/main.go:121](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L121) | `CartService.EmptyCart` [src/checkout/main.go:466](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L466), `CartService.GetCart` [src/checkout/main.go:458](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L458) | yes |
| [currency](../currency/page.md) | assumed to break | [compose.yaml:140](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L140) | [src/checkout/main.go:126](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L126) | `CurrencyService.Convert` [src/checkout/main.go:493](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L493) | yes |
| [email](../email/page.md) | shopper sees no error, seen in a test, handled at [src/checkout/main.go:327](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L327) | [compose.yaml:141](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L141) | [src/checkout/main.go:131](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L131) | `POST /send_order_confirmation` [src/checkout/main.go:534](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L534) | yes |
| [payment](../payment/page.md) | breaks, seen in a test | [compose.yaml:142](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L142) | [src/checkout/main.go:136](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L136) | `PaymentService.Charge` [src/checkout/main.go:512](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L512) | yes |
| [product-catalog](../product-catalog/page.md) | assumed to break | [compose.yaml:143](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L143) | [src/checkout/main.go:116](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L116) | `ProductCatalogService.GetProduct` [src/checkout/main.go:476](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L476) | yes |
| [shipping](../shipping/page.md) | assumed to break | [compose.yaml:144](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L144) | [src/checkout/main.go:111](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L111) | `POST /get-quote` [src/checkout/main.go:424](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L424), `POST /ship-order` [src/checkout/main.go:561](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L561) | yes |
| [kafka](../kafka/page.md) | shopper sees no error, seen in a test | [compose.full.yaml:141](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L141) | [src/checkout/main.go:141](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L141) | - | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | Go 1.26.0 | [src/checkout/go.mod:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/go.mod#L3) |
| Runs on | gcr.io/distroless/static-debian12:nonroot | [src/checkout/Dockerfile:24](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/Dockerfile#L24) |
| Memory limit | 20M | [compose.yaml:129](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L129) |
| Health check | yes | [compose.yaml:153](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L153) |

12 direct libraries read from [src/checkout/go.mod](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/go.mod).

<details><summary>Libraries</summary>

- github.com/IBM/sarama 1.62.0
- github.com/google/uuid 1.6.0
- github.com/open-feature/go-sdk 1.20.0
- github.com/open-feature/go-sdk-contrib/hooks/open-telemetry 0.3.8
- github.com/open-feature/go-sdk-contrib/providers/flagd 0.8.1
- github.com/open-feature/go-sdk-contrib/providers/ofrep 0.1.7
- github.com/xdg-go/scram 1.4.0
- go.opentelemetry.io/contrib/bridges/otelslog 0.21.0
- go.opentelemetry.io/otel 1.48.0
- go.opentelemetry.io/otel/trace 1.48.0
- google.golang.org/grpc 1.85.0
- google.golang.org/protobuf 1.36.12

</details>

## Tests

- [src/checkout/kafka/producer_test.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/kafka/producer_test.go)
- [src/checkout/main_test.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main_test.go)
- [src/checkout/money/money_test.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/money/money_test.go)
- [src/checkout/order_log_test.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/order_log_test.go)

## Gaps

- **Paid, but no order.** If "ship order" fails after "charge" succeeds, the customer has paid and gets an error, and nothing gives the money back ([src/checkout/main.go:260](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L260)).
- **Charged twice.** Sending "charge" twice charges twice: nothing in the request marks a repeat ([src/checkout/main.go:512](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L512)).
- **Messages lost in an outage.** Messages are sent without waiting for the queue to confirm them, so an outage loses them silently ([src/checkout/kafka/producer.go:52](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/kafka/producer.go#L52)).
- **Failure nobody sees.** If "empty cart" fails, nobody is told and the work carries on as if it succeeded ([src/checkout/main.go:297](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L297)).
- **One slow service holds up others.** No time limit is set on 7 calls to other services (empty cart, charge, ship order, get quote, get cart, ...), so one that hangs holds up this service too ([src/checkout/main.go:466](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L466)).
- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

- **seen in a test:** After Kafka stops, checkout keeps accepting orders and marking them as sent, but they never reach accounting, even once Kafka is back. Restarting checkout fixed it. 129 were marked sent and Kafka held 25. ([results.md](../../results.md)) Written by Claude.
