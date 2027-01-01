# opamp-server

[Start here](../../start-here.md)

> This service runs the Go reference OpAMP server from [`open-telemetry/opamp-go`](https://github.com/open-telemetry/opamp-go).

From its own README, [src/opamp-server/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/opamp-server/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Not worked out: the map leaves out telemetry and feature flag links |
| Technology | alpine:3.25 |
| Importance label | none |
| Called by | nothing on the map |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

No named journey reaches it.

## What comes in

No endpoint found by the scanner.

## What goes out

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | alpine:3.25 | [src/opamp-server/Dockerfile:33](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/opamp-server/Dockerfile#L33) |
| Memory limit | 65M | [compose.observability.yaml:155](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.observability.yaml#L155) |
| Health check | yes | [compose.observability.yaml:157](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.observability.yaml#L157) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
