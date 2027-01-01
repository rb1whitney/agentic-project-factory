# frontend-proxy

[Start here](../../start-here.md)

> This service acts as a reverse proxy for the various user-facing web interfaces.

From its own README, [src/frontend-proxy/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend-proxy/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `GET /api/cart`, `GET /api/data`, `GET /api/products/{id}`, `GET /api/recommendations`, `POST /api/cart`, `POST /api/checkout` (predicted from code) |
| Technology | envoy:v1.40.2 |
| Importance label | critical |
| Called by | nothing on the map |
| Needs | [frontend](../frontend/page.md), [load-generator](../load-generator/page.md), [image-provider](../image-provider/page.md), [telemetry-docs](../telemetry-docs/page.md) |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  frontend_proxy["frontend-proxy"]
  style frontend_proxy stroke-width:4px
  frontend["frontend"]
  load_generator["load-generator"]
  image_provider["image-provider"]
  telemetry_docs["telemetry-docs"]
  frontend_proxy --> frontend
  frontend_proxy --> load_generator
  frontend_proxy --> image_provider
  frontend_proxy --> telemetry_docs
```

## How a journey reaches it

No named journey reaches it.

## What comes in

No endpoint found by the scanner.

## What goes out

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [frontend](../frontend/page.md) | assumed to break | [compose.yaml:346](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L346) | [src/frontend-proxy/envoy.tmpl.yaml:199](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend-proxy/envoy.tmpl.yaml#L199) | - | yes |
| [load-generator](../load-generator/page.md) | assumed to break | [compose.yaml:347](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L347) | [src/frontend-proxy/envoy.tmpl.yaml:251](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend-proxy/envoy.tmpl.yaml#L251) | - | no |
| [image-provider](../image-provider/page.md) | assumed to break | [compose.yaml:356](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L356) | [src/frontend-proxy/envoy.tmpl.yaml:212](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend-proxy/envoy.tmpl.yaml#L212) | - | no |
| [telemetry-docs](../telemetry-docs/page.md) | assumed to break | [compose.yaml:372](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L372) | [src/frontend-proxy/envoy.tmpl.yaml:304](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend-proxy/envoy.tmpl.yaml#L304) | - | no |

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | envoyproxy/envoy:v1.40.2 | [src/frontend-proxy/Dockerfile:4](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/frontend-proxy/Dockerfile#L4) |
| Memory limit | 90M | [compose.yaml:339](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L339) |
| Health check | yes | [compose.yaml:376](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L376) |

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.
- The predicted impact has never been tested.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
