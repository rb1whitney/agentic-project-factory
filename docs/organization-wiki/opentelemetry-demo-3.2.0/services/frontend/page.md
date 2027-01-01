# frontend

[Start here](../../start-here.md)

> The frontend is a [Next.js](https://nextjs.org/) application that is composed by two layers.

From its own README, [src/frontend/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/cart`, `GET /api/data`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/cart`, `POST /api/checkout` (predicted from code) |
| Technology | TypeScript, Next.js, React, gRPC |
| Importance label | critical |
| Called by | [frontend-proxy](../frontend-proxy/page.md) |
| Needs | [ad](../ad/page.md), [cart](../cart/page.md), [checkout](../checkout/page.md), [currency](../currency/page.md), [product-catalog](../product-catalog/page.md), [recommendation](../recommendation/page.md), [shipping](../shipping/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  frontend["frontend"]
  style frontend stroke-width:4px
  ad["ad"]
  cart["cart"]
  checkout["checkout"]
  currency["currency"]
  product_catalog["product-catalog"]
  recommendation["recommendation"]
  shipping["shipping"]
  frontend_proxy["frontend-proxy"]
  frontend --> ad
  frontend --> cart
  frontend --> checkout
  frontend --> currency
  frontend --> product_catalog
  frontend --> recommendation
  frontend --> shipping
  frontend_proxy --> frontend
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | PlaceOrder (checkout), then GetProduct (product-catalog), then Convert (currency) |
| [Get cart](../../workflows.md#get-cart) | GetCart (cart), then GetProduct (product-catalog), then Convert (currency) |
| [List recommendations](../../workflows.md#list-recommendations) | ListRecommendations (recommendation), then GetProduct (product-catalog), then Convert (currency) |
| [Add item](../../workflows.md#add-item) | AddItem (cart), then GetCart (cart) |
| [Get product](../../workflows.md#get-product) | GetProduct (product-catalog), then Convert (currency) |
| [Get ads](../../workflows.md#get-ads) | GetAds (ad) |

## How a journey reaches it

No named journey reaches it.

## What comes in

No endpoint found by the scanner.

## What is inside

4,526 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/frontend/pages/cart/checkout/[orderId]/index.tsx](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/pages/cart/checkout/[orderId]/index.tsx) | `Checkout` |
| [src/frontend/components/CheckoutForm/CheckoutForm.tsx](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/components/CheckoutForm/CheckoutForm.tsx) | `formData` |
| [src/frontend/gateways/Api.gateway.ts](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/Api.gateway.ts) | `Apis`, `get`, `getShippingCost`, `placeOrder`, `listRecommendations`, `addCartItem`, `getProduct`, `getCart`, ... |
| [src/frontend/pages/product/[productId]/index.tsx](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/pages/product/[productId]/index.tsx) | `ProductDetail`, `y` |
| [src/frontend/components/ProductCard/ProductCard.tsx](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/components/ProductCard/ProductCard.tsx) | `ProductCard`, `getImageWithHeaders` |
| [src/frontend/components/CartItems/CartItems.tsx](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/components/CartItems/CartItems.tsx) | `ductList`, `queryFn` |

Which file uses which:

```mermaid
flowchart LR
  p0["cart.ts"]
  p1["Cart.gateway.ts"]
  p2["Ad.provider.tsx"]
  p3["Api.gateway.ts"]
  p4["ProductCatalog.service.ts"]
  p5["ProductCatalog.gateway.ts"]
  p6["CartItems.tsx"]
  p7["Footer.tsx"]
  p8["useClientValue.ts"]
  p9["PlatformFlag.tsx"]
  p10["Currency.gateway.ts"]
  p11["currency.ts"]
  p12["data.ts"]
  p13["Ad.gateway.ts"]
  p14["index.ts"]
  p15["index.ts"]
  p16["recommendations.ts"]
  p17["Recommendations.gateway.ts"]
  p0 --> p1
  p2 --> p3
  p4 --> p5
  p6 --> p3
  p7 --> p8
  p9 --> p8
  p4 --> p10
  p0 --> p4
  p11 --> p10
  p12 --> p13
  p14 --> p4
  p15 --> p4
  p16 --> p17
  p16 --> p4
```

## What goes out

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [ad](../ad/page.md) | assumed to break | [compose.yaml:277](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L277) | [src/frontend/gateways/rpc/Ad.gateway.ts:7](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Ad.gateway.ts#L7) | `AdService.GetAds` [src/frontend/gateways/rpc/Ad.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Ad.gateway.ts#L14) | yes |
| [cart](../cart/page.md) | assumed to break | [compose.yaml:278](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L278) | [src/frontend/gateways/rpc/Cart.gateway.ts:7](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L7) | `CartService.AddItem` [src/frontend/gateways/rpc/Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L19), `CartService.EmptyCart` [src/frontend/gateways/rpc/Cart.gateway.ts:24](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L24), `CartService.GetCart` [src/frontend/gateways/rpc/Cart.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L14) | yes |
| [checkout](../checkout/page.md) | assumed to break | [compose.yaml:279](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L279) | [src/frontend/gateways/rpc/Checkout.gateway.ts:7](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Checkout.gateway.ts#L7) | `CheckoutService.PlaceOrder` [src/frontend/gateways/rpc/Checkout.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Checkout.gateway.ts#L14) | yes |
| [currency](../currency/page.md) | assumed to break | [compose.yaml:280](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L280) | [src/frontend/gateways/rpc/Currency.gateway.ts:7](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L7) | `CurrencyService.Convert` [src/frontend/gateways/rpc/Currency.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L14), `CurrencyService.GetSupportedCurrencies` [src/frontend/gateways/rpc/Currency.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L19) | no |
| [product-catalog](../product-catalog/page.md) | assumed to break | [compose.yaml:281](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L281) | [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:7](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L7) | `ProductCatalogService.GetProduct` [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L19), `ProductCatalogService.ListProducts` [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L14) | yes |
| [recommendation](../recommendation/page.md) | assumed to break | [compose.yaml:282](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L282) | [src/frontend/gateways/rpc/Recommendations.gateway.ts:7](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Recommendations.gateway.ts#L7) | `RecommendationService.ListRecommendations` [src/frontend/gateways/rpc/Recommendations.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Recommendations.gateway.ts#L14) | yes |
| [shipping](../shipping/page.md) | assumed to break | [compose.yaml:283](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L283) | [src/frontend/gateways/http/Shipping.gateway.ts:6](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/http/Shipping.gateway.ts#L6) | `POST /get-quote` [src/frontend/gateways/http/Shipping.gateway.ts:31](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/http/Shipping.gateway.ts#L31) | no |

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | gcr.io/distroless/nodejs26-debian13:nonroot | [src/frontend/Dockerfile:51](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/Dockerfile#L51) |
| Memory limit | 250M | [compose.yaml:270](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L270) |
| Health check | yes | [compose.yaml:296](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L296) |

36 direct libraries read from [src/frontend/package.json](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/package.json).

<details><summary>Libraries</summary>

- @bufbuild/protobuf 2.17.0
- @grpc/grpc-js 1.14.7
- @openfeature/flagd-provider 0.18.0
- @openfeature/flagd-web-provider 0.8.0
- @openfeature/react-sdk 1.4.1
- @opentelemetry/api 1.10.0
- @opentelemetry/auto-instrumentations-node 0.84.1
- @opentelemetry/baggage-span-processor 0.6.1
- @opentelemetry/browser-instrumentation 0.13.0
- @opentelemetry/browser-sdk 0.9.2
- @opentelemetry/core 3.1.2
- @opentelemetry/exporter-logs-otlp-grpc 0.302.0
- @opentelemetry/exporter-metrics-otlp-grpc 0.302.0
- @opentelemetry/exporter-trace-otlp-grpc 0.302.0
- @opentelemetry/resource-detector-alibaba-cloud 0.41.1
- @opentelemetry/resource-detector-aws 3.2.1
- @opentelemetry/resource-detector-container 0.9.3
- @opentelemetry/resource-detector-gcp 0.61.1
- @opentelemetry/resources 3.1.2
- @opentelemetry/sdk-logs 3.1.2
- @opentelemetry/sdk-metrics 3.1.2
- @opentelemetry/sdk-node 0.302.0
- @opentelemetry/sdk-trace 3.1.2
- @opentelemetry/semantic-conventions 1.45.0
- @tanstack/react-query 5.108.5
- cookies-next 6.2.0
- currency-symbol-map 5.1.0
- dotenv 18.0.10
- dotenv-expand 1000.0.0
- next 16.5.0
- pino 10.4.0
- react 19.3.1
- react-dom 19.3.1
- sharp 0.35.6
- styled-components 6.7.0
- uuid 14.0.3

</details>

## Tests

None found in its folder.

## Gaps

- **One slow service holds up others.** No time limit is set on 13 calls to other services (add item, empty cart, place order, request, get image with headers, ...), so one that hangs holds up this service too ([src/frontend/gateways/rpc/Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L19)).
- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
