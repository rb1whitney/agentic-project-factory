# OpenTelemetry demo shop 3.2.0

**How current is this?** Built from 3.2.0 (`a099e92e31`, 2026-12-10). Newer code (`a062719f84`, 2026-12-29) has 85 commits that this page does not cover. No longer found there: messages lost in an outage (checkout).

Generated from commit `a099e92e31`. Built by a program; notes name their author.

> This repository contains the OpenTelemetry Astronomy Shop, a microservice-based distributed system intended to illustrate the implementation of OpenTelemetry in a near real-world environment.

## How it fits together

```mermaid
flowchart LR
  subgraph g0["Way in"]
    frontend_proxy["frontend-proxy"]
  end
  subgraph g1["Services"]
    cart["cart"]
    checkout["checkout"]
    currency["currency"]
    email["email"]
    payment["payment"]
    product_catalog["product-catalog"]
    shipping["shipping"]
    frontend["frontend"]
    ad["ad"]
    recommendation["recommendation"]
    load_generator["load-generator"]
    image_provider["image-provider"]
    telemetry_docs["telemetry-docs"]
    quote["quote"]
    accounting["accounting"]
    fraud_detection["fraud-detection"]
  end
  subgraph g2["Data and queues"]
    valkey_cart[("valkey-cart")]
    kafka[("kafka")]
    astronomy_db[("astronomy-db")]
  end
  cart --> valkey_cart
  checkout --> cart
  checkout --> currency
  checkout --> email
  checkout --> payment
  checkout --> product_catalog
  checkout --> shipping
  checkout --> kafka
  frontend --> ad
  frontend --> cart
  frontend --> checkout
  frontend --> currency
  frontend --> product_catalog
  frontend --> recommendation
  frontend --> shipping
  frontend_proxy --> frontend
  frontend_proxy --> load_generator
  frontend_proxy --> image_provider
  frontend_proxy --> telemetry_docs
  product_catalog --> astronomy_db
  recommendation --> product_catalog
  shipping --> quote
  kafka -.-> accounting
  accounting --> astronomy_db
  kafka -.-> fraud_detection
```

Arrows point from caller to called. Dotted arrows are messages read later. Telemetry and feature flags
connect to almost everything, so they are left out.

To zoom in: this picture, then a service's page, then the files inside it, then the line of code.

## Read these first

Ranked by risks found, what stops with them, and how many services use them.

1. [checkout](services/checkout/page.md): 4 ways to lose money, orders or data; 1 customer action stops with it; 1 service uses it
2. [frontend](services/frontend/page.md): 6 customer actions stop with it; 1 service uses it
3. [product-catalog](services/product-catalog/page.md): 4 customer actions stop with it; 3 services use it
4. [frontend-proxy](services/frontend-proxy/page.md): 6 customer actions stop with it
5. [astronomy-db](services/astronomy-db/page.md): 4 customer actions stop with it; 2 services use it

## Top workflows

