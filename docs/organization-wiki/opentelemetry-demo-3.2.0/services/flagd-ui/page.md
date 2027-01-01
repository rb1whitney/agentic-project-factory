# flagd-ui

[Start here](../../start-here.md)

> This application provides a user interface for configuring the feature flags of the flagd service.

From its own README, [src/flagd-ui/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Not worked out: the map leaves out telemetry and feature flag links |
| Importance label | low |
| Called by | nothing on the map |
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
| Runs on | docker.io/debian:trixie-20261123-slim | [src/flagd-ui/Dockerfile:86](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/Dockerfile#L86) |
| Memory limit | 200M | [compose.yaml:746](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L746) |
| Health check | yes | [compose.yaml:759](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L759) |

Library list not readable yet.

## Tests

- [src/flagd-ui/config/test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/config/test.exs)
- [src/flagd-ui/test/flagd_ui/scheduler_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui/scheduler_test.exs)
- [src/flagd-ui/test/flagd_ui/storage_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui/storage_test.exs)
- [src/flagd-ui/test/flagd_ui_web/controllers/error_html_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui_web/controllers/error_html_test.exs)
- [src/flagd-ui/test/flagd_ui_web/controllers/error_json_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui_web/controllers/error_json_test.exs)
- [src/flagd-ui/test/flagd_ui_web/controllers/feature_controller_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui_web/controllers/feature_controller_test.exs)
- [src/flagd-ui/test/flagd_ui_web/controllers/page_controller_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui_web/controllers/page_controller_test.exs)
- [src/flagd-ui/test/flagd_ui_web/live/navbar_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui_web/live/navbar_test.exs)
- [src/flagd-ui/test/flagd_ui_web/live/scheduler_test.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/flagd_ui_web/live/scheduler_test.exs)
- [src/flagd-ui/test/support/conn_case.ex](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/support/conn_case.ex)
- [src/flagd-ui/test/test_helper.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/test/test_helper.exs)

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
