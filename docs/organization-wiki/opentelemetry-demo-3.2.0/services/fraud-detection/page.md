# fraud-detection

[Start here](../../start-here.md)

> This service receives new orders by a Kafka topic and returns cases which are suspected of fraud.

From its own README, [src/fraud-detection/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | No prediction: nothing on the map calls it |
| Technology | Kotlin, gRPC, Kafka client |
| Importance label | low |
| Called by | nothing on the map |
| Needs | [kafka](../kafka/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  fraud_detection["fraud-detection"]
  style fraud_detection stroke-width:4px
  kafka[("kafka")]
  kafka -.-> fraud_detection
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers read later |

## How a journey reaches it

No named journey reaches it.

## What comes in

No endpoint found by the scanner.

## What is inside

316 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/fraud-detection/src/main/kotlin/frauddetection/main.kt](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/main/kotlin/frauddetection/main.kt) | `main`, `getFeatureFlagValue`, `getBooleanFeatureFlagValue` |
| [src/fraud-detection/src/main/kotlin/frauddetection/KafkaSecurity.kt](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/main/kotlin/frauddetection/KafkaSecurity.kt) | `configureKafkaSecurity`, `jaasEscape` |
| [src/fraud-detection/src/main/java/frauddetection/OrderMetrics.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/main/java/frauddetection/OrderMetrics.java) | `record`, `OrderMetrics` |

Which file uses which:

```mermaid
flowchart LR
  p0["main.kt"]
  p1["OrderMetrics.java"]
  p2["KafkaSecurity.kt"]
  p0 --> p1
  p0 --> p2
```

## What goes out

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

23 direct libraries read from [src/fraud-detection/build.gradle.kts](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/build.gradle.kts).

<details><summary>Libraries</summary>

- com.google.protobuf:protobuf-java ${protobufVersion}
- org.junit:junit-bom 6.1.3
- io.opentelemetry:opentelemetry-sdk-testing 1.68.0
- org.apache.kafka:kafka-clients 4.4.0
- com.google.api.grpc:proto-google-common-protos 2.82.0
- io.grpc:grpc-protobuf ${grpcVersion}
- io.grpc:grpc-stub ${grpcVersion}
- io.grpc:grpc-netty ${grpcVersion}
- io.grpc:grpc-services ${grpcVersion}
- io.opentelemetry:opentelemetry-api 1.68.0
- io.opentelemetry:opentelemetry-sdk 1.68.0
- io.opentelemetry:opentelemetry-extension-annotations 1.18.0
- org.apache.logging.log4j:log4j-core 2.26.1
- org.slf4j:slf4j-api 2.0.20
- com.google.protobuf:protobuf-kotlin ${protobufVersion}
- dev.openfeature:sdk 1.23.0
- dev.openfeature.contrib.providers:flagd 0.15.0
- javax.annotation:javax.annotation-api 1.3.2
- org.xerial.snappy:snappy-java 1.1.10.12
- at.yawk.lz4:lz4-java 1.15.0
- com.fasterxml.jackson.core:jackson-databind 2.23.0
- com.google.protobuf:protoc ${protobufVersion}
- io.grpc:protoc-gen-grpc-java ${grpcVersion}

</details>

## Tests

- [src/fraud-detection/src/test/java/frauddetection/OrderMetricsTest.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/test/java/frauddetection/OrderMetricsTest.java)
- [src/fraud-detection/src/test/kotlin/frauddetection/MainTest.kt](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/fraud-detection/src/test/kotlin/frauddetection/MainTest.kt)

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No health check in its deployment settings.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