| A customer wants to | Request | Goes through |
| --- | --- | --- |
| [Place order](workflows.md#place-order) | `POST /api/checkout` | frontend, checkout, cart, valkey-cart, product-catalog, astronomy-db, currency, shipping, quote, payment, email, kafka, accounting, fraud-detection |
| [Get cart](workflows.md#get-cart) | `GET /api/cart` | frontend, cart, valkey-cart, product-catalog, astronomy-db, currency |
| [List recommendations](workflows.md#list-recommendations) | `GET /api/recommendations` | frontend, recommendation, product-catalog, astronomy-db, currency |
| [Add item](workflows.md#add-item) | `POST /api/cart` | frontend, cart, valkey-cart |
| [Get product](workflows.md#get-product) | `GET /api/products/{id}` | frontend, product-catalog, astronomy-db, currency |
| [Get ads](workflows.md#get-ads) | `GET /api/data` | frontend, ad |

Each link opens a diagram and every step with its line of code.
What [place an order](journeys/place-order.md) can and cannot survive without.

## Decisions

[10 choices the code shows](decisions.md), what each costs, and the reason where someone wrote one (1 of them).

## What is tied together

| How | Services | Why it matters |
| --- | --- | --- |
| Shared database | accounting, product-catalog | all use astronomy-db, but not the same tables. If it stops, all of them stop |
| Several calls | checkout, cart | checkout uses 2 operations: EmptyCart, GetCart |
| Several calls | checkout, shipping | checkout uses 2 operations: POST /get-quote, POST /ship-order |
| Several calls | frontend, cart | frontend uses 2 operations: AddItem, GetCart |
| Long chain | frontend, checkout, cart, product-catalog, currency, shipping, quote, payment, email | "Place order" waits on all 9 of these |

No two services regularly change together.
Changes are counted over 2,634 commits, leaving out any that touch over four services.
History before a service's folder was renamed is not counted.

## What could go wrong

- **Paid, but no order** ([checkout](services/checkout/page.md)): If "ship order" fails after "charge" succeeds, the customer has paid and gets an error, and nothing gives the money back.
- **Charged twice** ([checkout](services/checkout/page.md)): Sending "charge" twice charges twice: nothing in the request marks a repeat.
- **Messages lost in an outage** ([checkout](services/checkout/page.md)): Messages are sent without waiting for the queue to confirm them, so an outage loses them silently.
- **Failed messages never retried** ([accounting](services/accounting/page.md)): Messages are marked as done on a timer, even if handling them failed, so a failed one is never retried.
- **Failure nobody sees** ([checkout](services/checkout/page.md)): If "empty cart" fails, nobody is told and the work carries on as if it succeeded.

Found by reading the code. [Fixes, places in the code and slow calls](what-could-go-wrong.md).

[What happened when it was broken on purpose](brief.md).

## Services

| Service | What it is | Technology | Called by | Uses | If it stops |
| --- | --- | --- | --- | --- | --- |
| [checkout](services/checkout/page.md) | This service provides checkout services for the application | Go, gRPC, Kafka client | 1 | 7 | 1 customer action (predicted) |
| [frontend](services/frontend/page.md) | The frontend is a Next.js application that is composed by two layers | TypeScript, Next.js, React, gRPC | 1 | 7 | 6 customer actions (predicted) |
| [product-catalog](services/product-catalog/page.md) | Answers `GetProduct`, `ListProducts`, `SearchProducts` | Go, gRPC, PostgreSQL client | 3 | 1 | 4 customer actions (predicted) |
| [frontend-proxy](services/frontend-proxy/page.md) | This service acts as a reverse proxy for the various user-facing web interfaces | envoy:v1.40.2 | 0 | 4 | 6 customer actions (predicted) |
| [astronomy-db](services/astronomy-db/page.md) | PostgreSQL database | postgres:19.0 | 2 | 0 | 4 customer actions (predicted) |
| [cart](services/cart/page.md) | This service stores user shopping carts in Valkey | C#, gRPC, Redis client | 2 | 1 | 3 customer actions (predicted) |
| [valkey-cart](services/valkey-cart/page.md) | In-memory data store | valkey:9.2.1-alpine3.24 | 1 | 0 | 3 customer actions (tested) |
| [currency](services/currency/page.md) | The Currency Service does the conversion from one currency to another | C++, gRPC | 2 | 0 | 1 customer action (predicted) |
| [shipping](services/shipping/page.md) | The Shipping service queries `quote` for price quote, provides tracking IDs, and the impression of order fulfillment & shipping processes | Rust, Actix Web | 2 | 1 | 1 customer action (predicted) |
| [accounting](services/accounting/page.md) | This service consumes new orders from a Kafka topic | C#, Entity Framework, Kafka client, PostgreSQL client | 0 | 2 | No prediction: nothing on the map calls it |
| [kafka](services/kafka/page.md) | This is used as a message queue service to connect the checkout service with the accounting and fraud detection services | kafka:4.4.0 | 3 | 0 | No customer actions (tested) |
| [ad](services/ad/page.md) | The Ad service provides advertisement based on context keys | Java, gRPC | 1 | 0 | 1 customer action (predicted) |
| [payment](services/payment/page.md) | This service is responsible for processing and validating payments through the application | JavaScript, gRPC | 1 | 0 | 1 customer action (tested) |
| [quote](services/quote/page.md) | The Quote Service calculates the shipping costs, based on the number of items to be shipped | PHP, Slim | 1 | 0 | 1 customer action (tested) |
| [recommendation](services/recommendation/page.md) | This service provides recommendations for other products based on the currently selected product | Java, gRPC | 1 | 1 | 1 customer action (predicted) |
| [email](services/email/page.md) | The Email service "sends" an email to the customer with their order details by rendering it as a log message | Ruby, Sinatra | 1 | 0 | No customer actions (tested) |
| [image-provider](services/image-provider/page.md) | nginx web server | nginx-unprivileged:1.29.3-alpine3.22-otel | 1 | 0 | No customer actions (predicted) |
| [load-generator](services/load-generator/page.md) | The load generator creates simulated traffic to the demo | Python, Flask, Locust | 1 | 0 | No customer actions (predicted) |
| [telemetry-docs](services/telemetry-docs/page.md) | This service generates and hosts comprehensive documentation for the OpenTelemetry Demo's telemetry schema using OpenTelemetry Weaver, MkDocs, and nginx with OpenTelemetry instrumentation | nginx-unprivileged:1.31.2-alpine3.23-otel | 1 | 0 | No customer actions (predicted) |
| [flagd](services/flagd/page.md) | Feature flag service | flagd:v0.19.0 | 0 | 0 | Not known |
| [flagd-ui](services/flagd-ui/page.md) | This application provides a user interface for configuring the feature flags of the flagd service | Elixir, Phoenix | 0 | 0 | Not known |
| [otel-collector](services/otel-collector/page.md) | Collects telemetry and passes it on | opentelemetry-collector-contrib:0.166.0 | 0 | 0 | Not known |
| [fraud-detection](services/fraud-detection/page.md) | This service receives new orders by a Kafka topic and returns cases which are suspected of fraud | Kotlin, gRPC, Kafka client | 0 | 1 | No prediction: nothing on the map calls it |
| [jaeger](services/jaeger/page.md) | Stores and shows traces | jaeger:2.23.0 | 0 | 0 | Not known |
| [grafana](services/grafana/page.md) | Dashboards | grafana:13.3.2 | 0 | 0 | Not known |
| [prometheus](services/prometheus/page.md) | Stores metrics | prometheus:v3.16.0 | 0 | 0 | Not known |
| [opensearch](services/opensearch/page.md) | Search and log store | opensearch:3.10.1 | 0 | 0 | Not known |
| [opamp-server](services/opamp-server/page.md) | This service runs the Go reference OpAMP server from `open-telemetry/opamp-go` | alpine:3.25 | 0 | 0 | Not known |

The [full map](service-map.md) has every connection.
