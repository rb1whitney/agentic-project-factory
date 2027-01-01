#!/usr/bin/env python3
"""Generate a leader's wiki for one app from its committed code and history. Makes no model calls.

orgwiki.py build projects/<app> --scan scan.json [--docs docs/<app>.md]
orgwiki.py check-report report.md docs/organization-wiki/<app>/facts.jsonl
"""

import argparse
import collections
import json
import os
import sys
from pathlib import Path

try:
    import tree_sitter_languages  # noqa: F401
    import yaml
except ImportError as e:
    sys.exit(f"{e}. Run this with .venv/bin/python, which has the needed packages.")

sys.path.insert(0, str(Path(__file__).parent))
import extract  # noqa: E402
import gate  # noqa: E402

ROOT = Path.cwd()  # "@factory/" documents are relative to the folder this runs in
RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}
BASIC = [
    ("business_owner", "Who owns this app?"),
    ("commercial", "Does it earn or save money, or serve customers? (true or false)"),
]
# Asked only when the app is commercial. For a personal project they are noise.
COMMERCIAL = [
    ("users", "Who uses it, and how many?"),
    ("value_statement", "What gets worse if it is switched off?"),
    ("annual_value_usd", "What is it worth in a year, in US dollars?"),
    ("annual_run_cost_usd", "What does it cost to run in a year, in US dollars?"),
    ("outage_cost_per_hour_usd", "What does an hour of downtime cost, in US dollars?"),
    ("data_sensitivity", "Is the data public, internal, confidential or regulated?"),
    ("uptime_promise", "What uptime have you promised, and to whom?"),
    ("on_call", "Who is called when it breaks at night?"),
    ("max_data_loss_hours", "How many hours of data could you lose and still recover?"),
]


class Page:
    def __init__(self, app_dir, repo):
        self.dir, self.repo, self.out = app_dir, repo, []  # repo is an extract.Repo

    def add(self, *lines):
        self.out += lines + ("",)

    def table(self, head, rows):
        def cell(c):
            return str(c).replace("|", "\\|").replace("\n", " ")

        self.add(
            "| " + " | ".join(head) + " |",
            "|" + " --- |" * len(head),
            *("| " + " | ".join(map(cell, r)) + " |" for r in rows),
        )

    def src(self, evidence, limit=3):
        links = []
        for e in evidence[:limit]:
            if e["path"].startswith("@factory/"):
                target = os.path.relpath(ROOT / e["path"][9:], self.dir)
            elif self.repo.web:  # the same commit forever, wherever the repo is checked out
                target = f"{self.repo.web}/blob/{self.repo.commit}/{e['path']}"
            else:
                target = os.path.relpath(self.repo.path / e["path"], self.dir)
            links.append(f"[{'/'.join(Path(e['path']).parts[-2:])}:{e['line']}]({target}#L{e['line']})")
        more = len(evidence) - limit
        return ", ".join(links) + (f" and {more} more" if more > 0 else "")

    def save(self, name):
        (self.dir / name).write_text("\n".join(self.out).rstrip() + "\n")


def facts(d, ex):
    """One plain sentence per fact: the only input an AI report writer is allowed to see."""
    rows = []
    for n in d["nodes"]:
        attrs = ", ".join(f"{k} {v}" for k, v in n["attrs"].items() if v not in (None, [], ""))
        rows.append((f"{n['kind']} {n['name']}" + (f" ({attrs})" if attrs else ""), n["basis"], n["evidence"]))
    names = {n["id"]: n["name"] for n in d["nodes"]}
    for e in d["edges"]:
        if e["rel"] not in ("contains", "provisions"):
            rows.append(
                (f"{names[e['src']]} {e['rel'].replace('_', ' ')} {names[e['dst']]}", e["basis"], e["evidence"])
            )
    for x in d["risks"]:
        rows.append(
            (f"{x['severity']} risk: {x['title']}. {x['why']} Action: {x['action']}", x["basis"], x["evidence"])
        )
    for k, v in d["metrics"].items():
        rows.append((f"{k} = {json.dumps(v['value'])} {v['unit']} ({v['method']})", v["basis"], []))
    for c in ex["drift"]:
        rows.append(
            (
                f"Document claims {c['claim']}; code shows {c['reality']}",
                "measured",
                [{"path": c["path"], "line": c["line"]}] + ([c["proof"]] if c["proof"] else []),
            )
        )
    return [
        {"id": f"F{i}", "fact": f, "basis": b, "evidence": [f"{e['path']}:{e['line']}" for e in ev]}
        for i, (f, b, ev) in enumerate(rows, 1)
    ]


