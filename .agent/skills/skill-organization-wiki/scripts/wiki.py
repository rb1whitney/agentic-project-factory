#!/usr/bin/env python3
"""Write drill-down wiki pages: start here -> journey -> service -> connection -> source line. No AI runs in here.

  wiki.py REPO WIKI_DIR --journeys journeys.yaml [--only quote --only shipping]

WIKI_DIR must already hold service-map.json (from svcmap.py); outages.json and observed.json (from the lab) are used
when present. Stage one collects facts for each service from its own folder. Stage two joins them and writes the pages.
services/<name>/notes.yaml belongs to people: it is created blank once and never written again.
"""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import decisions
import risks
import svcmap
import understand
import yaml

ROUTES = [  # how each web framework in use declares an endpoint
    (".rs", re.compile(r'^\s*#\[(get|post|put|delete)\("(/[^"]*)"', re.M)),
    (".php", re.compile(r"\$app->(get|post|put|delete)\('(/[^']*)'")),
    (".rb", re.compile(r"""^\s*(get|post|put|delete) ["'](/[^"']*)["'] do""", re.M)),
]
GENERATED = re.compile(r"(^|/)(generated|genproto)/|\.pb\.|_pb2|_gen\.")
NOTE_BASIS = {
    "person": "told by a person",
    "ai-suggestion": "AI suggestion, unconfirmed",
    "outage-test": "seen in a test",
}
BLANK = """# Kept by hand. The generator reads this file and never changes it.
purpose:    # one sentence: why does the business need this?
contact:    # who do you call?
notes: []   # - {text: ..., basis: person | ai-suggestion | outage-test, by: who, evidence: "file:line"}
"""


class Repo:
    def __init__(self, root):
        self.root = root
        self.src = {f: t for f, t in svcmap.sources(root).items() if not GENERATED.search(f)}
        git = ["git", "-C", root]
        self.commit = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        self.files = subprocess.check_output([*git, "ls-files"], text=True).splitlines()
        url = subprocess.check_output([*git, "remote", "get-url", "origin"], text=True).strip()
        url = re.sub(r"^git@([^:]+):", r"https://\1/", re.sub(r"\.git$", "", url))
        self.url = re.sub(r"//[^/@]*@", "//", url)  # a token in the address must never reach a page

    def text(self, f):
        return (self.root / f).read_text() if f in self.files else ""

    def at(self, f, pos):
        return f"{f}:{self.text(f)[:pos].count(chr(10)) + 1}"

    def first(self, f, pattern):
        m = re.search(pattern, self.text(f), re.M)
        return (m, self.at(f, m.start())) if m else (None, None)

    def link(self, where):
        f, _, line = where.partition(":")
        return f"[{where}]({self.url}/blob/{self.commit}/{f}{'#L' + line if line else ''})"


# ---- stage one: one service, read from its own folder and its own deployment entry ----


def contracts(repo):
    """{proto service: [(rpc, where)]}"""
    out = {}
    for f in (f for f in repo.files if f.startswith("pb/") and f.endswith(".proto")):
        name = None
        for i, row in enumerate(repo.text(f).splitlines(), 1):
            if m := re.match(r"service (\w+)", row):
                name = m.group(1)
                out[name] = [("", f"{f}:{i}")]
            elif name and (m := re.match(r"\s+rpc (\w+)", row)):
                out[name].append((m.group(1), f"{f}:{i}"))
    return out


def offers(repo, folder, protos):
    found = []
    for f, t in repo.src.items():
        if not f.startswith(f"{folder}/"):
            continue
        for m in (m for ext, pattern in ROUTES if f.endswith(ext) for m in pattern.finditer(t)):
            found.append({"kind": "HTTP", "name": f"{m[1].upper()} {m[2]}", "at": repo.at(f, m.start(2))})
        for s, rpcs in protos.items():
            serves = rf"Register{s}Server\(|\b{s}ImplBase\b|\b{s}\.{s}Base\b|\b{s}::Service\b|\b{s}\.service\b"
            m = re.search(serves, t)
            if m:
                found += [{"kind": "gRPC", "name": f"{s}.{r}", "at": repo.at(f, m.start())} for r, _ in rpcs if r]
    return sorted({x["name"]: x for x in found}.values(), key=lambda x: x["name"])


