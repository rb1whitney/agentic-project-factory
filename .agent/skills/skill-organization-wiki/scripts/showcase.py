#!/usr/bin/env python3
"""One page that shows the system to someone new, and answers questions about it from the facts already collected.

  showcase.py WIKI_DIR [--repo REPO]         write WIKI_DIR/showcase.html, which opens in a browser with no server
  showcase.py WIKI_DIR --ask "QUESTION"      answer in the terminal; --json for a program

--repo is the repository the wiki describes. Its address turns file names into links; without it they stay plain text.

No AI writes or picks an answer. Each one is worked out from service-map.json and the other files in WIKI_DIR, follows
the links between services, and says whether it was tested, read from code, predicted or unknown.
"""

import argparse
import base64
import collections
import hashlib
import html
import json
import re
import subprocess
import sys
from pathlib import Path

import svcmap

QUEUE = re.compile(r"kafka|rabbit|activemq|pulsar|nats|sqs|pubsub")
QUEUE_RULES = {"unconfirmed-messages", "messages-marked-done-early"}
LABELS = {"tested": "Tested", "code": "From code", "predicted": "Predicted", "configured": "Settings only",
          "note": "Written by people", "unknown": "Unknown"}
MOST_LINKS = 30
# Services named in the question are replaced by ### first, so "does ### use" and "does anything use ###" differ.
# Tried in order. The page runs the same patterns, so keep to what Python and JavaScript both read the same way
INTENTS = [
    ["risks", r"\b(risks?|go wrong|danger\w*|weak\w*)\b"],
    ["breaks", r"\b(breaks?|stops?|down|fails?|dies?|without|outage|lose|loses|crash\w*)\b"],
    ["owner", r"\b(owns?|owners?|owned|responsible)\b"],
    ["uses", r"\b(do|does)\b.*#.*\b(use|need|call|depend)\b"],
    ["used_by", r"\b(uses?|needs?|calls?|depends?)\b"],
]
GENERAL = r"^\W*(what are |show )?(the |our )?(biggest|top|worst|main) risks\W*$|^\W*what could go wrong\W*$"


def load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def row(text, at=(), basis="code"):
    return {"text": text, "at": [a for a in at if a], "basis": basis}


def answer(service, title, basis, rows, **more):
    return {"service": service, "title": title, "basis": basis, "rows": rows, **more}


def plain(action):
    """POST /api/checkout -> submit checkout. The full name stays beside it."""
    verb, _, path = action.partition(" ")
    words = [p for p in re.sub(r"\(.*\)", "", path).strip().split("/") if p and p != "api" and "{" not in p]
    name = " ".join(words).replace("-", " ") or path
    return f"{ {'GET': 'view', 'POST': 'submit', 'DELETE': 'remove'}.get(verb, verb.lower())} {name} ({action})"


def uses(edge):
    basis = "code" if edge.get("used") else "configured"
    tail = "" if edge.get("used") else ", by its settings only; no line of code was found that reads them"
    return row(f"{edge['from']} uses {edge['to']}{tail}", [edge.get("used") or edge["configured"]], basis)


def risk_row(risk):
    why = f" Reason in the code: \"{risk['why']['text']}\"" if risk.get("why") else ""
    return row(f"{risk['service']}: {risk['what']}. Fix: {risk['fix']}.{why}", risk["at"])


def toward(name, edges, hit):
    """Links that lead to name by a shortest way, nearest first, so a loop elsewhere does not clutter the answer."""
    far, found, into = {name: 0}, [], collections.defaultdict(list)
    for e in edges:
        into[e["to"]].append(e)
    for target in (queue := [name]):
        for e in into[target]:
            if e["from"] in hit:
                if e["from"] not in far:
                    far[e["from"]] = far[target] + 1
                    queue.append(e["from"])
                if far[e["from"]] == far[target] + 1:
                    found.append(e)
    rows = [uses(e) for e in found[:MOST_LINKS]]
    if len(found) > MOST_LINKS:
        rows.append(row(f"{len(found) - MOST_LINKS} more links lead here. The nearest are shown"))
    return rows


