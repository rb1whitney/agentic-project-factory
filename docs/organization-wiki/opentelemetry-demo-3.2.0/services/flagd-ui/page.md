# flagd-ui

[Start here](../../start-here.md)

> This application provides a user interface for configuring the feature flags of the flagd service.

From its own README, [src/flagd-ui/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Not worked out: the map leaves out telemetry and feature flag links |
| Technology | Elixir, Phoenix |
| Importance label | low |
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
| Runs on | docker.io/debian:trixie-20261123-slim | [src/flagd-ui/Dockerfile:86](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/Dockerfile#L86) |
| Memory limit | 200M | [compose.yaml:746](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L746) |
| Health check | yes | [compose.yaml:759](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L759) |

23 direct libraries read from [src/flagd-ui/mix.exs](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/flagd-ui/mix.exs).

<details><summary>Libraries</summary>

- phoenix ~> 1.8.18
- phoenix_html ~> 4.4.0
- phoenix_live_reload == 1.7.0
- phoenix_live_view ~> 1.2.13
- floki == 0.38.5
- lazy_html == 0.1.16
- phoenix_live_dashboard ~> 0.9.1
- esbuild ~> 0.10.1
- tailwind ~> 0.5.2
- swoosh ~> 1.31.0
- req ~> 0.7.5
- telemetry_metrics ~> 1.2.0
- telemetry_poller ~> 1.3.0
- gettext ~> 1.1.0
- jason ~> 1.4.5
- dns_cluster ~> 0.3.1
- bandit ~> 1.15.0
- credo == 1.7.19
- opentelemetry ~> 1.7.0
- opentelemetry_api ~> 1.5.0
- opentelemetry_exporter ~> 1.11.0
- opentelemetry_phoenix ~> 2.0.1
- opentelemetry_bandit ~> 0.3.0

</details>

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
