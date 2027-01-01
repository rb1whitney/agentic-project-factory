"""Explain a system to someone new: what each service is, its technology, what is inside it, how requests travel
through it, and which parts are tied together. Used by wiki.py. Everything comes from the code; no AI runs in here."""

import collections
import json
import re
import subprocess

import decisions
import risks

LANGUAGES = {
    ".go": "Go", ".java": "Java", ".kt": "Kotlin", ".cs": "C#", ".ts": "TypeScript", ".tsx": "TypeScript",
    ".js": "JavaScript", ".py": "Python", ".php": "PHP", ".rs": "Rust", ".rb": "Ruby", ".ex": "Elixir",
    ".exs": "Elixir", ".cpp": "C++", ".h": "C++",
}  # fmt: skip
# What a library or image is for. Matched against its name, most telling first.
FRAMEWORKS = [
    (r"spring-boot|springframework\.boot", "Spring Boot"), (r"^next$", "Next.js"), (r"^react$", "React"),
    (r"^Microsoft\.EntityFrameworkCore$|Npgsql\.EntityFramework", "Entity Framework"), (r"^actix-web$", "Actix Web"),
    (r"^slim/slim$", "Slim"), (r"^sinatra$", "Sinatra"), (r"^phoenix$", "Phoenix"), (r"^express$", "Express"),
    (r"^fastapi$", "FastAPI"), (r"^flask$", "Flask"), (r"^gradio$", "Gradio"), (r"^locust", "Locust"),
    (r"langgraph|langchain", "LangChain"), (r"ktor", "Ktor"), (r"^mkdocs", "MkDocs"),
    (r"grpc(?!\.tools)", "gRPC"), (r"kafka|sarama", "Kafka client"),
    (r"lib/pq|npgsql|postgresql|psycopg", "PostgreSQL client"),
    (r"redis|valkey", "Redis client"), (r"hibernate|spring-data-jpa", "JPA"),
]  # fmt: skip
PRODUCTS = [
    (r"postgres", "PostgreSQL database", "data"), (r"mysql|mariadb", "MySQL database", "data"),
    (r"mongo", "MongoDB database", "data"), (r"valkey|redis", "In-memory data store", "data"),
    (r"kafka", "Message queue", "data"), (r"rabbitmq", "Message queue", "data"),
    (r"flagd", "Feature flag service", "support"), (r"collector", "Collects telemetry and passes it on", "support"),
    (r"jaeger", "Stores and shows traces", "support"), (r"grafana", "Dashboards", "support"),
    (r"prometheus", "Stores metrics", "support"), (r"opensearch|elasticsearch", "Search and log store", "support"),
    (r"envoy", "Envoy proxy", "app"), (r"nginx", "nginx web server", "app"),
]  # fmt: skip
STORE = re.compile(
    r"(?:^|\.)_?(?:db|redis|cache|dbContext|jdbcTemplate|\w*Repository|entityManager)(?:\(\))?\.(\w+)$", re.I
)
PLUMBING = re.compile(r"(ensure|connect|init|open|ping|close|setup)", re.I)  # checks the connection, not the work
STORE_READ = re.compile(r"(Query|HashGet|StringGet|find|get|select|count|exists)\w*$", re.I)
STORE_WRITE = re.compile(r"(Exec|HashSet|StringSet|SaveChanges|save|insert|update|delete|persist|merge)\w*$", re.I)
MANIFESTS = {
    "package.json": None,
    ".csproj": r'PackageReference\s+Include="([^"]+)"(?:\s+Version="([^"]+)")?',
    "build.gradle": r"""["']([\w.-]+:[\w.-]+):([\w.$\{\}-]+)["']""",
    "requirements.txt": r"^([A-Za-z][\w.\[\]-]*)\s*==\s*([\w.]+)",
    "Gemfile": r"""^\s*gem ["']([\w-]+)["'](?:,\s*["']([^"']+)["'])?""",
    "mix.exs": r"""\{:(\w+),\s*"([^"]+)\"""",
    "pom.xml": r"<artifactId>([\w.-]+)</artifactId>\s*<version>([\w.-]+)</version>",
    "composer.json": r'^\s*"([\w.-]+/[\w.-]+)": "[v^~]*([\d.]+)"',
    "Cargo.toml": r'^([\w-]+) = (?:"|\{ version = ")([\d.]+)"',
    "go.mod": r"^\s+(\S+\.\S+/\S+) v([\d.]+)\S*$",
}