def when_it_stops(name, m):
    soft = {(s["from"], s["to"]): s for s in m["soft"]}
    hit = sorted(svcmap.affected(m["edges"], name, soft.keys()))
    guess = next((p for p in m["predictions"] if p["down"] == name), {})
    guessed = guess.get("shopper_actions_broken", [])
    sometimes, tested, rows, surprise = guess.get("broken_sometimes", []), m["outages"].get(name), [], False
    if tested:
        broken = [a for a, tries in tested.items() if not all(t[0] for t in tries)]
        for a in broken:
            bad = sum(not t[0] for t in tested[a])
            rows.append(row(f"Broke: {plain(a)}, in {bad} of {len(tested[a])} tries", basis="tested"))
        for a in guessed:
            if a in tested and a not in broken:
                text = f"The code suggested this would break, but it kept working: {plain(a)}"
                rows.append(row(text, basis="tested"))
                surprise = True
        missed = [a for a in guessed if a not in tested]
        untried = "Likely to break, but the outage test did not try it"
        rows += [row(f"{untried}: {plain(a)}", basis="predicted") for a in missed]
        if not broken and not guessed:
            rows.append(row(f"All {len(tested)} customer actions tried kept working", basis="tested"))
    else:
        broken, missed = [], guessed
        rows += [row(f"Likely to break: {plain(a)}", basis="predicted") for a in missed]
        rows += [row(f"Breaks in some cases: {plain(a)}", basis="predicted") for a in sometimes]
    direct = {e["from"] for e in m["edges"] if e["to"] == name}
    if QUEUE.search(name):
        rows += [risk_row(r) for r in m["risks"] if r["rule"] in QUEUE_RULES and r["service"] in direct]
    for (a, b), note in soft.items():
        if b == name:
            rows.append(row(f"{a} carries on without it. {note['meaning']}", [note["evidence"]], "note"))
    rows += toward(name, [e for e in m["edges"] if (e["from"], e["to"]) not in soft], hit)
    title = f"If {name} stops"
    if not rows:
        text = f"No link to {name} was found in the map. Telemetry and feature flag links are left off it"
        return answer(name, title, "unknown", [row(text, basis="unknown")], hit=[], broken=[],
                      known=False, surprise=False)
    if not tested and not m["actions"]:
        text = "What customers would notice is unknown: no customer actions were found in the code"
        rows.insert(0, row(text, basis="unknown"))
    guessing = missed or not tested and (sometimes or hit)
    basis = "predicted" if guessing else "tested" if tested else "code"
    known = bool(tested or m["actions"])
    return answer(name, title, basis, rows, hit=hit, broken=broken + missed, known=known, surprise=surprise)


def about(name, fact, m):
    rows = []
    if says := fact.get("says"):
        rows.append(row(says["text"], [says["at"]], "note"))
    if fact.get("technology"):
        rows.append(row(f"Built with {fact['technology']}", [fact.get("stack", {}).get("manifest")]))
    rows += [row(f"Offers {o['name']} ({o['kind']})", [o["at"]]) for o in fact.get("offers", [])[:8]]
    image = (fact.get("run") or {}).get("image")
    if not fact.get("folder") and image:
        rows.append(row(f"A ready-made image: {image['image']}", [image["at"]]))
    none = [row("Nothing was found that describes it", basis="unknown")]
    return answer(name, name, "code" if rows else "unknown", rows or none)