def stack(repo, folder, dockerfile):
    out = {"built_from": None, "runs_on": None, "libraries": [], "manifest": None}
    bases = re.finditer(r"^FROM (?:--\S+ )?(\S+)", repo.text(dockerfile), re.M)
    rows = [(m[1], repo.at(dockerfile, m.start())) for m in bases]
    if rows:
        out["runs_on"] = {"image": rows[-1][0].split("@")[0], "at": rows[-1][1]}
    out["manifest"], out["libraries"] = understand.libraries(repo, folder)
    for base, pattern, label in (
        ("composer.json", r'"php": "([^"]+)"', "PHP"),
        ("Cargo.toml", r'^edition = "(\d+)"', "Rust edition"),
        ("go.mod", r"^go (\S+)", "Go"),
    ):
        m, where = repo.first(f"{folder}/{base}", pattern)
        if m:
            out["built_from"] = {"text": f"{label} {m[1]}", "at": where}
    return out


def owner(repo, folder):
    f = ".github/component_owners.yml"
    who = (yaml.safe_load(repo.text(f) or "{}").get("components") or {}).get(folder)
    if who:
        return {"who": who, "specific": True, "at": repo.first(f, rf"^[ \t]+{re.escape(folder)}:")[1]}
    m, where = repo.first(".github/CODEOWNERS", r"^\*\s+(.+)$")
    return {"who": m[1].split(), "specific": False, "at": where} if m else None


def tests(repo, folder):
    named, mark = re.compile(r"(^|[/_.])tests?([/_.]|$)", re.I), "#[cfg(test)]"  # Rust keeps tests beside the code
    mine = [f for f in repo.files if f.startswith(f"{folder}/")]
    files = [f for f in mine if named.search(f[len(folder) :])]
    inline = [repo.at(f, repo.src[f].index(mark)) for f in mine if mark in repo.src.get(f, "")]
    return sorted(files) + sorted(inline)


def readme(repo, folder):
    f = f"{folder}/README.md" if folder else "README.md"
    for i, row in enumerate(repo.text(f).splitlines(), 1):
        if folder and row.startswith("## "):
            break  # past the introduction, a paragraph is about one detail
        # A README often opens with how to run it, which does not say what it is
        if re.match(r"(?!(When|To|Run|If|You|Before|Set|In order|Note|First|From)\b)[A-Z]", row):
            rest = re.split(r"\n\s*\n", "\n".join(repo.text(f).splitlines()[i - 1 :]))[0]
            if rest.rstrip().endswith((".", ":")):  # a sentence, not a heading
                return {"text": " ".join(rest.split()), "at": f"{f}:{i}"}
    return None


def runtime(repo, name, files):
    """Image, limits and health checks, with the later file winning, as Compose merges them."""
    out = {"image": None, "memory": None, "health_check": None}
    env = svcmap.settings(repo.root) if ".env" in repo.files else {}
    for f in files:
        rows = repo.text(f).splitlines()
        start = next((i for i, r in enumerate(rows) if r == f"  {name}:"), None)
        if start is None:
            continue
        for i in range(start + 1, len(rows)):
            if re.match(r" {0,2}\S", rows[i]) and not rows[i].lstrip().startswith("#"):
                break
            if m := re.match(r"    image: (\S+)", rows[i]):
                out["image"] = {"image": svcmap.expand(m[1], env).split("@")[0] or m[1], "at": f"{f}:{i + 1}"}
            if m := re.match(r"\s+memory: (\S+)", rows[i]):
                out["memory"] = {"text": m[1], "at": f"{f}:{i + 1}"}
            if rows[i].strip() == "healthcheck:":
                out["health_check"] = {"text": "yes", "at": f"{f}:{i + 1}"}
    return out


def collect(repo, name, entry, m, protos):
    folder = entry["src"]
    mine = [c for c in m["connections"] if c["from"] == name]
    base = {"schema": "service-facts/1", "service": name, "commit": repo.commit, "folder": folder}
    base |= {"label": entry["importance"], "needs": mine}
    base["run"] = runtime(repo, name, m["files"])
    if folder:
        dockers = [f for f in repo.files if f.startswith(f"{folder}/") and f.endswith("Dockerfile")]
        docker = next((f for f in dockers if not GENERATED.search(f)), "")
        base |= {"says": readme(repo, folder), "offers": offers(repo, folder, protos)}
        base |= {"stack": stack(repo, folder, docker), "owner": owner(repo, folder), "tests": tests(repo, folder)}
    else:  # a ready-made image: everything known about it is in its deployment entry
        runs = {"built_from": None, "runs_on": base["run"]["image"], "libraries": [], "manifest": None}
        base |= {"says": None, "offers": [], "stack": runs, "owner": None, "tests": []}
    return base