def libraries(repo, folder):
    """(build file, [{name, version, at}]) from the build file nearest the top of the service."""
    mine = [f for f in repo.files if f.startswith(f"{folder}/") and not risks.SKIP.search(f)]
    for f in sorted(mine, key=lambda f: (f.count("/"), f)):
        kind = next(
            (k for k in MANIFESTS if f.endswith("/" + k) or (k[0] == "." and f.endswith(k)) or f.endswith(k + ".kts")),
            None,
        )
        if not kind:
            continue
        text = repo.text(f)
        if kind == "package.json":
            found = list((json.loads(text).get("dependencies") or {}).items())
            return f, [{"name": n, "version": v.lstrip("^~"), "at": repo.at(f, text.find(f'"{n}"'))} for n, v in found]
        hits = re.finditer(MANIFESTS[kind], text, re.M)
        central = {}  # .NET can keep every version in one shared file
        for props in (x for x in repo.files if kind == ".csproj" and x.endswith("Directory.Packages.props")):
            central |= dict(re.findall(r'PackageVersion\s+Include="([^"]+)"\s+Version="([^"]+)"', repo.text(props)))
        return f, [
            {"name": m[1], "version": m[2] or central.get(m[1], "not pinned here"), "at": repo.at(f, m.start(1))}
            for m in hits
        ]
    return None, []


def technology(repo, folder, libs, image):
    """('Go', ['gRPC', 'Kafka client'], lines of code)"""
    lines = collections.Counter()
    for f in repo.files if folder else []:
        ext = "." + f.rsplit(".", 1)[-1]
        if f.startswith(f"{folder}/") and ext in LANGUAGES and not risks.SKIP.search(f):
            lines[LANGUAGES[ext]] += repo.text(f).count("\n")
    tools = [label for pattern, label in FRAMEWORKS if any(re.search(pattern, b["name"], re.I) for b in libs)]
    if not lines and (known := product(image)):
        return known[0], [], 0
    return (lines.most_common(1)[0][0] if lines else None), list(dict.fromkeys(tools)), sum(lines.values())


def described(says, offers, known):
    """One plain sentence for a table: the README's own words, else what the service answers, else what the image is."""
    if says:
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", says["text"])
        return re.split(r"(?<=[a-z)`])\.\s", text)[0].rstrip(".").replace("|", "/")
    if offers:
        return "Answers " + ", ".join(f"`{o['name'].split('.')[-1]}`" for o in offers[:4])
    return known[0] if known else "No description found"


def product(image):
    name = (image or "").lower().rsplit("/", 1)[-1]
    return next(((label, kind) for pattern, label, kind in PRODUCTS if re.search(pattern, name)), None)


def inside(code, folder, most=6):
    """The files that hold the most behaviour, with what they can do."""
    rows = []
    for f, fns in code.functions.items():
        names = list(dict.fromkeys(x.name for x in sorted(fns, key=lambda x: x.start - x.end) if x.name))
        if f.startswith(f"{folder}/") and names:
            rows.append((sum(x.end - x.start for x in fns), f, names))
    return [(f, names) for _, f, names in sorted(rows, reverse=True)[:most]], len(rows)


Step = collections.namedtuple("Step", "src dst what at later", defaults=(False,))


