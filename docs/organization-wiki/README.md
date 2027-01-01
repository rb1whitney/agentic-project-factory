# Organization wiki: what it finds in a system you have never seen

Scripts read a system's code and explain what depends on what, what breaks, and where money or orders can be lost. This page shows the results on a public shop, the [OpenTelemetry demo](https://github.com/open-telemetry/opentelemetry-demo) 3.2.0, with 28 services. That was the latest release on 1 January 2027.

**Does it still hold in newer code?** Checked against commit `a062719f`, 85 commits after 3.2.0:

- **Double charge:** yes. The same test gives the same result.
- **Orders lost when Kafka stops:** the cause has been changed. Checkout now [waits for Kafka to confirm](https://github.com/open-telemetry/opentelemetry-demo/blob/a062719f847b8875b3ca0ce4fdf9b83f7ec5adbc/src/checkout/kafka/producer.go#L83) and retries, and the scripts no longer flag it. The outage test has not been repeated on that code.

## The main finding: one failed step can charge a customer twice

Checkout charges the card before the shipment is booked. If booking fails, a customer who tries again pays twice and gets nothing.

| Checkout step | If it fails | Code |
| --- | --- | --- |
| Get cart, prices, shipping quote | Nothing charged | [main.go:235](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L235) |
| Charge card | Order stops | [main.go:260](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L260) |
| **Book shipping** | **Paid, error returned, no refund step** | [main.go:283](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L283) |
| Empty cart | Ignored, not logged | [main.go:297](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L297) |
| Send email | Logged, order continues | [main.go:326](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L326) |
| **Send to Kafka** | **Shopper sees success, but the order can vanish (3.2.0 only; changed since)** | [main.go:343](https://github.com/open-telemetry/opentelemetry-demo/blob/a099e92e31106ccd7466378655365bcafbfd5ccf/src/checkout/main.go#L343) |

Checkout has 5 of the 7 risks found in 3.2.0.

**Ask the team:** Who refunds a failed shipment? Can each order carry one charge key? Who would notice missing orders?

The scripts found the separate risks. AI joined them into this explanation, and the test below checked it.

## Is it true? It was tested

The shop's real checkout code ran unchanged, with stand-ins for the services around it. The customer buys a $105 order and tries once more after an error.

| What happens | Charged | Orders |
| --- | ---: | ---: |
| Everything works | $105 | 1 |
| Shipping is completely down | $0 | 0 |
| **Only the booking step fails** | **$210** | **0** |

Run it yourself: [double_charge_test.go](opentelemetry-demo-3.2.0/evidence/double_charge_test.go). It does not include the real payment service or the shop's web page.

## Can it predict an outage?

Five services were really stopped, one at a time, after the predictions were fixed.

- **29 of 30 outcomes were right.** The fairer score is 5 of 6 predicted breaks, since always saying "nothing breaks" would score 25.
- **The one miss hid lost orders.** With Kafka stopped, shoppers still saw success. Checkout marked 129 orders as sent, but Kafka held 25. This is 3.2.0 behaviour; newer code handles it differently.

Details and limits are in the [test results](opentelemetry-demo-3.2.0/results.md).

## What it looks like

![Service map with the path from the shopper to the payment service highlighted in red, beside a list of what breaks](opentelemetry-demo-3.2.0/images/payment-stops.png)

To click around in it, download the repository and open `docs/organization-wiki/opentelemetry-demo-3.2.0/demo.html` in a browser. GitHub shows HTML files as code.

## Read more

- [Start here](opentelemetry-demo-3.2.0/start-here.md): the whole system, and which services to read first
- [What could go wrong](opentelemetry-demo-3.2.0/what-could-go-wrong.md): all 7 risks, with fixes
- [Checkout](opentelemetry-demo-3.2.0/services/checkout/page.md): a full service page
- [Workflows](opentelemetry-demo-3.2.0/workflows.md): each customer action, step by step

## What does not work yet

- The ask box cannot answer "where could we lose money?" or "what should I read first?"
- Its Kafka answer leaves out the 129 and 25 order counts.
- Only checkout has an explanation like the one above, and it was written for this page. The scripts do not produce it.
- This kind of page needs Docker Compose. Kubernetes systems do not get one yet.
- Nobody has timed whether people find answers faster with it.
