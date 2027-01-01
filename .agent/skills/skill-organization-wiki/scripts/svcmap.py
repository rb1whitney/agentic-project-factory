#!/usr/bin/env python3
"""Map which services depend on which, from Compose files and source only, and predict who suffers when one fails.

  svcmap.py REPO OUT_DIR -f compose.yaml [-f compose.full.yaml ...] [--notes notes.yaml]

A connection is "configured" when a service is given another's address, and "used" when its source also reads that
setting. Connected does not mean it fails without it: a caller may log the error and go on. Code alone rarely settles
that, so those judgements come from a notes file, each with the line that supports it.
"""

import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import yaml

# Telemetry goes everywhere and carries no customer request, so it is counted but kept off the map
TELEMETRY = re.compile(r"^(OTEL_|PUBLIC_OTEL|TRACELOOP|OPAMP|GRAFANA|JAEGER|PROMETHEUS|OPENSEARCH|FIREPIT)")
FLAGS = re.compile(r"^(FLAGD_|OFREP_)")
SKIP = re.compile(
    r"(^|/)(node_modules|tests?|genproto|protos|cypress[^/]*)(/|$)|\.(md|lock|json|png|svg)$|_test\.|\.env"
)


def settings(repo):
    """The .env file with ${X} references resolved."""
    env = {}
    for row in (repo / ".env").read_text().splitlines():
        m = re.match(r"([A-Z0-9_]+)=(.*?)(\s+#.*)?$", row)
        if m:
            env[m.group(1)] = expand(m.group(2), env)
    return env


def expand(text, env):
    return re.sub(r"\$\{(\w+)(?::-([^}]*))?\}", lambda m: env.get(m.group(1)) or m.group(2) or "", str(text))


def check_name(name):
    """Service names become folder names, and the repository being read is not trusted, so a name may not be a path."""
    if not re.fullmatch(r"[A-Za-z0-9_][\w.-]*", str(name), re.A):
        sys.exit(f"stopped: {str(name)[:80]!r} is not a service name")
    return name


def web(address):
    """A git address as a web page, or nothing if it is not one. A login or token in it must never reach a page."""
    url = urlsplit(re.sub(r"^git@([^:/]+):", r"https://\1/", address.strip()))
    if url.scheme != "https" or not url.hostname:
        return ""
    return f"https://{url.hostname}{f':{url.port}' if url.port else ''}{url.path}".rstrip("/").removesuffix(".git")


def services(repo, files, env):
    out = {}
    for f in files:
        rows = (repo / f).read_text().splitlines()
        for name, s in (yaml.safe_load("\n".join(rows)).get("services") or {}).items():
            check_name(name)
            start = next(i for i, x in enumerate(rows) if x == f"  {name}:")
            later = range(start + 1, len(rows))
            end = next((i for i in later if re.match(r"  \S|\S", rows[i]) and rows[i][2:3] != "#"), len(rows))
            me = out.setdefault(name, {"env": {}, "src": None, "importance": None, "file": f, "line": start + 1})
            raw = s.get("environment") or []
            for item in raw.items() if isinstance(raw, dict) else (x.partition("=")[::2] for x in raw):
                key, val = item
                named = re.compile(rf"\b{re.escape(key)}\b")
                line = next((i + 1 for i in range(start, end) if named.search(rows[i])), start + 1)
                me["env"][key] = (expand(val, env) if val else env.get(key, ""), f"{f}:{line}")
                g = re.search(r"service\.criticality=(\w+)", str(val))
                if g:
                    me["importance"] = g.group(1)
            build = s.get("build") if isinstance(s.get("build"), dict) else {}
            docker = expand(build.get("dockerfile", ""), env)
            g = re.match(r"(?:\./)?(src/[^/]+)/", docker)
            if g:
                me["src"] = g.group(1)
    return out


def sources(repo):
    files = subprocess.check_output(["git", "-C", repo, "ls-files", "src"], text=True).splitlines()
    out = {}
    for f in files:
        if not SKIP.search(f) and (repo / f).stat().st_size < 400_000:
            try:
                out[f] = (repo / f).read_text()
            except UnicodeDecodeError:
                continue
    return out


def find(src, folder, word):
    for f, t in src.items():
        if folder and f.startswith(folder + "/"):
            m = re.search(rf"\b{re.escape(word)}\b", t)
            if m:
                return f"{f}:{t[: m.start()].count(chr(10)) + 1}"
    return None