# ---- stage two: join the services, then write pages ----


def uses(repo, caller, callee):
    """Where the caller's source names something the callee offers, so both ends agree."""
    out = []
    for o in callee.get("offers", []):
        word = o["name"].split(" ")[-1] if o["kind"] == "HTTP" else o["name"].split(".")[-1]
        # a path may follow a quote or a ${BASE} in a template; rpc names start lower-case in JavaScript and Java
        rpc = rf"\.[{word[0].upper()}{word[0].lower()}]{word[1:]}\("
        want = rf"[\"'}}]{re.escape(word)}[\"'`]" if o["kind"] == "HTTP" else rpc
        for f, t in repo.src.items():
            if re.search(r"test", f, re.I) or not f.startswith(f"{caller['folder']}/"):
                continue
            if m := re.search(want, t):
                out.append({"offer": o["name"], "at": repo.at(f, m.start())})
                break
    return out


class Wiki:
    def __init__(self, repo, out, journeys):
        self.repo, self.out, self.journeys = repo, out, journeys
        self.map = json.loads((out / "service-map.json").read_text())
        for name in self.map["services"]:
            svcmap.check_name(name)
        if self.map["commit"] != repo.commit:
            sys.exit(f"The map is for {self.map['commit'][:10]} but the source is {repo.commit[:10]}")
        self.outages = self.load("outages.json")
        self.risks = (self.load("what-could-go-wrong.json") or {}).get("risks")
        self.seen = {(a, b) for a, b, _ in self.load("observed.json") or []}
        self.protos = contracts(repo)
        self.facts = {n: collect(repo, n, e, self.map, self.protos) for n, e in self.map["services"].items()}
        self.soft = {(n["from"], n["to"]): n for n in self.map["soft"]}
        self.pred = {p["down"]: p for p in self.map["predictions"]}

    def load(self, name):
        p = self.out / name
        return json.loads(p.read_text()) if p.exists() else None

    def tested(self, name):
        """What the outage test saw, or None if this service was never stopped."""
        if not self.outages or name not in self.outages:
            return None
        known = {a["name"] for a in self.map["actions"]}
        return [a for a, runs in self.outages[name].items() if a in known and not all(r[0] for r in runs)]

    def callers(self, name):
        return [c for c in self.map["connections"] if c["to"] == name and c["used"]]

    def paths(self, name):
        """Every route from a journey's entry service down to this one, with whether each step is survivable."""
        found = []

        def walk(x, trail):
            if x == name:
                found.append(trail)
                return
            for c in self.facts[x]["needs"]:
                if c["used"] and c["to"] not in trail:
                    walk(c["to"], [*trail, c["to"]])

        for j in self.journeys:
            walk(j["entry"], [j["entry"]])
        return found

    def notes(self, name):
        p = self.out / "services" / name / "notes.yaml"
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(BLANK)
        d = yaml.safe_load(p.read_text()) or {}
        for n in d.get("notes") or []:
            if n["basis"] not in NOTE_BASIS:
                sys.exit(f"{p}: unknown basis {n['basis']!r}")
            if n.get("text_at_line"):
                svcmap.quoted(self.repo.root, {"evidence": n["evidence"], "text": n["text_at_line"]})
        return d

    def name(self, x, here):
        """Link to a service page when there is one."""
        return f"[{x}]({here}{x}/page.md)" if x in self.pages and x != self.here else x

    def gaps(self, x):
        f, out = self.facts[x], []
        for r in self.risks or []:
            if r["service"] == x:
                out.append(f"**{risks.TITLES[r['rule']]}.** {r['what']} ({self.repo.link(r['at'][0])}).")
        hit = self.tested(x)
        broken = self.pred.get(x, {}).get("shopper_actions_broken", [])
        if f["folder"] and not (f["owner"] or {}).get("specific"):
            who = ", ".join(f["owner"]["who"]) if f["owner"] else None
            out.append(f"No specific owner. {'Everything unclaimed falls to ' + who + '.' if who else ''}".strip())
        if f["folder"] and not f["tests"]:
            out.append("No tests found in its folder.")
        if not f["run"]["health_check"]:
            out.append("No health check in its deployment settings.")
        if f["label"] == "low" and broken:
            out.append(f"Labelled low importance, but losing it breaks {', '.join(f'`{b}`' for b in broken)}.")
        if hit is None and broken:
            out.append("The predicted impact has never been tested.")
        if hit is not None and set(hit) != set(broken):
            out.append("The outage test disagreed with the prediction. Trust the test.")
        only_http = f["offers"] and all(o["kind"] == "HTTP" for o in f["offers"])
        for s, rpcs in self.protos.items():
            if only_http and s.removesuffix("Service").lower() == x.replace("-", ""):
                where = self.repo.link(rpcs[0][1])
                out.append(f"The shared API file describes it as gRPC `{s}` ({where}), but it serves HTTP.")
        if f["offers"]:
            for c in self.callers(x):
                if self.facts[c["from"]]["folder"] and not uses(self.repo, self.facts[c["from"]], f):
                    out.append(f"{c['from']} is connected to it, but no call to anything it offers was found.")
        return out

    def impact(self, x, short=False):
        hit = self.tested(x)
        if hit is None and x not in self.pred:
            if any(c["used"] for c in self.facts[x]["needs"]):
                return "No prediction: nothing on the map calls it"
            return "Not known" if short else "Not worked out: the map leaves out telemetry and feature flag links"
        said = self.pred.get(x, {}).get("shopper_actions_broken", [])
        if short:
            n, how = len(said if hit is None else hit), "predicted" if hit is None else "tested"
            return f"{n or 'No'} customer action{'' if n == 1 else 's'} ({how})"
        say = ", ".join(f"`{a}`" for a in (said if hit is None else hit)) or "no shopper action"
        return f"Breaks {say} ({'predicted from code' if hit is None else 'seen in an outage test'})"

    def libraries_and_tests(self, f):
        st, link = f["stack"], self.repo.link
        count = f"{len(st['libraries'])} direct libraries read from " + link(st["manifest"]) if st["manifest"] else ""
        L = ["", f"{count or 'Library list not readable yet'}.", ""]
        if st["libraries"]:
            L += ["<details><summary>Libraries</summary>", ""]
            L += [*[f"- {b['name']} {b['version']}" for b in st["libraries"]], "", "</details>", ""]
        return [*L, "## Tests", "", *([f"- {link(t)}" for t in f["tests"]] or ["None found in its folder."]), ""]

    def service(self, x):
        f, link, notes = self.facts[x], self.repo.link, self.notes(x)
        self.here = x
        L = [f"# {x}", "", "[Start here](../../start-here.md)", ""]
        if notes.get("purpose"):
            L += [f"**{notes['purpose']}**", ""]
        if f["says"]:
            L += [f"> {f['says']['text']}", "", f"From its own README, {link(f['says']['at'])}.", ""]
        who = f["owner"]
        L += ["## At a glance", "", "| | |", "| --- | --- |", f"| If it stops | {self.impact(x)} |"]
        L += [f"| Technology | {f['technology']} |", f"| Importance label | {f['label'] or 'none'} |"]
        callers = ", ".join(self.name(c["from"], "../") for c in self.callers(x))
        needs = ", ".join(self.name(c["to"], "../") for c in f["needs"] if c["used"])
        L += [f"| Called by | {callers or 'nothing on the map'} |", f"| Needs | {needs or 'nothing on the map'} |"]
        kind = "" if who and who["specific"] else " (shared default, nobody specific)"
        nobody = "none found" if f["folder"] else "not ours: a ready-made image"
        L += [f"| Owner | {', '.join(who['who']) + kind + ', ' + link(who['at']) if who else nobody} |"]
        L += [f"| Who to call | {notes.get('contact') or 'not filled in'} |", ""]

        picture = understand.around(x, self.facts, self.map["connections"], self.trace)
        L += [*picture, ""] if picture else []
        mine = [w for w in self.flows if any(x in (s.src, s.dst) for s in w["steps"])]
        if mine:
            L += ["## Workflows it is part of", "", "| Workflow | What it does there |", "| --- | --- |"]
            for w in mine:
                does = [f"{s.what} ({s.dst})" for s in w["steps"] if s.src == x]
                asked = [f"answers {s.what}" for s in w["steps"] if s.dst == x]
                anchor = w["name"].lower().replace(" ", "-")
                part = ', then '.join(dict.fromkeys(asked + does))
                L.append(f"| [{w['name']}](../../workflows.md#{anchor}) | {part} |")
            L.append("")
        L += ["## How a journey reaches it", ""]
        trails = self.paths(x)
        for t in trails:
            steps = [self.name(t[0], "../")]
            for a, b in zip(t, t[1:]):
                steps.append(("carries on without " if (a, b) in self.soft else "needs ") + self.name(b, "../"))
            L.append(f"- {', '.join(steps)}")
        L += [] if trails else ["No named journey reaches it."]

        L += ["", "## What comes in", ""]
        froms = [self.facts[c["from"]] for c in self.callers(x)]
        callers = [(c["service"], u) for c in froms if c["folder"] for u in uses(self.repo, c, f)]
        if f["offers"]:
            L += ["| Endpoint | Type | Declared | Called from |", "| --- | --- | --- | --- |"]
            for o in f["offers"]:
                by = [f"{self.name(n, '../')} {link(u['at'])}" for n, u in callers if u["offer"] == o["name"]]
                L.append(f"| `{o['name']}` | {o['kind']} | {link(o['at'])} | {', '.join(by) or 'no caller found'} |")
        else:
            L += ["No endpoint found by the scanner." if f["folder"] else "Not known: its source is not here."]

        inner = understand.parts(x, self.code, self.trace) if f["folder"] else []
        if f["inside"]:
            L += ["", "## What is inside", "", f"{f['lines']:,} lines of code. The files that do the most:", ""]
            L += ["| File | What it can do |", "| --- | --- |"]
            L += [f"| {link(file)} | {', '.join(f'`{n}`' for n in names[:8])}{', ...' if len(names) > 8 else ''} |"
                  for file, names in f["inside"]]
            L += ["", "Which file uses which:", "", *inner] if inner else []
        L += ["", "## What goes out", ""]
        if f["needs"]:
            L += ["| Service | If that fails | Address set | Address used | Calls it makes | Seen in traffic |"]
            L += ["| --- | --- | --- | --- | --- | --- |"]
            for c in f["needs"]:
                s = self.soft.get((x, c["to"]))
                hit = self.tested(c["to"])
                fate = "breaks, seen in a test" if hit else "assumed to break"
                if s or hit == []:
                    fate = "shopper sees no error" + (", seen in a test" if hit == [] else "")
                    fate += f", handled at {link(s['evidence'])}" if s else ""
                calls = [f"`{u['offer']}` {link(u['at'])}" for u in uses(self.repo, f, self.facts[c["to"]])]
                seen = "yes" if (x, c["to"]) in self.seen else "no"
                used = link(c["used"]) if c["used"] else "not found"
                cells = [self.name(c["to"], "../"), fate, link(c["configured"]), used, ", ".join(calls) or "-", seen]
                L.append(f"| {' | '.join(cells)} |")
        else:
            L += ["No other service on the map. Telemetry and feature flags are left out."]

        st = f["stack"]
        L += ["", "## Stack", "", "| | | |", "| --- | --- | --- |"]
        for label, v, key in (
            ("Language", st["built_from"], "text"),
            ("Runs on", st["runs_on"], "image"),
            ("Memory limit", f["run"]["memory"], "text"),
            ("Health check", f["run"]["health_check"], "text"),
        ):
            L.append(f"| {label} | {v[key] if v else 'not found'} | {link(v['at']) if v else '-'} |")
        if f["folder"]:
            L += self.libraries_and_tests(f)
        else:
            L += ["", "A ready-made image, so there is no source, library list or test to read here.", ""]
        L += ["## Gaps", "", *([f"- {g}" for g in self.gaps(x)] or ["None found by these checks."]), ""]
        L += ["## Notes", "", "From [notes.yaml](notes.yaml), which the generator never changes.", ""]
        for n in notes.get("notes") or []:
            where = n.get("evidence", "")
            where = f" ({link(where)})" if n.get("text_at_line") else (f" ([{where}](../../{where}))" if where else "")
            L.append(f"- **{NOTE_BASIS[n['basis']]}:** {n['text']}{where} Written by {n.get('by') or 'unknown'}.")
        L += [] if notes.get("notes") else ["Nothing written yet."]
        d = self.out / "services" / x
        (d / "facts.json").write_text(json.dumps(f, indent=1) + "\n")
        (d / "page.md").write_text("\n".join(L) + "\n")

    def journey(self, j):
        self.here = None
        seen, order = {j["entry"]: True}, [j["entry"]]
        for x in order:  # a service is essential only if some path of essential steps leads to it
            for c in self.facts[x]["needs"]:
                if not c["used"]:
                    continue
                must = seen[x] and (x, c["to"]) not in self.soft and self.tested(c["to"]) != []
                if c["to"] not in seen:
                    order.append(c["to"])
                    seen[c["to"]] = must
                elif must and not seen[c["to"]]:
                    seen[c["to"]] = True
                    order.append(c["to"])
        order = list(dict.fromkeys(order))
        gid = {n: f"s{i}" for i, n in enumerate(order)}
        L = [f"# {j['name']}", "", "[Start here](../start-here.md)", ""]
        L += [f"The shopper's action is `{j['action']}`. It starts at **{j['entry']}**.", ""]
        L += ["Solid lines: the journey fails without it. Dotted: it still completes.", ""]
        L += ["```mermaid", "flowchart LR"]
        L += [f'  {gid[n]}["{n}"]' for n in order]
        for a in order:
            for c in self.facts[a]["needs"]:
                if c["used"]:
                    hard = (a, c["to"]) not in self.soft and self.tested(c["to"]) != []
                    L.append(f"  {gid[a]} {'-->' if hard else '-.->'} {gid[c['to']]}")
        L += ["```", "", "| Service | Needed for this journey? | How we know | Importance label |"]
        L += ["| --- | --- | --- | --- |"]
        for x in sorted(order, key=lambda n: (not seen[n], order.index(n))):
            hit = self.tested(x)
            how = "predicted from code" if hit is None else "stopped it and watched"
            cells = [self.name(x, "../services/"), "yes" if seen[x] else "no", how, self.facts[x]["label"] or "none"]
            L.append(f"| {' | '.join(cells)} |")
        odd = [x for x in order if seen[x] and self.facts[x]["label"] in (None, "low", "medium")]
        L += ["", "## Worth a second look", ""]
        L += [f"Needed for this journey, but not labelled high or critical: {', '.join(odd) or 'none'}."]
        quiet = [(x, n) for x in order if x in self.pages for n in self.notes(x).get("notes") or [] if n.get("quiet")]
        L += ["", "## What can go wrong without an error", ""]
        L += [f"- **{x}** ({NOTE_BASIS[n['basis']]}): {n['text']}" for x, n in quiet] or ["Nothing recorded."]
        (self.out / "journeys").mkdir(exist_ok=True)
        (self.out / "journeys" / f"{j['id']}.md").write_text("\n".join(L) + "\n")

    def start(self, title):
        self.here = None
        L = [f"# {title}"]
        L += ["", f"Generated from commit `{self.repo.commit[:10]}`. Built by a program; notes name their author."]
        about = readme(self.repo, "")
        L += ["", f"> {about['text']}"] if about else []
        links = self.map["connections"]
        L += ["", "## How it fits together", "", *understand.setup(self.facts, links, self.trace), ""]
        L += ["Arrows point from caller to called. Dotted arrows are messages read later. Telemetry and feature flags",
              "connect to almost everything, so they are left out."]
        first = sorted(self.pages, key=lambda x: -self.weight(x)[0])
        L += ["", "To zoom in: this picture, then a service's page, then the files inside it, then the line of code."]
        L += ["", "## Read these first", ""]
        L += ["Ranked by risks found, what stops with them, and how many services use them.", ""]
        L += [f"{i}. {self.name(x, 'services/')}: {self.weight(x)[1]}"
              for i, x in enumerate(first[:5], 1) if self.weight(x)[0]]
        L += ["", "## Top workflows", "", "| A customer wants to | Request | Goes through |", "| --- | --- | --- |"]
        for f in self.flows:
            via = list(dict.fromkeys(n for s in f["steps"] for n in (s.src, s.dst)))
            anchor = f["name"].lower().replace(" ", "-")
            L.append(f"| [{f['name']}](workflows.md#{anchor}) | `{f['action']}` | {', '.join(via)} |")
        L += ["", "Each link opens a diagram and every step with its line of code."]
        for j in self.journeys:
            L.append(f"What [{j['name'].lower()}](journeys/{j['id']}.md) can and cannot survive without.")
        known = sum(1 for c in self.choices if c.get("why"))
        L += ["", "## Decisions", "", f"[{len(self.choices)} choices the code shows](decisions.md), "
              "what each costs, and the reason "
              f"where someone wrote one ({known} of them)."]
        L += ["", "## What is tied together", "", "| How | Services | Why it matters |", "| --- | --- | --- |"]
        L += [f"| {kind} | {', '.join(names)} | {why} |" for kind, names, why in self.tied]
        often = [p for p in self.pairs or [] if p[3] >= 0.3][:6]
        for a, b, n, share in often:
            L.append(f"| Change together | {a}, {b} | {n} commits changed both, {share:.0%} of the quieter one's |")
        if self.pairs is None:
            L += ["", f"Which services change together is unknown: this copy holds only {self.commits} commits."]
        else:
            L += ["", *([] if often else ["No two services regularly change together."])]
            L += [f"Changes are counted over {self.commits:,} commits, leaving out any that touch over four services.",
                  "History before a service's folder was renamed is not counted."]
        if self.risks is not None:
            L += ["", "## What could go wrong", ""]
            L += [f"- **{risks.TITLES[r['rule']]}** ({self.name(r['service'], 'services/')}): {r['what']}."
                  for r in self.risks if r["rule"] != "no-time-limit"] or ["Nothing found by the rules."]
            L += ["", "Found by reading the code. [Fixes, places in the code and slow calls](what-could-go-wrong.md)."]
        if (self.out / "brief.md").exists():
            L += ["", "[What happened when it was broken on purpose](brief.md)."]
        L += ["", "## Services", "", "| Service | What it is | Technology | Called by | Uses | If it stops |",
              "| --- | --- | --- | --- | --- | --- |"]
        for x in first:
            f = self.facts[x]
            count = [str(len(self.callers(x))), str(len([c for c in f["needs"] if c["used"]]))]
            cells = [self.name(x, "services/"), f["is"], f["technology"], *count, self.impact(x, short=True)]
            L.append(f"| {' | '.join(cells)} |")
        rest = [x for x in self.facts if x not in self.pages]
        L += ["", f"On the map without a page yet: {', '.join(rest)}."] if rest else []
        L += ["", "The [full map](service-map.md) has every connection."]
        (self.out / "start-here.md").write_text("\n".join(L) + "\n")

    def learn(self):
        """What the code says about how the services work together. Needed before any page is written."""
        code, links = risks.Code(self.repo.root), self.map["connections"]
        self.code = code
        self.trace = t = understand.Trace(self.repo, code, self.facts, links)
        flows = [t.workflow(a) for a in self.map["actions"]]
        self.flows = sorted((f for f in flows if f and f["steps"]), key=lambda f: -len(f["steps"]))
        self.pairs, self.commits = understand.changed_together(self.repo, self.facts)
        folders = {x: f["folder"] for x, f in self.facts.items() if f["folder"]}
        mine = {x: [f for f in self.repo.files if f.startswith(d + "/")] for x, d in folders.items()}
        self.tables = {x: decisions.tables(self.repo.text, files) for x, files in mine.items()}
        self.said = [(x, at, text) for x, files in mine.items() for at, text in decisions.stated(self.repo.text, files)]
        self.choices = decisions.visible(self.facts, links, t, self.risks or [], self.tables)
        self.tied = understand.coupling(self.flows, links, t, self.tables)
        for x, f in self.facts.items():
            base = (f["stack"]["runs_on"] or {}).get("image", "")
            image = t.image(x) if not f["folder"] else f"{base} {x}"
            known = understand.product(base) or understand.product(t.image(x))
            language, tools, lines = understand.technology(self.repo, f["folder"], f["stack"]["libraries"], image)
            f["is"] = understand.described(f["says"], f["offers"], known)
            speaks = ["gRPC"] if any(o["kind"] == "gRPC" for o in f["offers"]) else []
            tail = ((f["run"]["image"] or {}).get("image") if not f["folder"] else base or "").rsplit("/", 1)[-1]
            parts = [language, *tools, *speaks] if lines else [*tools, tail]
            f["technology"] = ", ".join(dict.fromkeys(p for p in parts if p)) or "unknown"
            f["lines"] = lines
            f["inside"], f["files"] = understand.inside(code, f["folder"]) if f["folder"] else ([], 0)

    def workflows(self):
        L = ["# Workflows", "", "[Start here](start-here.md)", ""]
        L += ["What happens behind each thing a customer does, in the order the code does it. Worked out from code,",
              "not from traffic. A step may run only sometimes, or once per item. Dotted arrows happen later.", ""]
        for f in self.flows:
            L += [f"## {f['name']}", "", *understand.sequence(f), "", "| # | From | To | What | In the code |"]
            L += ["| --- | --- | --- | --- | --- |"]
            for i, s in enumerate(f["steps"], 1):
                ends = [self.name(s.src, "services/"), self.name(s.dst, "services/")]
                what = s.what + (" (later)" if s.later else "")
                L.append(f"| {i} | {' | '.join(ends)} | {what} | {self.repo.link(s.at)} |")
            L.append("")
        (self.out / "workflows.md").write_text("\n".join(L))

    def weight(self, x):
        """How much a service deserves attention, with the reasons: (score, text)"""
        ways = sum(1 for r in self.risks or [] if r["service"] == x and r["rule"] != "no-time-limit")
        hit = self.tested(x)
        broken = len(self.pred.get(x, {}).get("shopper_actions_broken", []) if hit is None else hit)
        used = len(self.callers(x))
        why = [f"{ways} way{'s' * (ways != 1)} to lose money, orders or data"] if ways else []
        why += [f"{broken} customer action{'s stop' if broken != 1 else ' stops'} with it"] if broken else []
        why += [f"{used} service{'s use' if used != 1 else ' uses'} it"] if used else []
        return 3 * ways + broken + used, "; ".join(why)

    def decided(self):
        link = self.repo.link
        L = ["# Decisions", "", "[Start here](start-here.md)", ""]
        L += ["Choices the code shows, and what each one costs. A reason is given only where someone wrote one",
              "down. \"Not recorded\" does not mean it was a mistake.", "", "## Choices in the code", ""]
        L += ["| Choice | Services | What it costs | Why | Line last changed by |", "| --- | --- | --- | --- | --- |"]
        for c in self.choices:
            f, _, line = c["at"].rpartition(":")
            why = c.get("why") or decisions.written_reason(self.repo.text(f).splitlines(), int(line))
            if why:
                where = why.get("at") or f"{f}:{why['line']}"
                why = '"' + why["text"].replace("|", "/") + '" ' + link(where)
            last = decisions.last_change(self.repo.root, c["at"])
            last = f"{last['subject']}, {last['date']}".replace("|", "/") if last else "unknown: no history here"
            who = ", ".join(self.name(x, "services/") for x in c["who"])
            L.append(f"| {c['choice']} | {who} | {c['cost']} | {why or 'Not recorded'} | {last}, {link(c['at'])} |")
        kept = [(x, at, text) for x, at, text in self.said if x in self.pages]
        L += ["", "## Other reasons people wrote in the code", ""]
        L += [f"- {self.name(x, 'services/')}: \"{text}\" {link(at)}" for x, at, text in kept] or ["None found."]
        (self.out / "decisions.md").write_text("\n".join([*L, ""]))

    def write(self, title, only):
        unknown = set(only) - set(self.facts)
        if unknown:
            sys.exit(f"Not on the map: {', '.join(sorted(unknown))}")
        self.pages = [x for x in self.facts if not only or x in only]
        self.learn()
        for x in self.pages:
            self.service(x)
        self.here = None
        self.workflows()
        self.decided()
        for j in self.journeys:
            self.journey(j)
        self.start(title)