class Trace:
    """Follows a request from service to service, by matching each call to the function that answers it."""

    def __init__(self, repo, code, facts, connections):
        self.repo, self.code, self.facts, self.connections = repo, code, facts, connections
        self.local, self.rpc, self.path = {}, {}, {}
        for name, f in facts.items():
            self.local[name] = collections.defaultdict(list)
            for file, fns in code.functions.items():
                if f["folder"] and file.startswith(f["folder"] + "/"):
                    for x in fns:
                        if x.name and risks.has_body(x):
                            self.local[name][x.name].append(x)
            for o in f["offers"]:
                if o["kind"] == "gRPC":
                    self.rpc.setdefault(o["name"].split(".")[-1].lower(), name)
                else:
                    self.path[o["name"].split(" ")[-1].strip("/").lower()] = (name, o)

    def image(self, name):
        run = self.facts[name]["run"]["image"]
        return (run or {}).get("image", "") + " " + name

    def stores(self, name):
        """(databases, queues) this service is connected to."""
        kinds = {c["to"]: (product(self.image(c["to"])) or ("", "")) for c in self.connections if c["from"] == name}
        queues = [n for n, (label, _) in kinds.items() if "queue" in label]
        return [n for n, (_, kind) in kinds.items() if kind == "data" and n not in queues], queues

    def answer(self, service, name, offer=None):
        """The function in this service that handles the named operation."""
        if offer:
            f, _, line = offer["at"].partition(":")
            after = [x for x in self.code.functions.get(f, []) if self.code.line(f, x.start) >= int(line) and x.name]
            return min(after, key=lambda x: x.start, default=None)
        hits = [x for n, all_ in self.local[service].items() if n.lower() == name.lower() for x in all_]
        # The one that answers the network is the one that goes on to do something
        return max(hits, key=lambda x: len(x.calls), default=None)

    def steps(self, service, fn, only=None, seen=()):
        out = []
        if fn is None or (service, fn.file, fn.name) in seen or (seen and PLUMBING.match(fn.name)) or len(seen) > 12:
            return out
        seen = (*seen, (service, fn.file, fn.name))
        databases, queues = self.stores(service)
        for end, start, name, text in fn.calls:
            if only and not (only[0] <= start and end <= only[1]):
                continue
            at = f"{fn.file}:{self.code.line(fn.file, start)}"
            e = risks.direct(self.code, fn, start, end, name, text, self.local[service])
            store = STORE.search(name)
            if e and e.kind == "queue" and queues:
                out.append(Step(service, queues[0], "publish", at))
                for reader in self.readers(queues[0], service):
                    out.append(Step(queues[0], reader, "read later", at, True))
                    out += [s._replace(later=True) for s in self.background(reader)]
            elif e and e.kind == "gRPC" and (there := self.rpc.get(e.name.lower())) and there != service:
                out.append(Step(service, there, e.name, at))
                out += self.steps(there, self.answer(there, e.name), None, seen)
            elif e and e.kind == "HTTP" and (hit := self.path.get(e.name.lower())) and hit[0] != service:
                out.append(Step(service, hit[0], hit[1]["name"], at))
                out += self.steps(hit[0], self.answer(hit[0], "", hit[1]), None, seen)
            elif store and len(databases) == 1 and (STORE_READ.match(store[1]) or STORE_WRITE.match(store[1])):
                out.append(Step(service, databases[0], "read" if STORE_READ.match(store[1]) else "save", at))
            elif target := risks.resolve(name, fn, self.local[service]):
                out += self.steps(service, target, None, seen)
        return out

    def readers(self, queue, writer):
        return [c["from"] for c in self.connections if c["to"] == queue and c["from"] != writer and c["used"]]

    def background(self, service):
        """What a queue reader does with its own database."""
        found = []
        for fns in self.local[service].values():
            for fn in fns:
                found += [s for s in self.steps(service, fn) if s.src == service]
        return list({(s.dst, s.what): s for s in found}.values())

    def workflow(self, action):
        """Every step behind one customer action, in the order the code makes them, without repeats."""
        entry = next(
            (n for n, f in self.facts.items() if f["folder"] and action.get("route", "").startswith(f["folder"] + "/")),
            None,
        )
        fns = [x for x in self.code.functions.get(action.get("route"), []) if x.name]
        if not entry or not fns:
            return None
        fn, only = max(fns, key=lambda x: x.end - x.start), None
        verb = action["name"].split(" ")[0]
        if m := re.search(rf"case ['\"]{verb}['\"].*?(?=\n\s*case ['\"]|\n\s*default:|\Z)", fn.text, re.S):
            before = len(fn.text[: m.start()].encode())
            only = (fn.start + before, fn.start + before + len(m[0].encode()))
        first = {}
        for s in self.steps(entry, fn, only):
            first.setdefault((s.src, s.dst, s.what), s)
        steps = list(first.values())
        name = next((s.what for s in steps if s.src == entry), action["name"])
        return {"name": risks.phrase(name).capitalize(), "action": action["name"], "entry": entry, "steps": steps}


