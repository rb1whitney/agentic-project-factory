# recommendation

[Start here](../../start-here.md)

> This service provides recommendations for other products based on the currently selected product.

From its own README, [src/recommendation/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/recommendations` (predicted from code) |
| Importance label | medium |
| Called by | [frontend](../frontend/page.md) |
| Needs | [product-catalog](../product-catalog/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

No named journey reaches it.

## What it offers

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `RecommendationService.ListRecommendations` | gRPC | [src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java:37](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java#L37) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Recommendations.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Recommendations.gateway.ts#L14) |

## What it needs

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [product-catalog](../product-catalog/page.md) | assumed to break | [compose.yaml:631](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L631) | [src/recommendation/src/main/resources/application.yaml:13](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/src/main/resources/application.yaml#L13) | `ProductCatalogService.ListProducts` [src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java:151](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/src/main/java/oteldemo/recommendation/RecommendationService.java#L151) | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | docker.io/library/eclipse-temurin:24.0.2_12-jre | [src/recommendation/Dockerfile:20](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/Dockerfile#L20) |
| Memory limit | 500M | [compose.yaml:625](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L625) |
| Health check | yes | [compose.yaml:644](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L644) |

Library list not readable yet.

## Tests

- [src/recommendation/src/test/java/oteldemo/recommendation/RecommendationServiceTests.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/recommendation/src/test/java/oteldemo/recommendation/RecommendationServiceTests.java)

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
