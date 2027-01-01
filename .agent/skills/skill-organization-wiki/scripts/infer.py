#!/usr/bin/env python3
"""Infer which service calls which from source code alone: no Compose, Kubernetes or traffic data.

Needs only the list of service names (a cluster gives you that) and where each one's code is. Five kinds of clue:
  setting   CART_ADDR, SHIPPING_HOST, AUDIT_SERVICE_URL  -> the service the setting is named after
  address   http://quote:8090                            -> the host in the URL
  client    CartServiceClient, newBlockingStub            -> whoever implements that gRPC service
  endpoint  "/getquote"                                  -> the only service that declares that path
  topic     publishes to and subscribes to the same topic -> recorded as writer to reader, the way messages flow

  infer.py REPO WIKI_DIR   write inferred.json, and score it against observed.json when WIKI_DIR has one
"""

import collections
import json
import re
import sys
from pathlib import Path

import wiki

SETTING = re.compile(r"\b([A-Z][A-Z0-9_]*?)_(?:SERVICE_)?(?:ADDR|ADDRESS|HOST|URL|URI|ENDPOINT)\b")
ADDRESS = re.compile(r"\b(?:https?|grpc|tcp)://([a-z][a-z0-9-]*)(?:\.[a-z0-9.-]+)?[:/\"'`]")
TOPIC = re.compile(r"\b(\w*TOPIC\w*)\b")
WRITES = re.compile(r"ProducerMessage\{|ProducerRecord\b|KafkaTemplate\b|\.produce\(|KafkaProducer\b")
READS = re.compile(r"@KafkaListener|\b_?consumer\.subscribe\(|KafkaConsumer\b", re.I)
PLUMBING = {"otel-collector", "flagd", "jaeger", "grafana", "prometheus", "opensearch"}


def flat(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def named(word, services):
    """Exact match first; otherwise the one service whose name starts with it. Two candidates means no answer."""
    word = flat(word)
    exact = [s for s in services if flat(s) in (word, word + "service")]
    close = [s for s in services if flat(s).startswith(word)] if len(word) > 3 else []
    hits = exact or close
    return hits[0] if len(hits) == 1 else None


def infer(code, services, offers, protos):
    """code: {service: {file: text}}; offers: {service: [endpoint]}. Returns {(from, to): {clue: 'file:line'}}"""
    found = collections.defaultdict(dict)
    serves = {o["name"].split(".")[0]: s for s, all_ in offers.items() for o in all_ if o["kind"] == "gRPC"}
    paths = collections.defaultdict(set)
    for s, all_ in offers.items():
        for o in all_:
            if o["kind"] == "HTTP":
                paths[o["name"].split(" ")[1]].add(s)
    writers, readers = {}, {}

    def add(a, b, clue, f, text, pos):
        if b and a != b and not {a, b} & PLUMBING:
            found[(a, b)].setdefault(clue, f"{f}:{text[:pos].count(chr(10)) + 1}")

    for me, files in code.items():
        for f, t in files.items():
            for m in SETTING.finditer(t):
                add(me, named(m[1], services), "setting", f, t, m.start())
            for m in ADDRESS.finditer(t):
                add(me, m[1] if m[1] in services else None, "address", f, t, m.start())
            for p in protos:
                if m := re.search(rf"\b(?:New)?{p}(?:Client|Stub|Grpc\.new\w*Stub|BlockingStub)\b", t):
                    add(me, serves.get(p), "client", f, t, m.start())
            for path, owners in paths.items():
                if len(owners) == 1 and len(path) > 3 and (m := re.search(rf"[\"'}}]{re.escape(path)}[\"'`]", t)):
                    add(me, next(iter(owners)), "endpoint", f, t, m.start())
        whole = "\n".join(files.values())
        topics = {m for m in TOPIC.findall(whole) if m.isupper()}
        for topic in topics:
            if WRITES.search(whole):
                writers.setdefault(topic, set()).add(me)
            elif READS.search(whole):
                readers.setdefault(topic, set()).add(me)
    for topic in set(writers) & set(readers):
        for w in writers[topic]:
            for r in readers[topic]:
                found[(w, r)]["topic"] = topic
    return dict(found)


def code_of(repo, folder):
    skip = re.compile(r"(^|/)tests?/|[._]tests?\.|(^|/)protos?/", re.I)
    return {f: t for f, t in repo.src.items() if f.startswith(folder + "/") and not skip.search(f)}


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    repo, out = wiki.Repo(Path(sys.argv[1]).resolve()), Path(sys.argv[2])
    services = json.loads((out / "service-map.json").read_text())["services"]  # names and folders only
    folders = {n: e["src"] for n, e in services.items() if e["src"]}
    protos = wiki.contracts(repo)
    offers = {n: wiki.offers(repo, f, protos) for n, f in folders.items()}
    got = infer({n: code_of(repo, f) for n, f in folders.items()}, list(services), offers, protos)
    links = [{"from": a, "to": b, "evidence": clues} for (a, b), clues in sorted(got.items())]
    (out / "inferred.json").write_text(json.dumps({"commit": repo.commit, "connections": links}, indent=1) + "\n")
    print(f"{len(links)} links inferred -> {out / 'inferred.json'}")
    if (out / "observed.json").exists():
        seen = {(a, b) for a, b, _ in json.loads((out / "observed.json").read_text())}
        print(f"inferred {len(got)}; {len(seen & set(got))} of {len(seen)} links seen in traffic")
        print("seen in traffic but not inferred:", sorted(seen - set(got)))


if __name__ == "__main__":
    main()
