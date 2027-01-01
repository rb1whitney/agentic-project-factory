# quote

[Start here](../../start-here.md)

> The Quote Service calculates the shipping costs, based on the number of items to be shipped.

From its own README, [src/quote/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/quote/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks `POST /api/checkout` (seen in an outage test) |
| Importance label | low |
| Called by | [shipping](../shipping/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

- [checkout](../checkout/page.md), needs [shipping](../shipping/page.md), needs quote

## What it offers

| Endpoint | Type | Declared | Called from |
| --- | --- | --- | --- |
| `POST /getquote` | HTTP | [src/quote/app/routes.php:52](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/quote/app/routes.php#L52) | [shipping](../shipping/page.md) [src/shipping/src/shipping_service/quote.rs:56](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/shipping/src/shipping_service/quote.rs#L56) |

## What it needs

No other service on the map. Telemetry and feature flags are left out.

## Stack

| | | |
| --- | --- | --- |
| Language | PHP >= 8.5 | [src/quote/composer.json:6](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/quote/composer.json#L6) |
| Runs on | docker.io/library/php:8.5.13-cli-alpine3.24 | [src/quote/Dockerfile:21](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/quote/Dockerfile#L21) |
| Memory limit | 40M | [compose.yaml:588](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L588) |
| Health check | yes | [compose.yaml:602](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/compose.yaml#L602) |

13 direct libraries read from [src/quote/composer.json](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/quote/composer.json).

<details><summary>Libraries</summary>

- monolog/monolog 3.13.0
- open-telemetry/api 1.13.0
- open-telemetry/sdk 1.19.0
- open-telemetry/exporter-otlp 1.7.0
- open-telemetry/opentelemetry-auto-slim 1.5.1
- open-telemetry/detector-container 1.4.0
- open-telemetry/opentelemetry-logger-monolog 1.3.1
- guzzlehttp/guzzle 8.6.2
- php-di/php-di 7.1.1
- php-di/slim-bridge 3.4.1
- react/http 1.12.0
- slim/psr7 1.8.1
- slim/slim 4.16.1

</details>

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.
- Labelled low importance, but losing it breaks `POST /api/checkout`.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

- **AI suggestion, unconfirmed:** If a request arrives without an item count, this looks like it answers 0 instead of an error, so shipping would be free. Shipping always sends the count today, so it would only matter to a new caller. ([src/quote/app/routes.php:47](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/quote/app/routes.php#L47)) Written by Claude.
