# fraud-detection

[Start here](../../start-here.md)

> This service receives new orders by a Kafka topic and returns cases which are suspected of fraud.

From its own README, [src/fraud-detection/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | No prediction: nothing on the map calls it |
| Importance label | low |
| Called by | nothing on the map |
| Needs | [kafka](../kafka/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

No named journey reaches it.

## What it offers

No endpoint found by the scanner.

## What it needs

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [kafka](../kafka/page.md) | shopper sees no error, seen in a test | [compose.full.yaml:70](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L70) | [src/fraud-detection/src/main/kotlin/frauddetection/main.kt:53](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/main/kotlin/frauddetection/main.kt#L53) | - | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | gcr.io/distroless/java17-debian12:nonroot | [src/fraud-detection/Dockerfile:26](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/Dockerfile#L26) |
| Memory limit | 300M | [compose.full.yaml:65](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L65) |
| Health check | not found | - |

Library list not readable yet.

## Tests

- [src/fraud-detection/src/test/java/frauddetection/OrderMetricsTest.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/test/java/frauddetection/OrderMetricsTest.java)
- [src/fraud-detection/src/test/kotlin/frauddetection/MainTest.kt](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/test/kotlin/frauddetection/MainTest.kt)

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No health check in its deployment settings.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
