#!/usr/bin/env python3
"""Run the OpenTelemetry demo locally, stop services one at a time, and score the service map against what breaks.

  lab.py prepare DEMO_DIR WORK_DIR           write a compose file without host disk, socket or open ports
  lab.py break WORK_DIR SERVICE [SERVICE..]  stop each, probe every shopper action, start it again, wait for recovery
  lab.py score WORK_DIR MAP.json             compare the map with the outages and with the recorded traces
"""

import collections
import concurrent.futures
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE, VERSION, PROJECT = "http://127.0.0.1:8080", "3.2.0", "otel-lab"
COLLECTOR = {
    "receivers": {"otlp": {"protocols": {"grpc": {"endpoint": "0.0.0.0:4317"}, "http": {"endpoint": "0.0.0.0:4318"}}}},
    "processors": {"batch": {}},
    "exporters": {"file": {"path": "/out/traces.jsonl"}, "nop": {}},
    "service": {
        "pipelines": {
            "traces": {"receivers": ["otlp"], "processors": ["batch"], "exporters": ["file"]},
            "metrics": {"receivers": ["otlp"], "exporters": ["nop"]},
            "logs": {"receivers": ["otlp"], "exporters": ["nop"]},
        }
    },
}


def prepare(demo, work):
    work.mkdir(parents=True, exist_ok=True)
    (work / "out").mkdir(exist_ok=True)
    (work / "collector.json").write_text(json.dumps(COLLECTOR))
    cmd = ["/usr/bin/docker-compose", "-f", "compose.yaml", "-f", "compose.full.yaml", "config", "--format", "json"]
    env = {**os.environ, "DEMO_VERSION": VERSION}
    d = json.loads(subprocess.run(cmd, cwd=demo, env=env, check=True, capture_output=True, text=True).stdout)
    for name, s in d["services"].items():
        s.pop("build", None)
        s.pop("ports", None)
        s["restart"] = "no"
        if name == "otel-collector":
            s["image"] = s["image"].rsplit(":", 1)[0] + ":0.167.0"
            s["command"] = ["--config=/etc/collector.json"]
            s.pop("security_opt", None)
            s["volumes"] = [
                {
                    "type": "bind",
                    "source": str(work / "collector.json"),
                    "target": "/etc/collector.json",
                    "read_only": True,
                },
                {"type": "bind", "source": str(work / "out"), "target": "/out"},
            ]
    d["services"]["frontend-proxy"]["ports"] = [
        {"mode": "ingress", "host_ip": "127.0.0.1", "target": 8080, "published": "8080", "protocol": "tcp"}
    ]
    d["services"]["load-generator"]["environment"]["LOCUST_BROWSER_TRAFFIC_ENABLED"] = "false"
    d["services"]["load-generator"]["environment"]["LOCUST_BROWSER_USER_WEIGHT"] = "0"
    d["volumes"].pop("otel-collector-data", None)
    d["name"] = PROJECT
    check_safe(d, [demo, work])
    (work / "compose.json").write_text(json.dumps(d, indent=1))
    print(f"{len(d['services'])} services; no host disk, no container socket, one loopback port")


def check_safe(d, allowed):
    for name, s in d["services"].items():
        for v in s.get("volumes", []):
            where = Path(v["source"]).resolve()
            if v["type"] == "bind" and not any(where.is_relative_to(a.resolve()) for a in allowed):
                sys.exit(f"{name} would mount {v['source']}")
        for p in s.get("ports", []):
            if p.get("host_ip") != "127.0.0.1":
                sys.exit(f"{name} would listen beyond this machine")
        for k in ("privileged", "pid", "network_mode", "cap_add", "devices"):
            if s.get(k):
                sys.exit(f"{name} asks for {k}")


def call(verb, path, body=None, timeout=12):
    req = urllib.request.Request(BASE + path, method=verb, headers={"Content-Type": "application/json"})
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, json.dumps(body).encode() if body else None, timeout=timeout) as r:
            data = r.read()
            return r.status, json.loads(data) if data.strip() else None, time.monotonic() - start
    except urllib.error.HTTPError as e:
        return e.code, None, time.monotonic() - start
    except (OSError, ValueError) as e:
        return type(e).__name__, None, time.monotonic() - start


PRODUCT = "0PUK6V6EV0"
PERSON = {
    "email": "shopper@example.com",
    "address": {
        "streetAddress": "1 Test St",
        "zipCode": "94043",
        "city": "Town",
        "state": "CA",
        "country": "United States",
    },
    "userCurrency": "USD",
    "creditCard": {
        "creditCardNumber": "4432-8015-6152-0454",
        "creditCardExpirationMonth": 1,
        "creditCardExpirationYear": 2039,
        "creditCardCvv": 672,
    },
}


