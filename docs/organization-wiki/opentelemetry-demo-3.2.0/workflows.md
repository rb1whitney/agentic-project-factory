# Workflows

[Start here](start-here.md)

What happens behind each thing a customer does, in the order the code does it. Worked out from code,
not from traffic. A step may run only sometimes, or once per item. Dotted arrows happen later.

## Place order

```mermaid
sequenceDiagram
  participant Customer as Customer
  participant frontend as frontend
  participant checkout as checkout
  participant cart as cart
  participant valkey_cart as valkey-cart
  participant product_catalog as product-catalog
  participant astronomy_db as astronomy-db
  participant currency as currency
  participant shipping as shipping
  participant quote as quote
  participant payment as payment
  participant email as email
  participant kafka as kafka
  participant accounting as accounting
  participant fraud_detection as fraud-detection
  Customer->>frontend: POST /api/checkout
  frontend->>checkout: PlaceOrder
  checkout->>cart: GetCart
  cart->>valkey_cart: read
  checkout->>product_catalog: GetProduct
  product_catalog->>astronomy_db: read
  checkout->>currency: Convert
  checkout->>shipping: POST /get-quote
  shipping->>quote: POST /getquote
  checkout->>payment: Charge
  checkout->>shipping: POST /ship-order
  checkout->>cart: EmptyCart
  cart->>valkey_cart: save
  checkout->>email: POST /send_order_confirmation
  checkout->>kafka: publish
  kafka--)accounting: read later
  accounting--)astronomy_db: save
  kafka--)fraud_detection: read later
  frontend->>product_catalog: GetProduct
  frontend->>currency: Convert
```

