# Service map: predicted from code, not yet observed

**How current is this?** Built from `a062719f84`, 2026-12-29. That includes the newest code in the local copy.

Commit `a062719f84`. Solid lines: assumed needed. Dotted: the caller is expected to carry on without it.

```mermaid
flowchart LR
  s0["accounting"]
  s1["ad"]
  s2["astronomy-db"]
  s3["cart"]
  s4["checkout"]
  s5["currency"]
  s6["email"]
  s7["fraud-detection"]
  s8["frontend"]
  s9["frontend-proxy"]
  s10["image-provider"]
  s11["kafka"]
  s12["load-generator"]
  s13["payment"]
  s14["product-catalog"]
  s15["quote"]
  s16["recommendation"]
  s17["shipping"]
  s18["telemetry-docs"]
  s19["valkey-cart"]
  s3 --> s19
  s4 --> s3
  s4 --> s5
  s4 -.-> s6
  s4 --> s13
  s4 --> s14
  s4 --> s17
  s4 -.-> s11
  s8 --> s1
  s8 --> s3
  s8 --> s4
  s8 --> s5
  s8 --> s14
  s8 --> s16
  s8 --> s17
  s9 --> s8
  s9 --> s12
  s9 --> s10
  s9 --> s18
  s14 --> s2
  s16 --> s14
  s17 --> s15
  s0 --> s11
  s0 --> s2
  s7 --> s11
```

## If this service stops

| Service down | Authors' label | Connected to it | Predicted to fail | Shopper actions broken | Broken in some cases |
| --- | --- | --- | --- | --- | --- |
| frontend | critical | 2 | nothing else | `GET /api/cart`, `GET /api/data`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/cart`, `POST /api/checkout` | - |
| frontend-proxy | critical | 1 | nothing else | `GET /api/cart`, `GET /api/data`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/cart`, `POST /api/checkout` | - |
| astronomy-db | none | 7 | accounting, checkout, product-catalog, recommendation | `GET /api/cart`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/checkout` | - |
| product-catalog | high | 5 | checkout, recommendation | `GET /api/cart`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/checkout` | - |
| cart | high | 4 | checkout | `GET /api/cart`, `POST /api/cart`, `POST /api/checkout` | - |
| valkey-cart | none | 5 | cart, checkout | `GET /api/cart`, `POST /api/cart`, `POST /api/checkout` | - |
| ad | medium | 3 | nothing else | `GET /api/data` | - |
| checkout | critical | 3 | nothing else | `POST /api/checkout` | - |
| currency | high | 4 | checkout | `POST /api/checkout` | `GET /api/cart`, `GET /api/products/{id}`, `GET /api/recommendations` |
| payment | critical | 4 | checkout | `POST /api/checkout` | - |
| quote | low | 5 | checkout, shipping | `POST /api/checkout` | - |
| recommendation | medium | 3 | nothing else | `GET /api/recommendations` | - |
| shipping | high | 4 | checkout | `POST /api/checkout` | - |
| email | medium | 4 | nothing else | none | - |
| image-provider | low | 2 | nothing else | none | - |
| kafka | low | 6 | accounting, fraud-detection | none | - |
| load-generator | low | 1 | nothing else | none | - |
| telemetry-docs | none | 2 | nothing else | none | - |

## Judgements behind the table

- checkout -> email: The order still completes. The customer gets no confirmation email, and nothing retries it. (`src/checkout/main.go:334`)
- checkout -> kafka: The order still completes. Messages queue in memory for retry, so accounting and fraud checks fall behind. (`src/checkout/main.go:640`)
- product pages -> currency: Product prices need currency only when the shopper is not using US dollars. (`src/frontend/services/ProductCatalog.service.ts:12`)

## Connections

| From | To | Configured | Used in code |
| --- | --- | --- | --- |
| cart | valkey-cart | compose.yaml:98 | src/cart/src/Program.cs:25 |
| checkout | cart | compose.yaml:139 | src/checkout/main.go:122 |
| checkout | currency | compose.yaml:140 | src/checkout/main.go:127 |
| checkout | email | compose.yaml:141 | src/checkout/main.go:132 |
| checkout | payment | compose.yaml:142 | src/checkout/main.go:137 |
| checkout | product-catalog | compose.yaml:143 | src/checkout/main.go:117 |
| checkout | shipping | compose.yaml:144 | src/checkout/main.go:112 |
| checkout | kafka | compose.full.yaml:142 | src/checkout/main.go:142 |
| frontend | ad | compose.yaml:277 | src/frontend/gateways/rpc/Ad.gateway.ts:7 |
| frontend | cart | compose.yaml:278 | src/frontend/gateways/rpc/Cart.gateway.ts:7 |
| frontend | checkout | compose.yaml:279 | src/frontend/gateways/rpc/Checkout.gateway.ts:7 |
| frontend | currency | compose.yaml:280 | src/frontend/gateways/rpc/Currency.gateway.ts:7 |
| frontend | product-catalog | compose.yaml:281 | src/frontend/gateways/rpc/ProductCatalog.gateway.ts:7 |
| frontend | recommendation | compose.yaml:282 | src/frontend/gateways/rpc/Recommendations.gateway.ts:7 |
| frontend | shipping | compose.yaml:283 | src/frontend/gateways/http/Shipping.gateway.ts:6 |
| frontend-proxy | frontend | compose.yaml:346 | src/frontend-proxy/envoy.tmpl.yaml:199 |
| frontend-proxy | load-generator | compose.yaml:347 | src/frontend-proxy/envoy.tmpl.yaml:251 |
| frontend-proxy | image-provider | compose.yaml:356 | src/frontend-proxy/envoy.tmpl.yaml:212 |
| frontend-proxy | telemetry-docs | compose.yaml:372 | src/frontend-proxy/envoy.tmpl.yaml:304 |
| load-generator | frontend-proxy | compose.yaml:446 | not found |
| product-catalog | astronomy-db | compose.yaml:560 | src/product-catalog/main.go:67 |
| recommendation | product-catalog | compose.yaml:634 | src/recommendation/src/main/resources/application.yaml:13 |
| shipping | quote | compose.yaml:683 | src/shipping/src/shipping_service/quote.rs:52 |
| accounting | kafka | compose.full.yaml:26 | src/accounting/Consumer.cs:42 |
| accounting | astronomy-db | compose.full.yaml:38 | src/accounting/Consumer.cs:22 |
| fraud-detection | kafka | compose.full.yaml:71 | src/fraud-detection/src/main/kotlin/frauddetection/main.kt:53 |