def points_at(val, host):
    return re.search(rf"(^|[/@=,]){re.escape(host)}(?=[:/;,]|$)", val)


def connections(svc, src):
    edges, plumbing = {}, collections.Counter()
    for name, s in svc.items():
        for key, (val, where) in s["env"].items():
            if name == "otel-collector":  # it scrapes everyone; nothing a customer does waits for it
                plumbing["telemetry"] += any(o != name and points_at(val, o) for o in svc)
                continue
            for other in svc:
                if other == name or not points_at(val, other):
                    continue
                if TELEMETRY.match(key) or other == "otel-collector":
                    plumbing["telemetry"] += 1
                elif FLAGS.match(key):
                    plumbing["feature flags"] += 1
                else:
                    new = {"from": name, "to": other, "setting": key, "configured": where, "used": None}
                    e = edges.setdefault((name, other), new)
                    e["used"] = e["used"] or find(src, s["src"], key)
    return list(edges.values()), plumbing


def handler(text, verb):
    """Only the part of a route that serves this verb, plus the imports that part uses."""
    parts = re.split(r"(?m)^\s*(?:case '([A-Z]+)'|default)\s*:", text)
    body = next((parts[i + 1] for i in range(1, len(parts) - 1, 2) if parts[i] == verb), None)
    if body is None:
        return text
    words = set(re.findall(r"\w+", body))
    used = [
        m.group(0)
        for m in re.finditer(r"import (.+?) from '[^']+';", text)
        if words & set(re.findall(r"\w+", m.group(1)))
    ]
    return "\n".join(used) + body


def journeys(src, env, svc, only_when=()):
    """Shopper action -> frontend route -> services that route's own imports reach, split into always and sometimes."""
    sometimes = {(n["through"], n["to"]) for n in only_when}
    load = next((f for f in src if f.endswith("locustfile.py")), None)
    pages = {f: t for f, t in src.items() if "/pages/api/" in f}
    if not load or not pages:
        return []

    def reach(f, seen, text=None):
        """{(host, always?)}"""
        if f in seen or f not in src:
            return set()
        seen = seen | {f}
        text = text or src[f]
        addresses = [env.get(k, "") for k in re.findall(r"\b([A-Z_]+_ADDR)\b", text)]
        got = {(h, True) for h in svc if any(points_at(x, h) for x in addresses)}
        for rel in re.findall(r"from '(\.[^']+)'", text):
            base = (Path(f).parent / rel).as_posix()
            while "/../" in base:
                base = re.sub(r"[^/]+/\.\./", "", base, count=1)
            for ext in (".ts", ".tsx", "/index.ts"):
                got |= reach(base + ext, seen)
        return {(h, always and (f, h) not in sometimes) for h, always in got}

    out = {}
    for m in re.finditer(r"client\.(get|post|delete)\(\s*\"(/api/[a-z]+)/?\"(\s*\+)?", src[load]):
        verb, path, item = m.group(1).upper(), m.group(2), bool(m.group(3))
        route = next((f for f in pages if f.endswith(f"{path}/[productId]/index.ts" if item else f"{path}.ts")), None)
        if not route:
            continue
        found = reach(route, frozenset(), handler(src[route], verb))
        hosts = {h for h, always in found if always}
        line = src[load][: m.start()].count("\n") + 1
        out[f"{verb} {path}" + ("/{id}" if item else "")] = {
            "calls": sorted(hosts),
            "sometimes": sorted({h for h, _ in found} - hosts),
            "action": f"{load}:{line}",
            "route": route,
        }
    return [{"name": k, **v} for k, v in sorted(out.items())]


def affected(edges, down, soft=frozenset()):
    """Everything that reaches `down`, following callers; soft connections stop the spread."""
    hit, todo = set(), [down]
    while todo:
        x = todo.pop()
        for e in edges:
            if e["to"] == x and e["from"] not in hit and (e["from"], e["to"]) not in soft:
                hit.add(e["from"])
                todo.append(e["from"])
    return hit - {down}


def quoted(repo, note):
    f, line = note["evidence"].rsplit(":", 1)
    rows = (repo / f).read_text().splitlines()
    if int(line) > len(rows) or note["text"] not in rows[int(line) - 1]:
        sys.exit(f"Note is out of date: {note['evidence']} no longer contains {note['text']!r}")