def about_service(name, fact, m):
    def listed(title, edges, none):
        rows = [uses(e) for e in edges]
        return answer(name, title, "code" if rows else "unknown", rows or [row(none, basis="unknown")])

    edges, owner = m["edges"], fact.get("owner")
    risks = [risk_row(r) for r in m["risks"] if r["service"] == name]
    who = ", ".join(owner["who"]) + ("" if owner.get("specific") else ", who own the whole repository") if owner else ""
    none = "was found in the code or settings. That does not prove there is none"
    return {
        "breaks": when_it_stops(name, m),
        "risks": answer(name, f"Risks in {name}", "code" if risks else "unknown", risks or [
            row("None of the known patterns matched. That does not prove it is safe", basis="unknown")]),
        "owner": answer(name, f"Who owns {name}", "code" if owner else "unknown", [
            row(who, [owner["at"]]) if owner else row("No owner is written down", basis="unknown")]),
        "uses": listed(f"What {name} uses", [e for e in edges if e["from"] == name], f"No link from {name} {none}"),
        "used_by": listed(f"What uses {name}", [e for e in edges if e["to"] == name], f"No link to {name} {none}"),
        "about": about(name, fact, m),
    }


def layers(edges):
    """How far each service is from the way in, for drawing the map left to right. Loops are cut."""
    out, called = collections.defaultdict(list), {e["to"] for e in edges}
    for e in edges:
        out[e["from"]].append(e["to"])
    names = sorted({x for e in edges for x in (e["from"], e["to"])})
    opened, done, forward = set(), [], []
    for first in [n for n in names if n not in called] + names:
        stack = [(first, iter(out[first]))] if first not in opened else []
        opened.add(first)
        while stack:
            name, left = stack[-1]
            to = next(left, None)
            if to is None:
                done.append(name)
                stack.pop()
            elif to not in {n for n, _ in stack}:
                forward.append((name, to))
                if to not in opened:
                    opened.add(to)
                    stack.append((to, iter(out[to])))
    depth, after = dict.fromkeys(names, 0), collections.defaultdict(list)
    for a, b in forward:
        after[a].append(b)
    for name in reversed(done):
        for to in after[name]:
            depth[to] = max(depth[to], depth[name] + 1)
    # Nobody calls these, so draw each beside what it uses; a long line would seem to come from the boxes it passes
    for name in (n for n in names if n not in called):
        depth[name] = min(depth[to] for to in out[name]) - 1
    return depth


def build(folder, address=""):
    if not (folder / "service-map.json").exists():
        sys.exit(f"stopped: no service-map.json in {folder}. Run refresh.py first")
    raw = load(folder / "service-map.json", {})
    if not raw["services"]:
        sys.exit(f"stopped: {folder / 'service-map.json'} lists no services")
    for n in raw["services"]:
        svcmap.check_name(n)
    m = {"edges": raw["connections"], "actions": raw.get("actions", []),
         "soft": raw.get("soft", []), "predictions": raw.get("predictions", []),
         "risks": load(folder / "what-could-go-wrong.json", {}).get("risks", []),
         "outages": {k: v for k, v in load(folder / "outages.json", {}).items() if k != "(nothing)"}}
    facts = {n: load(folder / "services" / n / "facts.json", {}) for n in raw["services"]}
    answers = {n: about_service(n, facts[n], m) for n in raw["services"]}
    source = svcmap.web(address)
    start = (folder / "start-here.md").read_text() if (folder / "start-here.md").exists() else ""
    title, says = re.search(r"^# (.+)", start, re.M), re.search(r"^> (.+)", start, re.M)
    board = []
    for n in raw["services"]:
        stop, run = answers[n]["breaks"], facts[n].get("run") or {}
        board.append({"name": n, "is": facts[n].get("is") or "Unknown",
                      "stops": len(stop["broken"]) if stop["known"] else None, "basis": stop["basis"],
                      "risks": sum(r["service"] == n for r in m["risks"]),
                      "owner": answers[n]["owner"]["rows"][0]["text"],
                      "health": bool(run.get("health_check")), "tests": len(facts[n].get("tests", [])),
                      "own_code": bool(facts[n].get("folder"))})
    board.sort(key=lambda b: (-(b["stops"] or 0), -b["risks"], b["name"]))
    drawn = [e for e in m["edges"] if e.get("used")]
    top = sorted(m["risks"], key=lambda r: not r.get("customer_actions"))  # risks.py already puts the worst first
    asks = [{"text": r["what"], "service": r["service"], "at": r["at"][:1]} for r in top if not r.get("why")]
    return {
        "title": title[1] if title else folder.name, "says": says[1] if says else "", "commit": raw["commit"],
        "current": load(folder / "freshness.json", {}).get("says", "").replace("*", "").replace("`", ""),
        "labels": LABELS,
        "source": f"{source}/blob/{raw['commit']}/" if source else "",
        "services": sorted(raw["services"], key=lambda n: (-len(n), n)),
        "match": {n: r"(?<![\w-])" + re.escape(n.lower()).replace(r"\-", "[- ]?") + r"s?(?![\w-])"
                  for n in raw["services"]},
        "intents": INTENTS, "general": GENERAL, "answers": answers, "board": board, "layers": layers(drawn),
        "links": [[e["from"], e["to"]] for e in drawn], "actions": len(raw.get("actions", [])),
        "tested": sorted(set(m["outages"]) & set(answers)),
        "all_risks": answer(None, "What could go wrong", "code" if top else "unknown", [risk_row(r) for r in top] or [
            row("None of the known patterns matched. That does not prove it is safe", basis="unknown")]),
        "questions": asks[:3],
        "unknown": answer(None, "The facts do not answer that", "unknown", [
            row("Name one of the services on the map, and ask what breaks if it stops, what it uses, what uses it, "
                "its risks or its owner", basis="unknown")]),
    }