def shopper():
    """One pass over every shopper action the map predicts. Returns {action: (ok, what came back, seconds)}."""
    user = str(uuid.uuid4())
    item = {"item": {"productId": PRODUCT, "quantity": 2}, "userId": user}
    out = {}

    def do(name, good, *a):
        status, data, secs = call(*a)
        out[name] = (status == 200 and bool(good(data)), status, round(secs, 1))

    do("GET /api/products/{id}", lambda d: d["id"] == PRODUCT, "GET", f"/api/products/{PRODUCT}")
    do("GET /api/recommendations", lambda d: d, "GET", f"/api/recommendations?productIds={PRODUCT}")
    do("GET /api/data", lambda d: d, "GET", "/api/data/?contextKeys=telescopes")
    do("POST /api/cart", lambda d: d["items"], "POST", "/api/cart", item)
    do("GET /api/cart", lambda d: d["items"], "GET", f"/api/cart?sessionId={user}&currencyCode=USD")
    do("GET /api/cart (empty)", lambda d: "items" in d, "GET", "/api/cart")
    do("POST /api/checkout", lambda d: d["orderId"], "POST", "/api/checkout", {**PERSON, "userId": user})
    return out


def probe(times=4):
    with concurrent.futures.ThreadPoolExecutor(times) as pool:
        runs = list(pool.map(lambda _: shopper(), range(times)))
    return {k: [r[k] for r in runs] for k in runs[0]}


def healthy(p):
    return all(ok for runs in p.values() for ok, *_ in runs)


def podman(*a):
    subprocess.run(["podman", *a], check=True, capture_output=True, text=True, timeout=60)


def outages(work, names):
    path = work / "outages.json"
    seen = json.loads(path.read_text()) if path.exists() else {}
    base = probe()
    if not healthy(base):
        sys.exit(f"The shop is not healthy before the test: {base}")
    seen["(nothing)"] = base
    for n in names:
        podman("stop", "-t", "3", n)
        time.sleep(4)
        seen[n] = probe()
        podman("start", n)
        for _ in range(20):
            time.sleep(2)
            if healthy(probe(1)):
                break
        else:
            path.write_text(json.dumps(seen, indent=1))
            sys.exit(f"The shop did not recover after {n} came back")
        broke = [k for k, runs in seen[n].items() if not all(r[0] for r in runs)]
        print(f"{n}: broke {broke or 'nothing'}", flush=True)
        path.write_text(json.dumps(seen, indent=1))


def observed(lines, known):
    """Service-to-service calls seen in traces: a span whose parent belongs to another service, or a call to a store."""
    spans, edges = {}, collections.Counter()
    def flat(attrs):
        return {a["key"]: a["value"].get("stringValue") for a in attrs}

    for line in lines:
        for rs in json.loads(line).get("resourceSpans", []):
            name = flat(rs["resource"].get("attributes", [])).get("service.name")
            for ss in rs.get("scopeSpans", []):
                for sp in ss["spans"]:
                    extra = flat(sp.get("attributes", []))
                    spans[sp["spanId"]] = (name, sp.get("parentSpanId"), sp.get("kind"), extra, sp.get("links", []))
    for svc, parent, kind, extra, links in spans.values():
        for p in [parent, *(x["spanId"] for x in links)]:
            other = spans.get(p, (None,))[0]
            if other and other != svc:
                edges[(other, svc)] += 1
        host = (extra.get("server.address") or extra.get("network.peer.address") or "").split(":")[0]
        if host in known and host != svc and kind == 3:
            edges[(svc, host)] += 1
        if extra.get("messaging.system") == "kafka" and "kafka" in known:
            edges[(svc, "kafka")] += 1
    return edges


def score(work, map_file):
    m, seen = json.loads(map_file.read_text()), json.loads((work / "outages.json").read_text())
    pred = {p["down"]: p for p in m["predictions"]}
    right = wrong = 0
    for down, result in seen.items():
        if down == "(nothing)":
            continue
        for action, runs in result.items():
            if "(" in action:
                continue
            said, was = action in pred[down]["shopper_actions_broken"], not all(r[0] for r in runs)
            right, wrong = right + (said == was), wrong + (said != was)
            mark = "ok   " if said == was else "WRONG"
            codes = ", ".join(f"{r[1]}/{r[2]}s" for r in runs)
            words = ["work ", "break"]
            print(f"{mark} {down:12} {action:26} predicted {words[said]} saw {words[was]} [{codes}]")
    print(f"outage predictions: {right} right, {wrong} wrong")
    with (work / "out/traces.jsonl").open() as f:
        edges = observed(f, m["services"])
    ours = {(c["from"], c["to"]) for c in m["connections"]}
    plumbing = {"otel-collector", "flagd"}
    real = {e for e in edges if set(e) <= set(m["services"]) and not plumbing & set(e)}
    print(f"connections: {len(ours & real)} on the map and seen")
    print("on the map only:", sorted(ours - real))
    print("seen only:", sorted(real - ours))


if __name__ == "__main__":
    cmd, *rest = sys.argv[1:] or ["help"]
    if cmd == "prepare":
        prepare(Path(rest[0]).resolve(), Path(rest[1]).resolve())
    elif cmd == "break":
        outages(Path(rest[0]), rest[1:])
    elif cmd == "score":
        score(Path(rest[0]), Path(rest[1]))
    else:
        sys.exit(__doc__)
