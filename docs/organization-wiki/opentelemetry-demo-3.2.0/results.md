# Outage test: OpenTelemetry demo 3.2.0, 31 December 2026

The map was fixed before anything ran (service-map.json, sha256 b47f7ab2...). Five services were stopped one at a time.

- 29 of 30 predictions right. Always answering "nothing breaks" would score 25. Of 6 predicted breaks, 5 happened.
- Miss: Kafka. Predicted that orders would fail. They kept succeeding for the shopper.
- 21 of 26 mapped connections were seen in traces. The other 5 are routes this test never used.
- Found only by running it: after Kafka stopped, checkout kept answering 200 and marking sends as successful, but the
  orders never reached Kafka, even once Kafka was healthy again. Checkout marked 129 sent; Kafka held 25.
  Restarting checkout fixed it.

Limits: one run on one laptop; 13 services with predictions were not stopped; the cause of the lost orders is inferred
from `RequiredAcks = sarama.NoResponse` in src/checkout/kafka/producer.go. Later source replaces that setting, untested.
