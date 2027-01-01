# ad

[Start here](../../start-here.md)

> The Ad service provides advertisement based on context keys. If no context keys are provided then it returns random ads.

From its own README, [src/ad/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/data` (predicted from code) |
| Technology | Java, gRPC |
| Importance label | medium |
| Called by | [frontend](../frontend/page.md) |
| Needs | nothing on the map |
| Owner | jack-berg, mateuszrzeszutek, trask, [.github/component_owners.yml:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/component_owners.yml#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  ad["ad"]
  style ad stroke-width:4px
  frontend["frontend"]
  frontend --> ad
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Get ads](../../workflows.md#get-ads) | answers GetAds |

## How a journey reaches it

No named journey reaches it.

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `AdService.GetAds` | gRPC | [src/ad/src/main/java/oteldemo/AdService.java:163](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/src/main/java/oteldemo/AdService.java#L163) | [frontend](../frontend/page.md) [src/frontend/gateways/rpc/Ad.gateway.ts:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend/gateways/rpc/Ad.gateway.ts#L14) |

## What is inside

638 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/ad/src/main/java/oteldemo/AdService.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/src/main/java/oteldemo/AdService.java) | `getAds`, `createAdsMap`, `start`, `getRandomAds`, `main`, `getAdsByCategory`, `stop`, `blockUntilShutdown`, ... |
| [src/ad/src/main/java/oteldemo/problempattern/GarbageCollectionTrigger.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/src/main/java/oteldemo/problempattern/GarbageCollectionTrigger.java) | `doExecute`, `GarbageCollectionTrigger`, `finalize` |
| [src/ad/src/main/java/oteldemo/problempattern/CPULoad.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/src/main/java/oteldemo/problempattern/CPULoad.java) | `spawnLoadWorkers`, `execute`, `stopWorkers`, `getInstance`, `run`, `setShouldRun` |
| [src/ad/src/main/java/oteldemo/problempattern/MemoryUtils.java](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/src/main/java/oteldemo/problempattern/MemoryUtils.java) | `getHeapUsage`, `getObjectPendingFinalizationCount`, `MemoryUtils` |

Which file uses which:

```mermaid
flowchart LR
  p0["AdService.java"]
  p1["CPULoad.java"]
  p0 --> p1
```

## What goes out

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | docker.io/library/eclipse-temurin:24.0.2_12-jre | [src/ad/Dockerfile:22](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/Dockerfile#L22) |
| Memory limit | 300M | [compose.yaml:45](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L45) |
| Health check | yes | [compose.yaml:63](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L63) |

19 direct libraries read from [src/ad/build.gradle](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/ad/build.gradle).

<details><summary>Libraries</summary>

- io.opentelemetry:opentelemetry-bom ${opentelemetryVersion}
- io.opentelemetry.instrumentation:opentelemetry-instrumentation-bom ${opentelemetryInstrumentationVersion}
- com.google.api.grpc:proto-google-common-protos 2.82.0
- com.google.protobuf:protobuf-java ${protocVersion}
- javax.annotation:javax.annotation-api 1.3.2
- io.grpc:grpc-protobuf ${grpcVersion}
- io.grpc:grpc-stub ${grpcVersion}
- io.grpc:grpc-netty-shaded ${grpcVersion}
- io.grpc:grpc-services ${grpcVersion}
- org.apache.logging.log4j:log4j-core 2.26.1
- dev.openfeature.contrib.providers:flagd 0.15.0
- dev.openfeature:sdk 1.23.0
- io.prometheus:prometheus-metrics-core ${prometheusMetricsVersion}
- io.prometheus:prometheus-metrics-exporter-httpserver ${prometheusMetricsVersion}
- com.fasterxml.jackson.core:jackson-core ${jacksonVersion}
- com.fasterxml.jackson.core:jackson-databind ${jacksonVersion}
- com.fasterxml.jackson.core:jackson-databind ${jacksonVersion}
- com.google.protobuf:protoc ${protocVersion}
- io.grpc:protoc-gen-grpc-java ${grpcVersion}

</details>

## Tests

None found in its folder.

## Gaps

- No tests found in its folder.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
