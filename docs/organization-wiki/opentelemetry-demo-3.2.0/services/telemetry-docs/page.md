# telemetry-docs

[Start here](../../start-here.md)

> This service generates and hosts comprehensive documentation for the OpenTelemetry Demo's telemetry schema using [OpenTelemetry Weaver](https://github.com/open-telemetry/weaver), [MkDocs](https://www.mkdocs.org/), and [nginx with OpenTelemetry instrumentation](https://github.com/nginxinc/nginx-otel).

From its own README, [src/telemetry-docs/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/telemetry-docs/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks no shopper action (predicted from code) |
| Importance label | none |
| Called by | [frontend-proxy](../frontend-proxy/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

No named journey reaches it.

## What it offers

No endpoint found by the scanner.

## What it needs

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | docker.io/nginxinc/nginx-unprivileged:1.31.2-alpine3.23-otel | [src/telemetry-docs/Dockerfile:43](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/telemetry-docs/Dockerfile#L43) |
| Memory limit | 100M | [compose.yaml:785](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L785) |
| Health check | yes | [compose.yaml:794](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L794) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