def asked(owner):
    return BASIC + (COMMERCIAL if owner.get("commercial") is True else [])


def render(r, m, ex, scan, owner, out):
    d, met = m.d, {k: v["value"] for k, v in m.d["metrics"].items()}
    risks = sorted(d["risks"], key=lambda x: RANK[x["severity"]])
    sev = collections.Counter(x["severity"] for x in risks)
    ends, caps = m.kind("Endpoint"), m.kind("Capability")
    state = collections.Counter(e["attrs"]["state"] for e in ends)
    app = m.kind("Application")[0]
    unknown = [(k, q) for k, q in asked(owner) if owner.get(k) in (None, "")]
    stamp = f"Generated from commit `{d['commit'][:10]}` with no AI. Every line links to its source."
    paths, stores = m.kind("DeploymentPath"), m.kind("DataStore")

    p = Page(out, r)
    p.add(f"# {d['app']}: leader brief", stamp)
    verdict = (
        "Not ready for production use"
        if sev["critical"]
        else "Usable, with high risks to close first"
        if sev["high"]
        else "No high risks found"
    )
    p.add(f"**{verdict}.** " + (risks[0]["title"] + ". " + risks[0]["why"] if risks else ""))
    p.table(
        ["Question", "Answer"],
        [
            ["What is it?", f"{app['attrs']['purpose'] or 'Not stated'} (the code's own description)"],
            [
                "Does it do what it says?",
                f"{state['working']} of {len(ends) - state['operational']} business endpoints do real work; "
                f"{state['placeholder']} look real but are placeholders; {state['informational']} only describe "
                f"the app",
            ],
            ["Who owns it?", owner.get("business_owner") or ", ".join(met["code_owners"]) or "Nobody is named"],
            [
                "How much effort went in?",
                f"{met['commits_human']} commits by people over {met['active_days']} active days, "
                f"{met['first_commit'][:4]} to {met['last_commit'][:4]}",
            ],
            [
                "Has it run for real?",
                "Its documents say no: " + ex["admits"][0]["claim"] if ex["admits"] else "The repo does not say",
            ],
            ["Can I trust its documents?", f"{len(ex['drift'])} claims are wrong or unsupported in this repo"],
            *(
                [["What is it worth?", owner.get("value_statement") or "Unknown; see the questions below"]]
                if owner.get("commercial") is True
                else []
            ),
        ],
    )
    p.add("## Decisions to make first")
    p.table(
        ["Severity", "Problem", "What to do", "Source"],
        [[x["severity"], x["title"], x["action"], p.src(x["evidence"])] for x in risks[:5]],
    )
    if unknown:
        p.add("## Only you can answer", "Fill these in `owner.yaml` and rebuild. Nothing here is guessed.")
        p.add(*(f"- {q}" for _, q in unknown))
    p.add(
        "## Pages",
        "- [Business value](business-value.md)\n- [Architecture](architecture.md)\n- [Risk](risk.md)\n- "
        "[Assets](assets.md)",
    )
    p.save("README.md")

    p = Page(out, r)
    p.add(f"# {d['app']}: business value", stamp)
    p.add("## What it offers")
    rows = []
    for c in caps:
        es = [e for e in ends if any(x["src"] == c["id"] and x["dst"] == e["id"] for x in d["edges"])]
        for e in es:
            rows.append([c["name"], f"`{e['name']}`", e["attrs"]["state"], p.src(e["evidence"])])
    p.table(["Capability", "Endpoint", "State", "Source"], rows)
    p.add(
        "*Working* calls the app's own service code. *Placeholder* answers callers but the work behind it is "
        "unfinished or fixed. *Informational* returns a page about the app itself."
    )
    p.add("## Where the effort went")
    p.table(["Kind of work", "Commits"], list(met["work_mix"].items()))
    p.table(["Year", "Commits by people"], list(met["commits_by_year"].items()))
    p.add(f"Bots made another {met['commits_bot']} commits. Commits show activity, not hours or cost.")
    mix = met["work_mix"]
    known = sum(v for k, v in mix.items() if k != "Unlabelled")
    if known:
        keep = mix.get("Upkeep", 0) + mix.get("Repair", 0)
        p.add(
            f"**{keep / known:.0%} of labelled commits went to upkeep and repair**, and "
            f"{mix.get('New capability', 0) / known:.0%} added something new."
        )
    p.add("## Keep, finish or drop")
    groups = collections.defaultdict(list)
    for e in ends:
        groups[e["attrs"]["state"]].append(f"`{e['name']}`")
    runs_on = collections.defaultdict(list)
    for x in paths:
        runs_on[x["attrs"]["target"]].append(x["name"])
    rows = [["Keep", "Works today", ", ".join(groups["working"])]] if groups["working"] else []
    if groups["placeholder"]:
        rows.append(["Finish or drop", "Looks real but is not", ", ".join(groups["placeholder"])])
    if len(runs_on) > 1:
        rows += [["Choose one", f"Hosting on {k.lower()}", ", ".join(v)] for k, v in sorted(runs_on.items())]
    p.table(["Choice", "Why", "What"], rows)
    if owner.get("commercial") is True:
        p.add("## Worth and cost")
        p.table(
            ["Question", "Your answer"],
            [[q, owner.get(k) if owner.get(k) not in (None, "") else "Unknown"] for k, q in COMMERCIAL],
        )

    def num(k):
        return owner.get(k) if isinstance(owner.get(k), (int, float)) else None

    if num("annual_value_usd") is not None and num("annual_run_cost_usd") is not None:
        p.add(
            f"**Value after running cost:** ${num('annual_value_usd') - num('annual_run_cost_usd'):,.0f} a year, "
            f"from your figures."
        )
    if num("outage_cost_per_hour_usd") is not None:
        p.add(f"**One working day offline (8 hours):** ${num('outage_cost_per_hour_usd') * 8:,.0f}, from your figure.")
    p.save("business-value.md")

    p = Page(out, r)
    p.add(f"# {d['app']}: architecture", stamp)
    names = {n["id"]: n for n in d["nodes"]}
    used = {x for e in d["edges"] if e["rel"] != "contains" for x in (e["src"], e["dst"])}
    g = ["```mermaid", "flowchart LR", '  caller["Callers"]']
    gid = {
        n["id"]: f"n{i}" for i, n in enumerate(x for x in m.kind("Component") + m.kind("DataEntity") if x["id"] in used)
    }
    g += [f'  {gid[i]}["{names[i]["name"]}"]' for i in gid]
    g += [f"  caller --> {gid[i]}" for i in gid if names[i]["attrs"].get("layer") == "Web"]
    g += sorted(
        {
            f"  {gid[e['src']]} --> {gid[e['dst']]}"
            for e in d["edges"]
            if e["rel"] in ("depends_on", "reads_writes") and e["src"] in gid and e["dst"] in gid
        }
    )
    p.add("## How a request flows", *g, "```")
    p.add("## Where data can live")
    p.table(
        ["Store", "Detail", "Source"],
        [
            [
                s["name"],
                "In memory: data is lost on restart"
                if s["attrs"].get("in_memory")
                else s["attrs"].get("version") or "",
                p.src(s["evidence"]),
            ]
            for s in stores
        ],
    )
    p.add(f"## How it can be deployed: {len(paths)} definitions")
    p.table(["Route", "Runs on", "Source"], [[x["name"], x["attrs"]["target"], p.src(x["evidence"])] for x in paths])
    p.add(
        "## Claims the code does not support",
        "A technology missing here may be set up in another repo. A wrong version is simply wrong.",
    )
    p.table(
        ["Document says", "Code says", "Document", "Proof"],
        [
            [c["claim"], c["reality"], p.src([c]), p.src([c["proof"]]) if c["proof"] else "No match found"]
            for c in ex["drift"]
        ],
    )
    if ex["numbers"]:
        p.add("## Figures with no evidence behind them")
        p.table(["Claim", "Document"], [[c["claim"], p.src([c])] for c in ex["numbers"]])
    p.add("## Files that change most", "Large files that change often are where time goes and mistakes start.")
    p.table(
        ["File", "Changes by people", "Lines"],
        [[p.src([{"path": h["path"], "line": 1}]), h["changes"], h["lines"]] for h in ex["hot"]],
    )
    if ex["couple"]:
        p.add("## Files that change together", "Changing one usually means changing the other.")
        p.table(
            ["File", "Also changes", "Times", "Share"],
            [
                [
                    "/".join(Path(c["a"]).parts[-2:]),
                    "/".join(Path(c["b"]).parts[-2:]),
                    c["together"],
                    f"{c['share']:.0%}",
                ]
                for c in ex["couple"]
            ],
        )
    p.save("architecture.md")

    p = Page(out, r)
    p.add(f"# {d['app']}: risk", stamp, "", "**Keep private.** This page lists security weaknesses.")
    p.add(
        "Severity is set by fixed rules in `extract.py`. It ranks technical harm. It is not a "
        "dollar figure, because the cost of an outage is not known."
    )
    p.table(
        ["Severity", "Area", "Problem", "Why it matters", "What to do", "Source"],
        [[x["severity"], x["category"], x["title"], x["why"], x["action"], p.src(x["evidence"], 4)] for x in risks],
    )
    p.add("## What was and was not checked")
    if scan:
        p.table(["Scanner", "Result"], sorted(scan["status"].items()))
    else:
        p.add("No scanners were run.")
    p.add(
        "- Only direct dependencies with a version in the build file were checked for known vulnerabilities. "
        "Dependencies they pull in, and versions set by a parent, were **not** checked.\n- This reads code, not "
        "live systems. It cannot say what is running today."
    )
    p.save("risk.md")

    p = Page(out, r)
    p.add(f"# {d['app']}: assets", stamp)
    p.table(
        ["Asset", "Count"],
        [
            [k, len(m.kind(k))]
            for k in (
                "Endpoint",
                "Component",
                "DataEntity",
                "DataStore",
                "CloudResource",
                "ContainerImage",
                "Dependency",
                "Pipeline",
                "DeploymentPath",
                "Document",
            )
        ],
    )
    p.add("## Code")
    p.table(["Language", "Lines"], list(met["lines"].items()))
    p.add(f"{met['test_files']} test files. Agent instructions and planning notes are left out of these counts.")
    for title, kind, col in (
        ("Cloud resources defined in code", "CloudResource", ("tool", "type")),
        ("Container images", "ContainerImage", ("stage", "pinned")),
        ("Delivery pipelines", "Pipeline", ("jobs",)),
        ("Dependencies", "Dependency", ("version", "scope")),
    ):
        p.add(f"## {title}")
        p.table(
            ["Name", *(c.capitalize() for c in col), "Source"],
            [
                [
                    n["name"],
                    *(
                        (", ".join(v) if isinstance(v, list) else v) if (v := n["attrs"].get(c)) is not None else ""
                        for c in col
                    ),
                    p.src(n["evidence"]),
                ]
                for n in m.kind(kind)
            ],
        )
    p.save("assets.md")