| # | From | To | What | In the code |
| --- | --- | --- | --- | --- |
| 1 | [frontend](services/frontend/page.md) | [checkout](services/checkout/page.md) | PlaceOrder | [src/frontend/gateways/rpc/Checkout.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Checkout.gateway.ts#L14) |
| 2 | [checkout](services/checkout/page.md) | [cart](services/cart/page.md) | GetCart | [src/checkout/main.go:458](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L458) |
| 3 | [cart](services/cart/page.md) | [valkey-cart](services/valkey-cart/page.md) | read | [src/cart/src/cartstore/ValkeyCartStore.cs:264](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cartstore/ValkeyCartStore.cs#L264) |
| 4 | [checkout](services/checkout/page.md) | [product-catalog](services/product-catalog/page.md) | GetProduct | [src/checkout/main.go:476](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L476) |
| 5 | [product-catalog](services/product-catalog/page.md) | [astronomy-db](services/astronomy-db/page.md) | read | [src/product-catalog/main.go:278](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L278) |
| 6 | [checkout](services/checkout/page.md) | [currency](services/currency/page.md) | Convert | [src/checkout/main.go:493](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L493) |
| 7 | [checkout](services/checkout/page.md) | [shipping](services/shipping/page.md) | POST /get-quote | [src/checkout/main.go:429](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L429) |
| 8 | [shipping](services/shipping/page.md) | [quote](services/quote/page.md) | POST /getquote | [src/shipping/src/shipping_service/quote.rs:68](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service/quote.rs#L68) |
| 9 | [checkout](services/checkout/page.md) | [payment](services/payment/page.md) | Charge | [src/checkout/main.go:512](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L512) |
| 10 | [checkout](services/checkout/page.md) | [shipping](services/shipping/page.md) | POST /ship-order | [src/checkout/main.go:566](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L566) |
| 11 | [checkout](services/checkout/page.md) | [cart](services/cart/page.md) | EmptyCart | [src/checkout/main.go:466](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L466) |
| 12 | [cart](services/cart/page.md) | [valkey-cart](services/valkey-cart/page.md) | save | [src/cart/src/cartstore/ValkeyCartStore.cs:238](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cartstore/ValkeyCartStore.cs#L238) |
| 13 | [checkout](services/checkout/page.md) | [email](services/email/page.md) | POST /send_order_confirmation | [src/checkout/main.go:539](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L539) |
| 14 | [checkout](services/checkout/page.md) | [kafka](services/kafka/page.md) | publish | [src/checkout/main.go:617](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L617) |
| 15 | [kafka](services/kafka/page.md) | [accounting](services/accounting/page.md) | read later (later) | [src/checkout/main.go:617](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L617) |
| 16 | [accounting](services/accounting/page.md) | [astronomy-db](services/astronomy-db/page.md) | save (later) | [src/accounting/Consumer.cs:130](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Consumer.cs#L130) |
| 17 | [kafka](services/kafka/page.md) | [fraud-detection](services/fraud-detection/page.md) | read later (later) | [src/checkout/main.go:617](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L617) |
| 18 | [frontend](services/frontend/page.md) | [product-catalog](services/product-catalog/page.md) | GetProduct | [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L19) |
| 19 | [frontend](services/frontend/page.md) | [currency](services/currency/page.md) | Convert | [src/frontend/gateways/rpc/Currency.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L14) |

## Get cart

```mermaid
sequenceDiagram
  participant Customer as Customer
  participant frontend as frontend
  participant cart as cart
  participant valkey_cart as valkey-cart
  participant product_catalog as product-catalog
  participant astronomy_db as astronomy-db
  participant currency as currency
  Customer->>frontend: GET /api/cart
  frontend->>cart: GetCart
  cart->>valkey_cart: read
  frontend->>product_catalog: GetProduct
  product_catalog->>astronomy_db: read
  frontend->>currency: Convert
```

| # | From | To | What | In the code |
| --- | --- | --- | --- | --- |
| 1 | [frontend](services/frontend/page.md) | [cart](services/cart/page.md) | GetCart | [src/frontend/gateways/rpc/Cart.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L14) |
| 2 | [cart](services/cart/page.md) | [valkey-cart](services/valkey-cart/page.md) | read | [src/cart/src/cartstore/ValkeyCartStore.cs:264](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cartstore/ValkeyCartStore.cs#L264) |
| 3 | [frontend](services/frontend/page.md) | [product-catalog](services/product-catalog/page.md) | GetProduct | [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L19) |
| 4 | [product-catalog](services/product-catalog/page.md) | [astronomy-db](services/astronomy-db/page.md) | read | [src/product-catalog/main.go:278](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L278) |
| 5 | [frontend](services/frontend/page.md) | [currency](services/currency/page.md) | Convert | [src/frontend/gateways/rpc/Currency.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L14) |

## List recommendations

```mermaid
sequenceDiagram
  participant Customer as Customer
  participant frontend as frontend
  participant recommendation as recommendation
  participant product_catalog as product-catalog
  participant astronomy_db as astronomy-db
  participant currency as currency
  Customer->>frontend: GET /api/recommendations
  frontend->>recommendation: ListRecommendations
  recommendation->>product_catalog: ListProducts
  product_catalog->>astronomy_db: read
  frontend->>product_catalog: GetProduct
  frontend->>currency: Convert
```

| # | From | To | What | In the code |
| --- | --- | --- | --- | --- |
| 1 | [frontend](services/frontend/page.md) | [recommendation](services/recommendation/page.md) | ListRecommendations | [src/frontend/gateways/rpc/Recommendations.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Recommendations.gateway.ts#L14) |
| 2 | [recommendation](services/recommendation/page.md) | [product-catalog](services/product-catalog/page.md) | ListProducts | [src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java:150](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java#L150) |
| 3 | [product-catalog](services/product-catalog/page.md) | [astronomy-db](services/astronomy-db/page.md) | read | [src/product-catalog/main.go:226](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L226) |
| 4 | [frontend](services/frontend/page.md) | [product-catalog](services/product-catalog/page.md) | GetProduct | [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L19) |
| 5 | [frontend](services/frontend/page.md) | [currency](services/currency/page.md) | Convert | [src/frontend/gateways/rpc/Currency.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L14) |

## Add item

```mermaid
sequenceDiagram
  participant Customer as Customer
  participant frontend as frontend
  participant cart as cart
  participant valkey_cart as valkey-cart
  Customer->>frontend: POST /api/cart
  frontend->>cart: AddItem
  cart->>valkey_cart: read
  cart->>valkey_cart: save
  frontend->>cart: GetCart
```

| # | From | To | What | In the code |
| --- | --- | --- | --- | --- |
| 1 | [frontend](services/frontend/page.md) | [cart](services/cart/page.md) | AddItem | [src/frontend/gateways/rpc/Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L19) |
| 2 | [cart](services/cart/page.md) | [valkey-cart](services/valkey-cart/page.md) | read | [src/cart/src/cartstore/ValkeyCartStore.cs:156](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cartstore/ValkeyCartStore.cs#L156) |
| 3 | [cart](services/cart/page.md) | [valkey-cart](services/valkey-cart/page.md) | save | [src/cart/src/cartstore/ValkeyCartStore.cs:184](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cartstore/ValkeyCartStore.cs#L184) |
| 4 | [frontend](services/frontend/page.md) | [cart](services/cart/page.md) | GetCart | [src/frontend/gateways/rpc/Cart.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L14) |

## Get product

```mermaid
sequenceDiagram
  participant Customer as Customer
  participant frontend as frontend
  participant product_catalog as product-catalog
  participant astronomy_db as astronomy-db
  participant currency as currency
  Customer->>frontend: GET /api/products/{id}
  frontend->>product_catalog: GetProduct
  product_catalog->>astronomy_db: read
  frontend->>currency: Convert
```

| # | From | To | What | In the code |
| --- | --- | --- | --- | --- |
| 1 | [frontend](services/frontend/page.md) | [product-catalog](services/product-catalog/page.md) | GetProduct | [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L19) |
| 2 | [product-catalog](services/product-catalog/page.md) | [astronomy-db](services/astronomy-db/page.md) | read | [src/product-catalog/main.go:278](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L278) |
| 3 | [frontend](services/frontend/page.md) | [currency](services/currency/page.md) | Convert | [src/frontend/gateways/rpc/Currency.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L14) |

## Get ads

```mermaid
sequenceDiagram
  participant Customer as Customer
  participant frontend as frontend
  participant ad as ad
  Customer->>frontend: GET /api/data
  frontend->>ad: GetAds
```

| # | From | To | What | In the code |
| --- | --- | --- | --- | --- |
| 1 | [frontend](services/frontend/page.md) | [ad](services/ad/page.md) | GetAds | [src/frontend/gateways/rpc/Ad.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Ad.gateway.ts#L14) |