def ask(model, question):
    """Find the services named and the kind of question. The page's ask() does the same; change both together."""
    left, found = question.lower(), []
    for name in model["services"]:
        if m := re.search(model["match"][name], left):
            found.append((m.start(), name))
            left = left[: m.start()] + "#" * len(m[0]) + left[m.end():]
    intent = next((i for i, pattern in model["intents"] if re.search(pattern, left)), "about")
    if found:
        return [model["answers"][name][intent] for _, name in sorted(found)]
    return [model["all_risks"] if re.search(model["general"], left) else model["unknown"]]


def page(model):
    template = (Path(__file__).parent / "showcase.template.html").read_text()
    script = re.search(r"<script>(.*?)</script>", template, re.S)[1]  # only this exact script may run in the page
    parts = {"title": html.escape(model["title"]), "data": json.dumps(model).replace("<", "\\u003c"),
             "hash": base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()}
    # One pass, so text from the repository that looks like a placeholder is left as it is
    return re.sub(r"\{\{(title|data|hash)\}\}", lambda m: parts[m[1]], template)


def keep_private(folder):
    """The page lists weaknesses, so git ignores it unless someone has already decided otherwise."""
    rules = [f / ".gitignore" for f in (folder, folder.resolve().parent)]
    if not any(r.exists() and "*" in r.read_text().splitlines() for r in rules) and not rules[0].exists():
        (folder / ".gitignore").write_text("*\n!.gitignore\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wiki", type=Path)
    ap.add_argument("--repo", type=Path)
    ap.add_argument("--ask")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    remote = ["git", "-C", str(a.repo), "remote", "get-url", "origin"]
    address = subprocess.run(remote, capture_output=True, text=True).stdout if a.repo else ""
    model = build(a.wiki, address)
    if a.ask is None:
        keep_private(a.wiki)
        (a.wiki / "showcase.html").write_text(page(model))
        print(f"{a.wiki / 'showcase.html'}: {len(model['board'])} services, {len(model['links'])} links")
    elif a.json:
        print(json.dumps(ask(model, a.ask), indent=1))
    else:
        for found in ask(model, a.ask):
            print(f"{found['title']} [{LABELS[found['basis']]}]")
            for r in found["rows"]:
                print(f"  - [{LABELS[r['basis']]}] {r['text']}" + (f"  {', '.join(r['at'][:3])}" if r["at"] else ""))


if __name__ == "__main__":
    main()
