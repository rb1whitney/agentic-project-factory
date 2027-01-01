# cart

[Start here](../../start-here.md)

> This service stores user shopping carts in Valkey.

From its own README, [src/cart/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/cart`, `POST /api/cart`, `POST /api/checkout` (predicted from code) |
| Technology | C#, gRPC, Redis client |
| Importance label | high |
| Called by | [checkout](../checkout/page.md), [frontend](../frontend/page.md) |
| Needs | [valkey-cart](../valkey-cart/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  cart["cart"]
  style cart stroke-width:4px
  valkey_cart[("valkey-cart")]
  checkout["checkout"]
  frontend["frontend"]
  cart --> valkey_cart
  checkout --> cart
  frontend --> cart
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers GetCart, then answers EmptyCart, then read (valkey-cart), then save (valkey-cart) |
| [Get cart](../../workflows.md#get-cart) | answers GetCart, then read (valkey-cart) |
| [Add item](../../workflows.md#add-item) | answers AddItem, then answers GetCart, then read (valkey-cart), then save (valkey-cart) |

## How a journey reaches it

- [checkout](../checkout/page.md), needs cart

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `CartService.AddItem` | gRPC | [src/cart/src/services/CartService.cs:13](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/CartService.cs#L13) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L19) |
| `CartService.EmptyCart` | gRPC | [src/cart/src/services/CartService.cs:13](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/CartService.cs#L13) | [checkout](../checkout/page.md) [src/checkout/main.go:466](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L466), [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Cart.gateway.ts:24](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L24) |
| `CartService.GetCart` | gRPC | [src/cart/src/services/CartService.cs:13](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/CartService.cs#L13) | [checkout](../checkout/page.md) [src/checkout/main.go:458](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L458), [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Cart.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L14) |

## What is inside

934 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/cart/src/cartstore/ValkeyCartStore.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cartstore/ValkeyCartStore.cs) | `EnsureRedisConnected`, `AddItemAsync`, `GetCartAsync`, `ValkeyCartStore`, `EmptyCartAsync`, `ReconcileMemoryPressureAsync`, `Ping`, `IsOutOfMemory`, ... |
| [src/cart/src/Log.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/Log.cs) | `AddItemAsync`, `ValkeyMemoryPressureEnabled`, `ValkeyMemoryPressureDisabled`, `ValkeyWriteOutOfMemory`, `ValkeyMemoryPressureFailed`, `HealthCheckRequest`, `HealthWatchRequest`, `RedisSmallTestOutOfMemory`, ... |
| [src/cart/src/services/HealthCheckService.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/HealthCheckService.cs) | `Check`, `CheckHealthAsync`, `Watch`, `ConvertToGrpcStatus`, `HealthServiceImpl`, `MatchesService`, `ReadinessCheck` |
| [src/cart/src/cartstore/ValkeyMemoryPressure.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cartstore/ValkeyMemoryPressure.cs) | `ReconcileAsync` |
| [src/cart/src/services/CartService.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/CartService.cs) | `EmptyCart`, `GetCart`, `AddItem`, `CartService` |
| [src/cart/src/OpAmpClientSetup.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/OpAmpClientSetup.cs) | `StartAsync` |

Which file uses which:

```mermaid
flowchart LR
  p0["CartService.cs"]
  p1["ValkeyCartStore.cs"]
  p2["ValkeyMemoryPressure.cs"]
  p3["ValkeyMemoryPressureService.cs"]
  p0 --> p1
  p1 --> p2
  p3 --> p1
```

## What goes out

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [valkey-cart](../valkey-cart/page.md) | breaks, seen in a test | [compose.yaml:98](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L98) | [src/cart/src/Program.cs:25](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/Program.cs#L25) | - | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | mcr.microsoft.com/dotnet/runtime-deps:11.0.1-alpine3.24 | [src/cart/src/Dockerfile:45](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/Dockerfile#L45) |
| Memory limit | 160M | [compose.yaml:90](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L90) |
| Health check | not found | - |

17 direct libraries read from [src/cart/src/cart.csproj](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/cart.csproj).

<details><summary>Libraries</summary>

- Grpc.AspNetCore 2.85.0
- Grpc.AspNetCore.HealthChecks 2.85.0
- Grpc.Net.Client 2.85.0
- OpenTelemetry.Exporter.OpenTelemetryProtocol 1.21.0
- OpenTelemetry.Extensions.Hosting 1.21.0
- OpenTelemetry.Instrumentation.GrpcNetClient 1.21.0-beta.1
- OpenTelemetry.Instrumentation.Http 1.21.0
- OpenTelemetry.Instrumentation.Process 1.21.0-rc.1
- OpenTelemetry.Instrumentation.StackExchangeRedis 1.21.0-beta.1
- OpenTelemetry.OpAmp.Client 0.11.0-alpha.1
- OpenTelemetry.Instrumentation.Runtime 1.21.0
- OpenTelemetry.Resources.Container 1.21.0-beta.1
- OpenTelemetry.Resources.Host 1.21.0-beta.1
- StackExchange.Redis 3.5.0
- OpenFeature.Providers.Flagd 0.8.2
- OpenFeature 2.14.2
- OpenFeature.Hosting 2.14.2

</details>

## Tests

- [src/cart/tests/CartServiceTests.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/tests/CartServiceTests.cs)
- [src/cart/tests/ValkeyMemoryPressureTests.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/tests/ValkeyMemoryPressureTests.cs)
- [src/cart/tests/cart.tests.csproj](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/tests/cart.tests.csproj)
- [src/cart/tests/packages.lock.json](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/tests/packages.lock.json)

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No health check in its deployment settings.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
