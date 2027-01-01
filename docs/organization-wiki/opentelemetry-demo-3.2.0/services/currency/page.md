# currency

[Start here](../../start-here.md)

> The Currency Service does the conversion from one currency to another. It is a C++ based service.

From its own README, [src/currency/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/currency/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/checkout` (predicted from code) |
| Technology | C++, gRPC |
| Importance label | high |
| Called by | [checkout](../checkout/page.md), [frontend](../frontend/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  currency["currency"]
  style currency stroke-width:4px
  checkout["checkout"]
  frontend["frontend"]
  checkout --> currency
  frontend --> currency
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers Convert |
| [Get cart](../../workflows.md#get-cart) | answers Convert |
| [List recommendations](../../workflows.md#list-recommendations) | answers Convert |
| [Get product](../../workflows.md#get-product) | answers Convert |

## How a journey reaches it

- [checkout](../checkout/page.md), needs currency

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `CurrencyService.Convert` | gRPC | [src/currency/src/server.cpp:141](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/currency/src/server.cpp#L141) | [checkout](../checkout/page.md) [src/checkout/main.go:493](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L493), [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Currency.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L14) |
| `CurrencyService.GetSupportedCurrencies` | gRPC | [src/currency/src/server.cpp:141](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/currency/src/server.cpp#L141) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Currency.gateway.ts:19](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Currency.gateway.ts#L19) |

## What goes out

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | base | [src/currency/Dockerfile:51](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/currency/Dockerfile#L51) |
| Memory limit | 20M | [compose.yaml:195](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L195) |
| Health check | yes | [compose.yaml:208](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L208) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