def broken_links(repo, out):
    """Every link must lead to a page that exists, or to a real line of this exact commit."""
    bad, count = [], 0
    pages = [out / f"{n}.md" for n in ("start-here", "workflows", "decisions")]
    pages += [*out.glob("journeys/*.md"), *out.glob("services/*/page.md")]
    for page in pages:
        for target in re.findall(r"\]\(([^)]+)\)", page.read_text()):
            count += 1
            if target.startswith(f"{repo.url}/blob/{repo.commit}/"):
                f, _, line = target.split(f"/blob/{repo.commit}/")[1].partition("#L")
                if f not in repo.files or (line and int(line) > len(repo.text(f).splitlines())):
                    bad.append(f"{page.name}: {target}")
            elif not target.startswith("http") and not (page.parent / target.partition("#")[0]).exists():
                bad.append(f"{page.name}: {target}")
    return count, bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--journeys", type=Path, required=True)
    ap.add_argument("--only", action="append", default=[])
    a = ap.parse_args()
    cfg = yaml.safe_load(a.journeys.read_text())
    repo = Repo(a.repo.resolve())
    w = Wiki(repo, a.out.resolve(), cfg["journeys"])
    w.write(cfg["title"], a.only)
    count, bad = broken_links(repo, a.out.resolve())
    if bad:
        sys.exit("Broken links:\n" + "\n".join(bad))
    print(f"{len(w.pages)} service pages, {len(cfg['journeys'])} journeys, {count} links, none broken")


if __name__ == "__main__":
    main()
