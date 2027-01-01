# product-catalog

[Start here](../../start-here.md)

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/cart`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/checkout` (predicted from code) |
| Technology | Go, gRPC, PostgreSQL client |
| Importance label | high |
| Called by | [checkout](../checkout/page.md), [frontend](../frontend/page.md), [recommendation](../recommendation/page.md) |
| Needs | [astronomy-db](../astronomy-db/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  product_catalog["product-catalog"]
  style product_catalog stroke-width:4px
  checkout["checkout"]
  frontend["frontend"]
  astronomy_db[("astronomy-db")]
  recommendation["recommendation"]
  checkout --> product_catalog
  frontend --> product_catalog
  product_catalog --> astronomy_db
  recommendation --> product_catalog
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers GetProduct, then read (astronomy-db) |
| [Get cart](../../workflows.md#get-cart) | answers GetProduct, then read (astronomy-db) |
| [List recommendations](../../workflows.md#list-recommendations) | answers ListProducts, then answers GetProduct, then read (astronomy-db) |
| [Get product](../../workflows.md#get-product) | answers GetProduct, then read (astronomy-db) |

## How a journey reaches it

- [checkout](../checkout/page.md), needs product-catalog

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `ProductCatalogService.GetProduct` | gRPC | [src/product-catalog/main.go:200](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L200) | [checkout](../checkout/page.md) [src/checkout/main.go:476](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L476), [frontend](../frontend/page.md) [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L19) |
| `ProductCatalogService.ListProducts` | gRPC | [src/product-catalog/main.go:200](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L200) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/ProductCatalog.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/ProductCatalog.gateway.ts#L14), [recommendation](../recommendation/page.md) [src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java:151](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java#L151) |
| `ProductCatalogService.SearchProducts` | gRPC | [src/product-catalog/main.go:200](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L200) | no caller found |

## What is inside

901 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/product-catalog/main.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go) | `main`, `GetProduct`, `initDatabase`, `getProductFromDB`, `getProductsFromRows`, `searchProductsFromDB`, `SearchProducts`, `triggerLockContention`, ... |
| [src/product-catalog/opamp.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/opamp.go) | `startOpAMPClient`, `prepareOpAMPIdentity`, `Debugf`, `Errorf` |
| [src/product-catalog/otel.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/otel.go) | `initOpenTelemetry`, `initMeterProvider`, `initResource`, `initLoggerProvider`, `initTracerProvider` |
| [src/product-catalog/flags/flags_gen.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/flags/flags_gen.go) | `String` |

Which file uses which:

```mermaid
flowchart LR
  p0["main.go"]
  p1["opamp.go"]
  p2["otel.go"]
  p0 --> p1
  p0 --> p2
```

## What goes out

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [astronomy-db](../astronomy-db/page.md) | assumed to break | [compose.yaml:557](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L557) | [src/product-catalog/main.go:67](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main.go#L67) | - | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | Go 1.26.0 | [src/product-catalog/go.mod:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/go.mod#L3) |
| Runs on | gcr.io/distroless/static-debian12:nonroot | [src/product-catalog/Dockerfile:24](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/Dockerfile#L24) |
| Memory limit | 20M | [compose.yaml:541](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L541) |
| Health check | yes | [compose.yaml:558](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L558) |

22 direct libraries read from [src/product-catalog/go.mod](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/go.mod).

<details><summary>Libraries</summary>

- github.com/XSAM/otelsql 0.44.0
- github.com/lib/pq 1.12.3
- github.com/open-feature/go-sdk 1.20.0
- github.com/open-feature/go-sdk-contrib/hooks/open-telemetry 0.3.8
- github.com/open-feature/go-sdk-contrib/providers/flagd 0.8.1
- github.com/open-feature/go-sdk-contrib/providers/ofrep 0.1.7
- github.com/open-telemetry/opamp-go 0.25.0
- go.opentelemetry.io/contrib/bridges/otelslog 0.21.0
- go.opentelemetry.io/contrib/instrumentation/google.golang.org/grpc/otelgrpc 0.72.0
- go.opentelemetry.io/contrib/instrumentation/runtime 0.72.0
- go.opentelemetry.io/otel 1.48.0
- go.opentelemetry.io/otel/exporters/otlp/otlplog/otlploghttp 0.24.0
- go.opentelemetry.io/otel/exporters/otlp/otlpmetric/otlpmetrichttp 1.48.0
- go.opentelemetry.io/otel/exporters/otlp/otlptrace/otlptracehttp 1.48.0
- go.opentelemetry.io/otel/log/global 1.48.0
- go.opentelemetry.io/otel/metric 1.48.0
- go.opentelemetry.io/otel/sdk 1.48.0
- go.opentelemetry.io/otel/sdk/log 1.48.0
- go.opentelemetry.io/otel/sdk/metric 1.48.0
- go.opentelemetry.io/otel/trace 1.48.0
- google.golang.org/grpc 1.85.0
- google.golang.org/protobuf 1.36.12

</details>

## Tests

- [src/product-catalog/main_test.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/main_test.go)
- [src/product-catalog/opamp_test.go](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/product-catalog/opamp_test.go)

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
