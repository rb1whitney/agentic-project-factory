# ad

[Start here](../../start-here.md)

> The Ad service provides advertisement based on context keys. If no context keys are provided then it returns random ads.

From its own README, [src/ad/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/data` (predicted from code) |
| Importance label | medium |
| Called by | [frontend](../frontend/page.md) |
| Needs | nothing on the map |
| Owner | jack-berg, mateuszrzeszutek, trask, [.github/component_owners.yml:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/component_owners.yml#L5) |
| Who to call | not filled in |

## How a journey reaches it

No named journey reaches it.

## What it offers

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `AdService.GetAds` | gRPC | [src/ad/src/main/java/oteldemo/AdService.java:163](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/src/main/java/oteldemo/AdService.java#L163) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Ad.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Ad.gateway.ts#L14) |

## What it needs

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | docker.io/library/eclipse-temurin:24.0.2_12-jre | [src/ad/Dockerfile:22](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/Dockerfile#L22) |
| Memory limit | 300M | [compose.yaml:45](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L45) |
| Health check | yes | [compose.yaml:63](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L63) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No tests found in its folder.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
