# frontend

[Start here](../../start-here.md)

> The frontend is a [Next.js](https://nextjs.org/) application that is composed by two layers.

From its own README, [src/frontend/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/cart`, `GET /api/data`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/cart`, `POST /api/checkout` (predicted from code) |
| Importance label | critical |
| Called by | [frontend-proxy](../frontend-proxy/page.md) |
| Needs | [ad](../ad/page.md), [cart](../cart/page.md), [checkout](../checkout/page.md), [currency](../currency/page.md), [product-catalog](../product-catalog/page.md), [recommendation](../recommendation/page.md), [shipping](../shipping/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

No named journey reaches it.

## What it offers

No endpoint found by the scanner.

## What it needs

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

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- **One slow service holds up others.** No time limit is set on 16 calls to other services (add item, empty cart, place order, request, get image with headers, ...), so one that hangs holds up this service too ([src/frontend/gateways/rpc/Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L19)).
- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
