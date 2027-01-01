import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import lab


def span(i, parent=None, kind=2, **attrs):
    rows = [{"key": k.replace("_", "."), "value": {"stringValue": v}} for k, v in attrs.items()]
    return {"spanId": i, "parentSpanId": parent, "kind": kind, "attributes": rows}


def trace(service, *spans):
    res = {"attributes": [{"key": "service.name", "value": {"stringValue": service}}]}
    return json.dumps({"resourceSpans": [{"resource": res, "scopeSpans": [{"spans": list(spans)}]}]})


class Lab(unittest.TestCase):
    def test_refuses_anything_that_reaches_beyond_the_lab(self):
        ok = {"volumes": [{"type": "bind", "source": "/lab/x"}], "ports": [{"host_ip": "127.0.0.1"}]}
        lab.check_safe({"services": {"a": ok}}, [Path("/lab")])
        for bad in (
            {"volumes": [{"type": "bind", "source": "/"}]},
            {"volumes": [{"type": "bind", "source": "/var/run/docker.sock"}]},
            {"volumes": [{"type": "bind", "source": "/lab/../etc"}]},
            {"ports": [{"target": 1}]},
            {"privileged": True},
            {"network_mode": "host"},
        ):
            with self.assertRaises(SystemExit):
                lab.check_safe({"services": {"a": bad}}, [Path("/lab")])

    def test_reads_calls_between_services_and_to_stores_but_not_inside_one(self):
        store = span("4", "3", 3, server_address="db")
        lines = [trace("a", span("1"), span("2", "1", 3)), trace("b", span("3", "2"), store)]
        self.assertEqual(set(lab.observed(lines, {"a", "b", "db"})), {("a", "b"), ("b", "db")})


if __name__ == "__main__":
    unittest.main()
