# email

[Start here](../../start-here.md)

> The Email service "sends" an email to the customer with their order details by rendering it as a log message. It expects a JSON payload like:

From its own README, [src/email/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/email/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks no shopper action (seen in an outage test) |
| Technology | Ruby, Sinatra |
| Importance label | medium |
| Called by | [checkout](../checkout/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  email["email"]
  style email stroke-width:4px
  checkout["checkout"]
  checkout --> email
```

## Workflows it is part of

| Workflow | What it does there |
| --- | --- |
| [Place order](../../workflows.md#place-order) | answers POST /send_order_confirmation |

## How a journey reaches it

- [checkout](../checkout/page.md), carries on without email

## What comes in

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `POST /send_order_confirmation` | HTTP | [src/email/email_server.rb:60](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/email/email_server.rb#L60) | [checkout](../checkout/page.md) [src/checkout/main.go:534](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L534) |

## What is inside

121 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/email/email_server.rb](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/email/email_server.rb) | `send_email`, `build_feature_flag_provider` |

## What goes out

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | docker.io/library/ruby:4.0.5-alpine3.22 | [src/email/Dockerfile:14](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/email/Dockerfile#L14) |
| Memory limit | 100M | [compose.yaml:231](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L231) |
| Health check | yes | [compose.yaml:247](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L247) |

18 direct libraries read from [src/email/Gemfile](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/email/Gemfile).

<details><summary>Libraries</summary>

- net-smtp ~> 0.5.1
- pony ~> 1.13
- puma ~> 8.0
- sinatra ~> 4.2
- rackup ~> 2.3
- google-protobuf ~> 4.36.2
- ostruct not pinned here
- opentelemetry-sdk ~> 1.13
- opentelemetry-common ~> 0.25
- opentelemetry-logs-sdk ~> 0.8
- opentelemetry-metrics-sdk ~> 0.22
- opentelemetry-exporter-otlp ~> 0.36
- opentelemetry-exporter-otlp-metrics ~> 0.15
- opentelemetry-exporter-otlp-logs ~> 0.7
- opentelemetry-instrumentation-all ~> 0.101
- openfeature-sdk ~> 0.8
- openfeature-flagd-provider ~> 0.1
- openfeature-ofrep-provider ~> 0.2

</details>

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.
- The shared API file describes it as gRPC `EmailService` ([pb/demo.proto:199](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/pb/demo.proto#L199)), but it serves HTTP.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
