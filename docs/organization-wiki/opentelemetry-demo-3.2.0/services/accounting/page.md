# accounting

[Start here](../../start-here.md)

> This service consumes new orders from a Kafka topic.

From its own README, [src/accounting/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | No prediction: nothing on the map calls it |
| Technology | C#, Entity Framework, Kafka client, PostgreSQL client |
| Importance label | low |
| Called by | nothing on the map |
| Needs | [kafka](../kafka/page.md), [astronomy-db](../astronomy-db/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  accounting["accounting"]
  style accounting stroke-width:4px
  kafka[("kafka")]
  astronomy_db[("astronomy-db")]
  kafka -.-> accounting
  accounting --> astronomy_db
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers read later, then save (astronomy-db) |

## How a journey reaches it

No named journey reaches it.

## What comes in

No endpoint found by the scanner.

## What is inside

427 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/accounting/Consumer.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Consumer.cs) | `BuildConfig`, `ProcessMessage`, `ExecuteAsync`, `BuildConsumer`, `Consumer`, `OnConfiguring`, `Dispose` |
| [src/accounting/Log.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Log.cs) | `OrderReceivedMessage`, `ConsumeError`, `DuplicateOrderSkipped`, `KafkaConnecting`, `OrderParsingFailed`, `ConsumerClosing` |
| [src/accounting/Helpers.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Helpers.cs) | `FilterRelevant`, `OutputInOrder`, `SecretsPattern`, `IsSensitive` |

## What goes out

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [kafka](../kafka/page.md) | shopper sees no error, seen in a test | [compose.full.yaml:26](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L26) | [src/accounting/Consumer.cs:42](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Consumer.cs#L42) | - | yes |
| [astronomy-db](../astronomy-db/page.md) | assumed to break | [compose.full.yaml:38](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L38) | [src/accounting/Consumer.cs:22](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Consumer.cs#L22) | - | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | mcr.microsoft.com/dotnet/aspnet:11.0.1 | [src/accounting/Dockerfile:36](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Dockerfile#L36) |
| Memory limit | 250M | [compose.full.yaml:23](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.full.yaml#L23) |
| Health check | not found | - |

7 direct libraries read from [src/accounting/Accounting.csproj](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Accounting.csproj).

<details><summary>Libraries</summary>

- Confluent.Kafka 2.16.0
- EFCore.NamingConventions 11.0.0
- Google.Protobuf 3.36.2
- Grpc.Tools 2.86.0
- Microsoft.Extensions.Logging 11.0.0
- Npgsql.EntityFrameworkCore.PostgreSQL 11.0.0
- OpenTelemetry.AutoInstrumentation 1.20.0

</details>

## Tests

- [src/accounting/tests/Accounting.Tests.csproj](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/tests/Accounting.Tests.csproj)
- [src/accounting/tests/ConsumerTests.cs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/tests/ConsumerTests.cs)
- [src/accounting/tests/packages.lock.json](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/tests/packages.lock.json)

## Gaps

- **Failed messages never retried.** Messages are marked as done on a timer, even if handling them failed, so a failed one is never retried ([src/accounting/Consumer.cs:169](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/accounting/Consumer.cs#L169)).
- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No health check in its deployment settings.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