def broken_actions(trips, edges, down, soft):
    """Every action passes through the frontend; past it, only the services that action's own route calls matter."""
    real = affected(edges, down, soft) | {down}
    everything = down in ("frontend", "frontend-proxy")
    return ([t["name"] for t in trips if everything or real & set(t["calls"])],
            [t["name"] for t in trips if not everything and not real & set(t["calls"]) and real & set(t["sometimes"])])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("repo", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("-f", dest="files", action="append", required=True)
    ap.add_argument("--notes", type=Path)
    a = ap.parse_args()
    env = settings(a.repo)
    svc, src = services(a.repo, a.files, env), sources(a.repo)
    edges, plumbing = connections(svc, src)
    notes = yaml.safe_load(a.notes.read_text()) if a.notes else {}
    soft = {}
    for n in notes.get("survives_without", []):
        quoted(a.repo, n)
        if not any((e["from"], e["to"]) == (n["from"], n["to"]) for e in edges):
            sys.exit(f"Note names a connection the map does not have: {n['from']} -> {n['to']}")
        soft[(n["from"], n["to"])] = n
    for n in notes.get("only_when", []):
        quoted(a.repo, n)
    trips = journeys(src, env, svc, notes.get("only_when", []))
    predict = []
    for name in svc:
        graph, real = affected(edges, name), affected(edges, name, soft.keys())
        broken, sometimes = broken_actions(trips, edges, name, soft.keys())
        if graph:
            predict.append(
                {
                    "down": name,
                    "connected": sorted(graph),
                    "fails": sorted(real - {"frontend", "frontend-proxy", "load-generator"}),
                    "shopper_actions_broken": broken,
                    "broken_sometimes": sometimes,
                }
            )
    commit = subprocess.check_output(["git", "-C", a.repo, "rev-parse", "HEAD"], text=True).strip()
    data = {"schema": "svcmap/1", "commit": commit, "files": a.files,
            "services": {k: {"importance": v["importance"], "src": v["src"]} for k, v in svc.items()},
            "connections": edges, "left_out": dict(plumbing), "soft": list(soft.values()),
            "actions": trips, "predictions": predict}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "service-map.json").write_text(json.dumps(data, indent=1) + "\n")

    used = [e for e in edges if e["used"]]
    drawn = sorted({x for e in used for x in (e["from"], e["to"])})
    gid = {n: f"s{i}" for i, n in enumerate(drawn)}
    lines = [
        "# Service map: predicted from code, not yet observed",
        "",
        f"Commit `{commit[:10]}`. Solid lines: assumed needed. Dotted: the caller is expected to carry on without it.",
        "",
        "```mermaid",
        "flowchart LR",
    ]
    lines += [f'  {gid[n]}["{n}"]' for n in drawn]
    lines += [f"  {gid[e['from']]} {'-.->' if (e['from'], e['to']) in soft else '-->'} {gid[e['to']]}" for e in used]
    lines += ["```", "", "## If this service stops", ""]
    lines += ["| Service down | Authors' label | Connected to it | Predicted to fail "
              "| Shopper actions broken | Broken in some cases |", "| --- | --- | --- | --- | --- | --- |"]
    for p in sorted(predict, key=lambda p: (-len(p["shopper_actions_broken"]), p["down"])):
        always, sometimes = (", ".join(f"`{x}`" for x in p[k]) for k in ("shopper_actions_broken", "broken_sometimes"))
        cells = [p["down"], svc[p["down"]]["importance"] or "none", str(len(p["connected"]))]
        cells += [", ".join(p["fails"]) or "nothing else", always or "none", sometimes or "-"]
        lines.append(f"| {' | '.join(cells)} |")
    lines += ["", "## Judgements behind the table", ""]
    for n in [*soft.values(), *notes.get("only_when", [])]:
        lines.append(f"- {n.get('from', 'product pages')} -> {n['to']}: {n['meaning']} (`{n['evidence']}`)")
    lines += ["", "## Connections", "", "| From | To | Configured | Used in code |", "| --- | --- | --- | --- |"]
    lines += [f"| {e['from']} | {e['to']} | {e['configured']} | {e['used'] or 'not found'} |" for e in edges]
    (a.out / "service-map.md").write_text("\n".join(lines) + "\n")
    print(f"{len(svc)} services, {len(edges)} connections ({len(used)} used in code), {len(trips)} shopper actions")
    print(f"left out: {dict(plumbing)}")


if __name__ == "__main__":
    main()