def safe(name):
    return re.sub(r"\W", "_", name)


def sequence(flow):
    """A Mermaid sequence diagram of one workflow."""
    people = list(dict.fromkeys(["Customer", flow["entry"], *(n for s in flow["steps"] for n in (s.src, s.dst))]))
    L = ["```mermaid", "sequenceDiagram"] + [f"  participant {safe(p)} as {p}" for p in people]
    L.append(f"  Customer->>{safe(flow['entry'])}: {flow['action']}")
    L += [f"  {safe(s.src)}{'--)' if s.later else '->>'}{safe(s.dst)}: {s.what}" for s in flow["steps"]]
    return [*L, "```"]


def setup(facts, connections, trace):
    """A Mermaid picture of the whole system. Support tools are left out; they connect to everything."""
    used = [c for c in connections if c["used"]]
    shown = list(dict.fromkeys(n for c in used for n in (c["from"], c["to"])))
    called = {c["to"] for c in used}
    groups = {"Way in": [], "Services": [], "Data and queues": []}
    for n in shown:
        kind = (product(trace.image(n)) or ("", "app"))[1]
        groups[
            "Data and queues" if kind == "data" else "Services" if n in called or reads(n, used, trace) else "Way in"
        ].append(n)
    L = ["```mermaid", "flowchart LR"]
    for i, (title, names) in enumerate(groups.items()):
        if names:
            shape = ('[("', '")]') if title.startswith("Data") else ('["', '"]')
            L += [f'  subgraph g{i}["{title}"]', *(f"    {safe(n)}{shape[0]}{n}{shape[1]}" for n in names), "  end"]
    for c in used:
        queue = "queue" in (product(trace.image(c["to"])) or ("",))[0]
        if queue and reads(c["from"], used, trace):
            L.append(f"  {safe(c['to'])} -.-> {safe(c['from'])}")
        else:
            L.append(f"  {safe(c['from'])} --> {safe(c['to'])}")
    return [*L, "```"]


def reads(name, used, trace):
    """A service nobody calls that is wired to a queue is there to read from it."""
    queues = trace.stores(name)[1]
    return bool(queues) and not any(c["to"] == name for c in used)


def around(name, facts, connections, trace):
    """A Mermaid picture of one service: who calls it, and what it uses."""
    used = [c for c in connections if c["used"] and name in (c["from"], c["to"])]
    if not used:
        return []
    L = ["```mermaid", "flowchart LR", f'  {safe(name)}["{name}"]', f"  style {safe(name)} stroke-width:4px"]
    for n in dict.fromkeys(n for c in used for n in (c["from"], c["to"]) if n != name):
        data = (product(trace.image(n)) or ("", ""))[1] == "data"
        L.append(f'  {safe(n)}{"[(" if data else "["}"{n}"{")]" if data else "]"}')
    for c in used:
        queue = "queue" in (product(trace.image(c["to"])) or ("",))[0]
        back = queue and reads(c["from"], connections, trace)
        L.append(f"  {safe(c['to'])} -.-> {safe(c['from'])}" if back else f"  {safe(c['from'])} --> {safe(c['to'])}")
    return [*L, "```"]


