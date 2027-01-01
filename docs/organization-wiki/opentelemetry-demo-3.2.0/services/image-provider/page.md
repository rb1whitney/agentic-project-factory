# image-provider

[Start here](../../start-here.md)

## At a glance

| | |
| --- | --- |
| If it stops | Breaks no shopper action (predicted from code) |
| Technology | nginx-unprivileged:1.29.3-alpine3.22-otel |
| Importance label | low |
| Called by | [frontend-proxy](../frontend-proxy/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  image_provider["image-provider"]
  style image_provider stroke-width:4px
  frontend_proxy["frontend-proxy"]
  frontend_proxy --> image_provider
```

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
| Runs on | docker.io/nginxinc/nginx-unprivileged:1.29.3-alpine3.22-otel | [src/image-provider/Dockerfile:4](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/image-provider/Dockerfile#L4) |
| Memory limit | 120M | [compose.yaml:405](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L405) |
| Health check | yes | [compose.yaml:415](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L415) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