def index(out):
    rows = []
    for f in sorted(out.glob("*/model.json")):
        d = json.loads(f.read_text())
        s = collections.Counter(x["severity"] for x in d["risks"])
        e = [n for n in d["nodes"] if n["kind"] == "Endpoint"]
        rows.append(
            f"| [{d['app']}]({d['app']}/README.md) | {s['critical']} | {s['high']} | "
            f"{sum(x['attrs']['state'] == 'working' for x in e)} of {len(e)} | "
            f"{len(d['metrics']['code_owners']['value'])} | {d['metrics']['last_commit']['value']} |"
        )
    (out / "README.md").write_text(
        "\n".join(
            [
                "# Organization wiki",
                "",
                "One row per app. Generated by `orgwiki.py`.",
                "",
                "| App | Critical risks | High risks | Working endpoints | Owners | Last change |",
                "|" + " --- |" * 6,
                *rows,
            ]
        )
        + "\n"
    )


def build(a):
    app, folder = a.name or a.repo.resolve().name, a.out
    scan = json.loads(a.scan.read_text()) if a.scan else None
    r, m, ex = extract.build(a.repo, app, scan, a.docs)

    def lines(path):
        if path.startswith("@factory/"):
            f = ROOT / path[9:]
            return len(f.read_text().splitlines()) if f.exists() else None
        return len(r.text(path).splitlines()) if path in r.files else None

    bad = gate.check_model(m.d, lines)
    if bad:
        print("Refused to publish:", *bad[:20], sep="\n  ")
        return 1
    out = folder / app
    out.mkdir(parents=True, exist_ok=True)
    # Risk pages list weaknesses and this repository is public, so nothing here is committed by default
    if not (folder / ".gitignore").exists():
        (folder / ".gitignore").write_text("*\n!.gitignore\n")
    own = out / "owner.yaml"
    if not own.exists():
        own.write_text(
            "# Only a person can answer these. Leave blank if unknown.\n"
            + "".join(f"# {q}\n{k}:\n" for k, q in BASIC)
            + "# Needed only if commercial is true.\n"
            + "".join(f"# {q}\n# {k}:\n" for k, q in COMMERCIAL)
        )
    owner = yaml.safe_load(own.read_text()) or {}
    if owner.get("commercial") is False:
        # One owner is normal for a personal project, not a risk
        m.d["risks"] = [x for x in m.d["risks"] if x["id"] != "single-owner"]
    (out / "model.json").write_text(json.dumps(m.d, indent=1) + "\n")
    fs = facts(m.d, ex)
    (out / "facts.jsonl").write_text("".join(json.dumps(f) + "\n" for f in fs))
    render(r, m, ex, scan, owner, out)
    index(folder)
    size = (out / "facts.jsonl").stat().st_size
    print(
        f"{app}: {len(m.d['nodes'])} nodes, {len(m.d['edges'])} edges, {len(m.d['risks'])} risks, {len(fs)} facts; "
        f"{size:,} bytes of facts stand in for {m.d['metrics']['repo_bytes']['value']:,} bytes of source"
    )
    return 0


def check_report(a):
    fs = {f["id"]: f["fact"] for f in map(json.loads, a.facts.read_text().splitlines())}
    bad = gate.check_report(a.report.read_text(), fs)
    print(*(bad or ["Every line cites real facts."]), sep="\n")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(required=True)
    b = sub.add_parser("build")
    b.add_argument("repo", type=Path)
    b.add_argument("--scan", type=Path)
    b.add_argument(
        "--docs", action="append", default=[], help="extra document about the app, relative to the repo root"
    )
    b.add_argument("--out", type=Path, default=Path("docs/organization-wiki"), help="wiki folder")
    b.add_argument("--name", help="what to call the app; the folder name if left out")
    b.set_defaults(fn=build)
    c = sub.add_parser("check-report")
    c.add_argument("report", type=Path)
    c.add_argument("facts", type=Path)
    c.set_defaults(fn=check_report)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
