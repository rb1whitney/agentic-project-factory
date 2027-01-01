# telemetry-docs

[Start here](../../start-here.md)

> This service generates and hosts comprehensive documentation for the OpenTelemetry Demo's telemetry schema using [OpenTelemetry Weaver](https://github.com/open-telemetry/weaver), [MkDocs](https://www.mkdocs.org/), and [nginx with OpenTelemetry instrumentation](https://github.com/nginxinc/nginx-otel).

From its own README, [src/telemetry-docs/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/telemetry-docs/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks no shopper action (predicted from code) |
| Technology | nginx-unprivileged:1.31.2-alpine3.23-otel |
| Importance label | none |
| Called by | [frontend-proxy](../frontend-proxy/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  telemetry_docs["telemetry-docs"]
  style telemetry_docs stroke-width:4px
  frontend_proxy["frontend-proxy"]
  frontend_proxy --> telemetry_docs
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
| Runs on | docker.io/nginxinc/nginx-unprivileged:1.31.2-alpine3.23-otel | [src/telemetry-docs/Dockerfile:43](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/telemetry-docs/Dockerfile#L43) |
| Memory limit | 100M | [compose.yaml:785](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L785) |
| Health check | yes | [compose.yaml:794](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L794) |

29 direct libraries read from [src/telemetry-docs/requirements.txt](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/telemetry-docs/requirements.txt).

<details><summary>Libraries</summary>

- babel 2.19.0
- backrefs 8.3.1
- certifi 2026.11.20
- charset-normalizer 3.5.3
- click 8.5.1
- colorama 0.4.6
- ghp-import 2.1.0
- idna 3.21
- jinja2 3.1.6
- markdown 3.11.4
- markupsafe 3.0.4
- mergedeep 1.3.4
- mkdocs 1.6.1
- mkdocs-get-deps 0.2.2
- mkdocs-material 9.8.2
- mkdocs-material-extensions 1.3.1
- packaging 26.4
- paginate 0.5.7
- pathspec 1.1.1
- platformdirs 4.14.9
- pygments 2.21.0
- pymdown-extensions 13.1.2
- python-dateutil 4.0.0
- pyyaml 6.0.4
- pyyaml-env-tag 1.1
- requests 2.34.2
- tzdata 2026.6
- urllib3 2.8.0
- watchdog 7.1.1

</details>

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
