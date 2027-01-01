# Place an order

[Start here](../start-here.md)

The shopper's action is `POST /api/checkout`. It starts at **checkout**.

Solid lines: the journey fails without it. Dotted: it still completes.

```mermaid
flowchart LR
  s0["checkout"]
  s1["cart"]
  s2["currency"]
  s3["email"]
  s4["payment"]
  s5["product-catalog"]
  s6["shipping"]
  s7["kafka"]
  s8["valkey-cart"]
  s9["astronomy-db"]
  s10["quote"]
  s0 --> s1
  s0 --> s2
  s0 -.-> s3
  s0 --> s4
  s0 --> s5
  s0 --> s6
  s0 -.-> s7
  s1 --> s8
  s5 --> s9
  s6 --> s10
```

| Service | Needed for this journey? | How we know | Importance label |
| --- | --- | --- | --- |
| [checkout](../services/checkout/page.md) | yes | predicted from code | critical |
| [cart](../services/cart/page.md) | yes | predicted from code | high |
| [currency](../services/currency/page.md) | yes | predicted from code | high |
| [payment](../services/payment/page.md) | yes | stopped it and watched | critical |
| [product-catalog](../services/product-catalog/page.md) | yes | predicted from code | high |
| [shipping](../services/shipping/page.md) | yes | predicted from code | high |
| [valkey-cart](../services/valkey-cart/page.md) | yes | stopped it and watched | none |
| [astronomy-db](../services/astronomy-db/page.md) | yes | predicted from code | none |
| [quote](../services/quote/page.md) | yes | stopped it and watched | low |
| [email](../services/email/page.md) | no | stopped it and watched | medium |
| [kafka](../services/kafka/page.md) | no | stopped it and watched | low |

## Worth a second look

Needed for this journey, but not labelled high or critical: valkey-cart, astronomy-db, quote.

## What can go wrong without an error

- **checkout** (seen in a test): After Kafka stops, checkout keeps accepting orders and marking them as sent, but they never reach accounting, even once Kafka is back. Restarting checkout fixed it. 129 were marked sent and Kafka held 25.
- **quote** (AI suggestion, unconfirmed): If a request arrives without an item count, this looks like it answers 0 instead of an error, so shipping would be free. Shipping always sends the count today, so it would only matter to a new caller.
