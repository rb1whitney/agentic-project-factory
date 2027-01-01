# load-generator

[Start here](../../start-here.md)

> The load generator creates simulated traffic to the demo.

From its own README, [src/load-generator/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/load-generator/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks no shopper action (predicted from code) |
| Technology | Python, Flask, Locust |
| Importance label | low |
| Called by | [frontend-proxy](../frontend-proxy/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

```mermaid
flowchart LR
  load_generator["load-generator"]
  style load_generator stroke-width:4px
  frontend_proxy["frontend-proxy"]
  frontend_proxy --> load_generator
```

## How a journey reaches it

No named journey reaches it.

## What comes in

No endpoint found by the scanner.

## What is inside

304 lines of code. The files that do the most:

| File | What it can do |
| --- | --- |
| [src/load-generator/locustfile.py](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/load-generator/locustfile.py) | `add_product_to_cart`, `open_cart_page_and_change_currency`, `add_to_cart`, `on_start`, `checkout_multi`, `ask_agent`, `checkout`, `get_recommendations`, ... |

## What goes out

| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |
| --- | --- | --- | --- | --- | --- |
| [frontend-proxy](../frontend-proxy/page.md) | assumed to break | [compose.yaml:445](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L445) | not found | - | yes |

## Stack

| | | |
| --- | --- | --- |
| Language | not found | - |
| Runs on | base | [src/load-generator/Dockerfile:15](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/load-generator/Dockerfile#L15) |
| Memory limit | 1500M | [compose.yaml:438](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L438) |
| Health check | yes | [compose.yaml:462](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L462) |

62 direct libraries read from [src/load-generator/requirements.txt](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/load-generator/requirements.txt).

<details><summary>Libraries</summary>

- bidict 0.24.1
- blinker 1.9.0
- brotli 1.2.1
- certifi 2026.11.20
- charset-normalizer 3.5.3
- click 8.5.1
- configargparse 1.10.2
- flask 3.1.3
- flask-cors 6.0.5
- flask-login 0.6.3
- gevent 26.9.0
- geventhttpclient 2.6.2
- googleapis-common-protos 1.76.0
- greenlet 3.5.6
- h11 0.16.0
- idna 3.21
- iniconfig 2.3.1
- itsdangerous 2.2.0
- jinja2 3.1.6
- locust 2.48.0
- locust-plugins 5.0.3
- markupsafe 3.0.4
- msgpack 1.2.4
- openfeature-hooks-opentelemetry 0.3.1
- openfeature-provider-ofrep 0.3.0
- openfeature-sdk 0.11.0
- opentelemetry-api 1.46.1
- opentelemetry-exporter-http-transport 0.67b1
- opentelemetry-exporter-otlp-common 0.67b1
- opentelemetry-exporter-otlp-proto-common 1.46.1
- opentelemetry-exporter-otlp-proto-http 1.46.1
- opentelemetry-instrumentation 0.67b1
- opentelemetry-instrumentation-jinja2 0.67b1
- opentelemetry-instrumentation-logging 0.67b1
- opentelemetry-instrumentation-requests 0.67b1
- opentelemetry-instrumentation-system-metrics 0.67b1
- opentelemetry-instrumentation-urllib3 0.67b1
- opentelemetry-proto 1.46.1
- opentelemetry-sdk 1.46.1
- opentelemetry-semantic-conventions 0.67b1
- opentelemetry-util-http 0.67b1
- packaging 26.4
- playwright 1.65.3
- pluggy 1.7.0
- protobuf 7.36.2
- psutil 7.2.2
- pygments 2.21.0
- pytest 9.2.0
- python-engineio 4.15.2
- python-json-logger 4.2.0
- python-socketio 5.19.0
- pyzmq 27.3.0
- requests 2.34.2
- simple-websocket 1.1.0
- typing-extensions 4.16.0
- urllib3 2.8.0
- websocket-client 1.9.2
- werkzeug 3.1.9
- wrapt 2.5.2
- wsproto 1.3.2
- zope-event 6.2
- zope-interface 8.7

</details>

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
