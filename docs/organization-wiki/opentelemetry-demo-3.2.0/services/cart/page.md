# cart

[Start here](../../start-here.md)

> This service stores user shopping carts in Valkey.

From its own README, [src/cart/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/cart`, `POST /api/cart`, `POST /api/checkout` (predicted from code) |
| Importance label | high |
| Called by | [checkout](../checkout/page.md), [frontend](../frontend/page.md) |
| Needs | [valkey-cart](../valkey-cart/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

- [checkout](../checkout/page.md), needs cart

## What it offers

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `CartService.AddItem` | gRPC | [src/cart/src/services/CartService.cs:13](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/CartService.cs#L13) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Cart.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L19) |
| `CartService.EmptyCart` | gRPC | [src/cart/src/services/CartService.cs:13](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/CartService.cs#L13) | [checkout](../checkout/page.md) [src/checkout/main.go:466](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L466), [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Cart.gateway.ts:24](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L24) |
| `CartService.GetCart` | gRPC | [src/cart/src/services/CartService.cs:13](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/cart/src/services/CartService.cs#L13) | [checkout](../checkout/page.md) [src/checkout/main.go:458](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L458), [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Cart.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Cart.gateway.ts#L14) |

## What it needs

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

Library list not readable yet.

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