def parts(name, code, trace, most=14):
    """A Mermaid picture of the files inside one service and which use which. Empty when there is nothing to show."""
    uses = collections.Counter()
    for fns in trace.local[name].values():
        for fn in fns:
            for _, _, call, _ in fn.calls:
                hit, owner = risks.resolve(call, fn, trace.local[name]), call.rpartition(".")[0].split(".")[-1].lower()
                if not hit or hit.file == fn.file:
                    continue
                # `list.add` is not our own add(): the owner must name the file or folder it lives in
                home = re.sub(r"[^a-z0-9/]", "", hit.file.rsplit(".", 1)[0].lower()).split("/")[-2:]
                if not owner or any(re.sub(r"[^a-z0-9]", "", owner) in h for h in home):
                    uses[(fn.file, hit.file)] += 1
    top = [pair for pair, _ in uses.most_common(most)]
    if not top:
        return []
    files = {f: f"p{i}" for i, f in enumerate(dict.fromkeys(f for pair in top for f in pair))}
    L = ["```mermaid", "flowchart LR"] + [f'  {i}["{f.split("/")[-1]}"]' for f, i in files.items()]
    return [*L, *(f"  {files[a]} --> {files[b]}" for a, b in top), "```"]


def changed_together(repo, facts, least=5):
    """Pairs of services that the same commits keep changing. None when the copy holds too little history."""
    log = subprocess.run(
        ["git", "-C", repo.root, "log", "--no-merges", "--no-renames", "--name-only", "--format=%x00", "-n", "3000"],
        capture_output=True, text=True,
    ).stdout.split("\0")[1:]  # fmt: skip
    if len(log) < 50:
        return None, len(log)
    folders = {f["folder"]: n for n, f in facts.items() if f["folder"]}
    alone, both = collections.Counter(), collections.Counter()
    for commit in log:
        code = [f for f in commit.split("\n") if risks.CODE.search(f) and not risks.SKIP.search(f)]
        hit = sorted({n for folder, n in folders.items() for f in code if f.startswith(folder + "/")})
        if len(hit) > 4:
            continue  # a change to everything says nothing about any pair
        alone.update(hit)
        both.update((a, b) for i, a in enumerate(hit) for b in hit[i + 1 :])
    rows = [(a, b, n, n / min(alone[a], alone[b])) for (a, b), n in both.items() if n >= least]
    return sorted(rows, key=lambda r: -r[3]), len(log)


def is_data(trace, name):
    return (product(trace.image(name)) or ("", ""))[1] == "data"


def coupling(flows, connections, trace, tables_of):
    """What cannot be changed or stopped on its own, strongest first: (kind, services, why)."""
    out, operations = [], collections.defaultdict(set)
    for flow in flows:
        for s in flow["steps"]:
            if not s.later and not is_data(trace, s.dst):
                operations[(s.src, s.dst)].add(s.what)
    shared = collections.defaultdict(set)
    for c in connections:
        kind = product(trace.image(c["to"])) or ("", "")
        if c["used"] and kind[1] == "data" and "queue" not in kind[0]:
            shared[c["to"]].add(c["from"])
    for store, users in shared.items():
        if len(users) > 1:
            common, which = decisions.sharing(sorted(users), tables_of)
            if common:
                out.insert(
                    0,
                    (
                        "Shared tables",
                        sorted(users),
                        f"all use {which} in {store}, so changing it can break each of them",
                    ),
                )
            else:
                known = "but not the same tables" if common is False else "and which tables each uses could not be read"
                out.append(
                    ("Shared database", sorted(users), f"all use {store}, {known}. If it stops, all of them stop")
                )
    for (a, b), names in sorted(operations.items(), key=lambda x: -len(x[1])):
        if (b, a) in operations and a < b:
            out.append(("Call each other", [a, b], "neither can be released or stopped alone"))
        if len(names) > 1:
            out.append(("Several calls", [a, b], f"{a} uses {len(names)} operations: {', '.join(sorted(names))}"))
    for flow in flows:
        need = list(
            dict.fromkeys(n for s in flow["steps"] if not s.later for n in (s.src, s.dst) if not is_data(trace, n))
        )
        if len(need) > 4:
            out.append(("Long chain", need, f'"{flow["name"]}" waits on all {len(need)} of these'))
    return out
