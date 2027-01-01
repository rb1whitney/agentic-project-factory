# load-generator

[Start here](../../start-here.md)

> The load generator creates simulated traffic to the demo.

From its own README, [src/load-generator/README.md:3](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/load-generator/README.md#L3).

## At a glance

| | |
| --- | --- |
| If it stops | Breaks no shopper action (predicted from code) |
| Importance label | low |
| Called by | [frontend-proxy](../frontend-proxy/page.md) |
| Needs | nothing on the map |
| Owner | @open-telemetry/demo-approvers (shared default, nobody specific), [.github/CODEOWNERS:5](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/.github/CODEOWNERS#L5) |
| Who to call | not filled in |

## How a journey reaches it

No named journey reaches it.

## What it offers

No endpoint found by the scanner.

## What it needs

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

Library list not readable yet.

## Tests

None found in its folder.

## Gaps

- No specific owner. Everything unclaimed falls to @open-telemetry/demo-approvers.
- No tests found in its folder.

## Notes

From [notes.yaml](notes.yaml), which the generator never changes.

Nothing written yet.
