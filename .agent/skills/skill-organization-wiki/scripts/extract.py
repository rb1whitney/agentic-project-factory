"""Read an app's committed files and git history into the orgwiki/1 model. No model calls.

Every node, edge and risk carries file:line evidence, or says it is assumed or unknown.
"""

import collections
import itertools
import re
import subprocess
from pathlib import Path

import yaml
from tree_sitter_languages import get_parser

CODE = (".java", ".py", ".go", ".ts", ".tsx", ".js", ".rs", ".tf", ".hcl", ".sh", ".rego")
# Agent instructions and planning notes describe how work is done, not what the app is
NOT_PRODUCT = re.compile(
    r"^(\.agent|\.claude|\.gemini|\.codex|conductor|\.github/(agents|skills|ISSUE_TEMPLATE)|docs/archive)(/|$)"
)
STUB = re.compile(
    r"\b(skeleton implementation|stub(bed)?\b|not implemented|for now\b|mimics|hard-?coded|TODO|FIXME)", re.I
)
# claimed technology -> pattern that proves it outside the docs
TECH = {
    "Aurora": r"aurora",
    "CloudFront": r"aws_cloudfront|cloudfront\.aws",
    "AWS WAF": r"aws_waf|wafv2",
    "Application Load Balancer": r'load_balancer_type|resource "aws_(lb|alb)"|alb\.ingress',
    "ArgoCD": r"argoproj\.io",
    "Crossplane": r"crossplane\.io",
    "Grafana": r"grafana",
    "Prometheus": r"prometheus",
    "KMS": r"kms_(master_)?key|aws_kms|aws:kms",
    "VPC peering": r"vpc_peering",
    "circuit breaker": r"resilience4j|circuitbreaker",
    "PagerDuty": r"pagerduty",
    "Kafka": r"kafka",
    "Redis": r"redis",
    "HashiCorp Vault": r"vault\.hashicorp|hashicorp/vault",
    "EKS": r"aws_eks|eks\.aws",
    "Distroless": r"distroless",
    "Gatekeeper": r"gatekeeper\.sh",
    "cache": r"@Cacheable|redis|memcached",
}

# Settings worth reporting. An allow list, so a password can never be copied out.
TF_KEEP = (
    "engine_version|instance_class|retention_in_days|namespace|multi_az|storage_encrypted|deletion_protection|"
    "comparison_operator|threshold|name_prefix|log_group_name|metric_name"
)
ADMIT = re.compile(
    r"[^.>|]*\b(?:not yet|never|not) (?:been )?"
    r"(?:run|installed|deployed|tested|verified|validated|released)\b[^.|]*\.?",
    re.I,
)

FACTORY = Path.cwd()  # where "@factory/" documents are read from


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")


class Repo:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.commit = self.git("rev-parse", "HEAD").strip()
        # Committed regular files only; a submodule or symlink entry has no text of its own
        tree = (x.split("\t", 1) for x in self.git("-c", "core.quotePath=false", "ls-tree", "-r", "HEAD").splitlines())
        self.files = [f for meta, f in tree if meta.startswith("100")]
        self._text = {}
        remotes = self.git("remote").split()
        url = self.git("remote", "get-url", "origin").strip() if "origin" in remotes else ""
        web = re.sub(r"^git@([^:]+):", r"https://\1/", re.sub(r"\.git$", "", url))
        # A token in the address must never reach a page
        self.web = re.sub(r"//[^/@]*@", "//", web) if web.startswith("https://") else ""

    def git(self, *a):
        return subprocess.check_output(["git", "-C", str(self.path), *a], text=True, errors="replace")

    def text(self, f):
        """Committed content, so uncommitted edits never leak into a report stamped with HEAD."""
        if f not in self._text:
            self._text[f] = self.git("show", f"HEAD:{f}") if f in self.files else ""
        return self._text[f]

    def line(self, f, pat, flags=0):
        for i, row in enumerate(self.text(f).splitlines(), 1):
            if re.search(pat, row, flags):
                return i
        return None

    def match(self, *globs):
        return [f for f in self.files if any(Path(f).match(g) for g in globs)]


class Model:
    def __init__(self, app, commit):
        self.d = {
            "schema": "orgwiki/1",
            "app": app,
            "commit": commit,
            "nodes": [],
            "edges": [],
            "risks": [],
            "metrics": {},
        }
        self.ids = {}

    def node(self, kind, name, ev, basis="measured", **attrs):
        i = f"{kind.lower()}:{slug(name)}"
        if i not in self.ids:
            self.ids[i] = {"id": i, "kind": kind, "name": name, "attrs": attrs, "basis": basis, "evidence": []}
            self.d["nodes"].append(self.ids[i])
        for p, row in ev:
            e = {"path": p, "line": row or 0}
            if e not in self.ids[i]["evidence"]:
                self.ids[i]["evidence"].append(e)
        return i

    def edge(self, src, rel, dst, ev, basis="measured"):
        self.d["edges"].append(
            {
                "src": src,
                "rel": rel,
                "dst": dst,
                "basis": basis,
                "evidence": [{"path": p, "line": row or 0} for p, row in ev],
            }
        )

    def risk(self, rid, title, category, severity, why, action, ev, basis="measured"):
        self.d["risks"].append(
            {
                "id": rid,
                "title": title,
                "category": category,
                "severity": severity,
                "why": why,
                "action": action,
                "basis": basis,
                "evidence": [{"path": p, "line": row or 0} for p, row in ev],
            }
        )

    def metric(self, name, value, unit, method, basis="measured"):
        self.d["metrics"][name] = {"value": value, "unit": unit, "basis": basis, "method": method}

    def kind(self, k):
        return [n for n in self.d["nodes"] if n["kind"] == k]


def txt(n):
    return n.text.decode("utf8", "replace")


def walk(n, *types):
    if n.type in types:
        yield n
    for c in n.children:
        yield from walk(c, *types)


def annotations(node):
    """{annotation: (first path-like string, line)} for a Java class, method or field."""
    out = {}
    for m in (c for c in node.children if c.type == "modifiers"):
        for a in m.children:
            if a.type in ("annotation", "marker_annotation"):
                s = re.search(r'(?:value|name|path)?\s*=?\s*"([^"]*)"', txt(a))
                out[txt(a.child_by_field_name("name"))] = (s.group(1) if s else "", a.start_point[0] + 1)
    return out


def java(r, m, app):
    """Controllers, endpoints, entities and call reach, from the syntax tree."""
    parser = get_parser("java")
    classes = {}
    for f in r.files:
        if not f.endswith(".java") or "/test/" in f:
            continue
        tree = parser.parse(r.text(f).encode())
        for c in walk(tree.root_node, "class_declaration", "interface_declaration"):
            body = c.child_by_field_name("body")
            fields = {}
            for fd in (x for x in body.children if x.type == "field_declaration"):
                fields[txt(fd.child_by_field_name("declarator").child_by_field_name("name"))] = txt(
                    fd.child_by_field_name("type")
                )
            classes[txt(c.child_by_field_name("name"))] = dict(
                file=f,
                line=c.start_point[0] + 1,
                ann=annotations(c),
                fields=fields,
                methods=[x for x in body.children if x.type == "method_declaration"],
            )
    layer = {
        "RestController": "Web",
        "Controller": "Web",
        "Service": "Service",
        "Repository": "Data access",
        "Configuration": "Configuration",
    }
    comp = {}
    for name, c in classes.items():
        role = next((layer[a] for a in c["ann"] if a in layer), "Data access" if name.endswith("Repository") else None)
        if role:
            comp[name] = m.node("Component", name, [(c["file"], c["line"])], layer=role)
            m.edge(app, "contains", comp[name], [(c["file"], c["line"])])
        if "Entity" in c["ann"]:
            e = m.node("DataEntity", name, [(c["file"], c["line"])], fields=sorted(c["fields"]))
            m.edge(app, "contains", e, [(c["file"], c["line"])])
    for name, c in classes.items():
        for t in c["fields"].values():
            if name in comp and t in comp:
                m.edge(comp[name], "depends_on", comp[t], [(c["file"], c["line"])])
    stubs = {}
    for name, c in classes.items():
        for meth in c["methods"]:
            src, start = txt(meth), meth.start_point[0] + 1
            hit = STUB.search(src)
            if hit:
                stubs[(name, txt(meth.child_by_field_name("name")))] = (
                    c["file"],
                    start + src[: hit.start()].count("\n"),
                )
    for name, c in classes.items():
        if not {"RestController", "Controller"} & set(c["ann"]):
            continue
        base = c["ann"].get("RequestMapping", ("", 0))[0]
        tag = c["ann"].get("Tag", (name.replace("Controller", ""), c["line"]))
        cap = m.node("Capability", tag[0], [(c["file"], tag[1])], component=name)
        m.edge(app, "contains", cap, [(c["file"], tag[1])])
        for meth in c["methods"]:
            ann = annotations(meth)
            verb = next((a for a in ann if a.endswith("Mapping")), None)
            if not verb:
                continue
            start = meth.start_point[0] + 1
            path = base + ann[verb][0] if ann[verb][0].startswith("/") else base
            src = txt(meth)
            reaches = any(re.search(rf"\b{f}\s*\.", src) and t in classes for f, t in c["fields"].items())
            calls = re.findall(r"\b(\w+)\.(\w+)\(", src)
            stub = next(
                (stubs[(t, me)] for f, me in calls for fn, t in c["fields"].items() if fn == f and (t, me) in stubs),
                None,
            ) or stubs.get((name, txt(meth.child_by_field_name("name"))))
            literals = len(re.findall(r'\.put\("[^"]+",\s*(?:"|new |true|false|\d)', src))
            state = (
                "placeholder" if stub or (not reaches and literals >= 2) else "working" if reaches else "informational"
            )
            ev = list(dict.fromkeys([(c["file"], start)] + ([stub] if stub else [])))
            http = verb.replace("Mapping", "").upper()
            e = m.node("Endpoint", f"{http} {path}", ev, state=state)
            m.edge(cap, "exposes", e, [(c["file"], start)])
            m.edge(comp[name], "exposes", e, [(c["file"], start)])
            if state == "placeholder":
                how = (
                    "returns fixed values and calls no service"
                    if not reaches
                    else "calls code whose own comment says it is unfinished"
                )
                m.risk(
                    f"placeholder-{slug(path)}",
                    f"{http} {path} looks real but is a placeholder",
                    "Product",
                    "high",
                    f"The endpoint answers callers normally, but it {how}. Anyone relying on the result is misled.",
                    "Finish it, or return 501 until it is real.",
                    ev,
                )
    for name, c in classes.items():
        if c["ann"].keys() & {"Repository"} or name.endswith("Repository"):
            for e in m.kind("DataEntity"):
                if e["name"] in r.text(c["file"]):
                    m.edge(comp[name], "reads_writes", e["id"], [(c["file"], c["line"])])


def terraform(r, m, app):
    parser = get_parser("hcl")
    for f in r.match("*.tf"):
        for b in walk(parser.parse(r.text(f).encode()).root_node, "block"):
            head = [txt(c).strip('"') for c in b.children if c.type in ("identifier", "string_lit")]
            ln = b.start_point[0] + 1
            if head[0] == "resource" and len(head) == 3:
                group = str(Path(f).parent)
                src = txt(b)
                lit = dict(re.findall(rf'^\s*({TF_KEEP})\s*=\s*"?([^"\n$]+?)"?\s*(?:#.*)?$', src, re.M))
                i = m.node(
                    "CloudResource",
                    f"{group} {head[1]}.{head[2]}",
                    [(f, ln)],
                    type=head[1],
                    tool="Terraform",
                    group=group,
                    **lit,
                )
                m.edge(app, "provisions", i, [(f, ln)])
                if head[1] == "aws_db_instance":
                    eng = re.search(r'engine\s*=\s*"([^"]+)"', src)
                    ver = re.search(r'engine_version\s*=\s*"([^"]+)"', src)
                    d = m.node(
                        "DataStore",
                        f"RDS {eng.group(1) if eng else 'database'} (Terraform)",
                        [(f, ln)],
                        version=ver.group(1) if ver else None,
                    )
                    m.edge(app, "stores_in", d, [(f, ln)])
                    if re.search(r"skip_final_snapshot\s*=\s*true", src):
                        m.risk(
                            "no-final-snapshot",
                            "Deleting the database keeps no final backup",
                            "Resilience",
                            "medium",
                            "`skip_final_snapshot` is true. Deletion protection, where set, is the only thing "
                            "between a mistake and lost data.",
                            "Set skip_final_snapshot to false outside test environments.",
                            [(f, r.line(f, r"skip_final_snapshot"))],
                        )
                    if not re.search(r"backup_retention_period", src):
                        m.risk(
                            "backup-retention",
                            "Backup retention is not set for the database",
                            "Resilience",
                            "medium",
                            "The code does not say how many days of backups to keep, so recovery depends on a "
                            "provider default.",
                            "Agree a recovery point with the business and set backup_retention_period.",
                            [(f, ln)],
                        )


def docs_yaml(text):
    """Parse YAML documents; templates and other unparseable files yield nothing."""
    try:
        return [d for d in yaml.safe_load_all(text) if isinstance(d, dict)]
    except yaml.YAMLError:
        return []


def platform(r, m, app):
    paths, live = [], []
    for f in r.files:
        if NOT_PRODUCT.match(f) or not f.endswith((".yaml", ".yml")) or "/templates/" in f:
            continue
        for d in docs_yaml(r.text(f)):
            api, kind = str(d.get("apiVersion", "")), d.get("kind")
            if kind == "Composition":
                prov = (d["metadata"].get("labels") or {}).get("provider", d["metadata"]["name"])
                paths.append((f"Crossplane ({prov})", "Kubernetes", f, r.line(f, r"^kind:")))
                for step in d["spec"].get("pipeline", []):
                    for res in (step.get("input") or {}).get("resources", []):
                        b = res.get("base", {})
                        ln = r.line(f, rf"name:\s*{re.escape(res['name'])}\s*$")
                        i = m.node(
                            "CloudResource",
                            f"{prov} {res['name']}",
                            [(f, ln)],
                            type=b.get("kind"),
                            tool="Crossplane",
                            group=prov,
                        )
                        m.edge(app, "provisions", i, [(f, ln)])
                        if b.get("kind") in ("Instance", "DatabaseInstance"):
                            s = m.node("DataStore", f"{prov} managed database (Crossplane)", [(f, ln)])
                            m.edge(app, "stores_in", s, [(f, ln)])
            elif "argoproj.io" in api and kind == "Application":
                src = d["spec"].get("source", {})
                auto = (d["spec"].get("syncPolicy") or {}).get("automated") or {}
                ln = r.line(f, rf"path:\s*{re.escape(str(src.get('path')))}\s*$")
                paths.append(
                    (
                        f"Argo CD ({src.get('path')})",
                        "Kubernetes",
                        f,
                        ln,
                        dict(
                            application=d["metadata"]["name"],
                            follows=src.get("targetRevision"),
                            deploys_by_itself=bool(auto),
                            deletes_removed_items=bool(auto.get("prune")),
                        ),
                    )
                )
                if auto and src.get("targetRevision") in ("HEAD", "main", "master"):
                    live.append((f, ln))
            elif "skaffold" in api:
                paths.append(("Skaffold", "Kubernetes", f, 1))
    for f in r.match("Chart.yaml"):
        c = next(iter(docs_yaml(r.text(f))), {})
        vf = str(Path(f).parent / "values.yaml")
        v = next(iter(docs_yaml(r.text(vf))), {}) if vf in r.files else {}
        res = v.get("resources") or {}
        off = [k for k, x in v.items() if isinstance(x, dict) and x.get("enabled") is False]
        paths.append(
            (
                "Helm chart",
                "Kubernetes",
                f,
                r.line(f, r"^name:"),
                dict(
                    chart_version=c.get("version"),
                    app_version=c.get("appVersion"),
                    replicas=v.get("replicaCount"),
                    requests=" / ".join(map(str, (res.get("requests") or {}).values())),
                    limits=" / ".join(map(str, (res.get("limits") or {}).values())),
                    off_by_default=off,
                ),
            )
        )
        guards = [k for k in off if k in ("autoscaling", "podDisruptionBudget", "serviceMonitor")]
        if guards:
            m.risk(
                "guards-off",
                "Scaling, upkeep and monitoring protections are off by default",
                "Resilience",
                "low",
                f"The chart ships with these switched off: {', '.join(guards)}.",
                "Turn them on in the production values.",
                [(vf, r.line(vf, rf"^{k}:")) for k in guards],
            )
    for f in r.match("*.tf"):
        ln = r.line(f, r'resource "aws_(autoscaling_group|instance)"')
        if ln and "bastion" not in f:
            paths.append((f"Terraform virtual machines ({Path(f).parent.name})", "Virtual machines", f, ln))
    for f in r.files:
        if f.startswith("jenkins/") and f.endswith(".xml") or Path(f).name == "Jenkinsfile":
            i = m.node("Pipeline", f"Jenkins {Path(f).stem}", [(f, 1)])
            m.edge(app, "contains", i, [(f, 1)])
    for f in r.match(".github/workflows/*"):
        for d in docs_yaml(r.text(f)):
            on = d.get("on") or d.get(True) or {}  # YAML 1.1 reads the key "on" as true
            push = (on.get("push") or {}) if isinstance(on, dict) else {}
            i = m.node(
                "Pipeline",
                d.get("name", f),
                [(f, r.line(f, r"^name:"))],
                tool="GitHub Actions",
                jobs=sorted(d.get("jobs", {})),
                branches=push.get("branches", []),
            )
            m.edge(app, "contains", i, [(f, r.line(f, r"^jobs:"))])
    if live:
        m.risk(
            "auto-deploy",
            "Every merge goes live by itself",
            "Delivery",
            "medium",
            "Argo CD follows the main branch and applies changes automatically. Nothing in the repo makes it wait "
            "for tests or an approval.",
            "Deploy a tagged release, or require passing checks and a second reviewer before merge.",
            live,
        )
    for n, target, f, ln, *more in paths:
        i = m.node("DeploymentPath", n, [(f, ln)], target=target, **(more[0] if more else {}))
        m.edge(i, "deploys", app, [(f, ln)])
    kinds = {x[1] for x in paths}
    if len(kinds) > 1:
        m.risk(
            "two-hosting-models",
            "The app has two competing hosting designs",
            "Architecture",
            "medium",
            f"The repo defines hosting on {' and '.join(sorted(kinds)).lower()}. Each one has to be patched, "
            f"secured and understood.",
            "Choose the supported one and retire the other.",
            [next((x[2], x[3]) for x in paths if x[1] == k) for k in sorted(kinds)],
        )
    for f in r.match("Dockerfile"):
        for i, row in enumerate(r.text(f).splitlines(), 1):
            g = re.match(r"FROM\s+(\S+)(?:\s+AS\s+(\S+))?", row, re.I)
            if g:
                n = m.node(
                    "ContainerImage",
                    g.group(1),
                    [(f, i)],
                    stage=g.group(2) or "runtime",
                    pinned="@sha256:" in g.group(1),
                )
                m.edge(app, "depends_on", n, [(f, i)])


def merge(a, b):
    """Helm's rule: nested maps merge, anything else is replaced."""
    out = dict(a)
    for k, v in b.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def runtime_data(r, m, app):
    """Follow deploy tool -> chart values -> active profile -> database URL."""
    urls, attrs = {}, m.ids[app]["attrs"]
    for f in r.match("application*.yml", "application*.yaml"):
        if "/test/" in f:
            continue
        # Maven tokens such as @project.version@ are not valid YAML
        for d in docs_yaml(re.sub(r"@[\w.]+@", "x", r.text(f))):
            prof = (((d.get("spring") or {}).get("config") or {}).get("activate") or {}).get("on-profile")
            url = (d.get("spring.datasource") or {}).get("url")
            if prof and url:
                ln = r.line(f, re.escape(url))
                urls[prof] = (url, f, ln)
                s = m.node("DataStore", f"{url.split(':')[1]} ({prof} profile)", [(f, ln)], in_memory=":mem:" in url)
                m.edge(app, "stores_in", s, [(f, ln)])
            ddl = ((d.get("spring.jpa") or {}).get("hibernate") or {}).get("ddl-auto") or (
                d.get("spring.jpa") or {}
            ).get("hibernate.ddl-auto")
            if ddl:
                attrs["schema_changes_by_app"] = ddl
            if isinstance(d.get("server"), dict):
                attrs["port"] = d["server"].get("port")
                attrs["base_path"] = str((d["server"].get("servlet") or {}).get("context-path", "")).replace(
                    "${project.name}", m.d["app"]
                )
            if isinstance(d.get("project"), dict):
                attrs["maintainer"] = d["project"].get("maintainer")
            shown = (
                (((d.get("management") or {}).get("endpoints") or {}).get("web") or {})
                .get("exposure", {})
                .get("include")
            )
            for x in str(shown or "").split(","):
                if x.strip():
                    ln = r.line(f, r"^\s+include:")
                    m.edge(
                        app,
                        "exposes",
                        m.node("Endpoint", f"GET /actuator/{x.strip()}", [(f, ln)], state="operational"),
                        [(f, ln)],
                    )
    argo = [
        (f, d["spec"]["source"])
        for f in r.files
        if f.endswith((".yaml", ".yml")) and "argoproj.io" in r.text(f)
        for d in docs_yaml(r.text(f))
        if d.get("kind") == "Application"
    ]
    for f, src in argo:
        helm = src.get("helm") or {}
        vals, seen = {}, []
        for v in helm.get("valueFiles", ["values.yaml"]):
            vf = str(Path(src["path"]) / v)
            for d in docs_yaml(r.text(vf)) if vf in r.files else []:
                vals.update(d)
                seen.append(vf)
        if not seen:
            continue
        inline = next(iter(docs_yaml(helm.get("values") or "")), {})
        for over in (inline, helm.get("valuesObject") or {}):
            vals = merge(vals, over)
        for x in helm.get("parameters") or []:
            over = x.get("value")
            for k in reversed(str(x.get("name")).split(".")):
                over = {k: over}
            vals = merge(vals, over)
        profs = str((vals.get("env") or {}).get("spring_profiles_active", "")).split(",")
        mem = [urls[p] for p in profs if p in urls and ":mem:" in urls[p][0]]
        reps = int(vals.get("replicaCount") or 1)
        if mem:
            extra = (
                f" With {reps} replicas, each holds different data and callers get inconsistent answers."
                if reps > 1
                else ""
            )
            m.risk(
                "in-memory-production",
                "The automated deployment would lose all data on restart",
                "Resilience",
                "critical",
                f"Argo CD deploys the chart with its default values, which select the in-memory database.{extra}",
                "Point the Argo CD values at a managed database before anyone relies on this deployment.",
                [
                    (f, r.line(f, r"valueFiles:")),
                    (seen[0], r.line(seen[0], r"spring_profiles_active")),
                    (seen[0], r.line(seen[0], r"^replicaCount")),
                    (mem[0][1], mem[0][2]),
                ],
            )
        img = vals.get("image") or {}
        if img.get("repository") and "/" not in img["repository"]:
            m.risk(
                "image-not-pullable",
                "The automated deployment names an image with no registry",
                "Delivery",
                "high",
                f"The chart default is `{img['repository']}:{img.get('tag')}`. Without a registry it resolves to "
                f"Docker Hub's official library, not to this app's image.",
                "Set the full registry path and pin the image digest.",
                [(seen[0], r.line(seen[0], r"^\s+repository:")), (f, r.line(f, r"valueFiles:"))],
            )


def dependencies(r, m, app):
    if "pom.xml" in r.files:
        # Blank comments out but keep their line breaks, so line numbers stay right
        t = re.sub(r"<!--.*?-->", lambda c: "\n" * c.group(0).count("\n"), r.text("pom.xml"), flags=re.S)
        top = re.sub(r"<(parent|dependencies|build|profiles)>.*?</\1>", "", t, flags=re.S)

        def get(k):
            return (re.search(rf"<{k}>([^<]+)", top) or [None, None])[1]

        pack = get("packaging") or "jar"
        prop = pack[2:-1] if pack.startswith("${") else None
        pack = get(prop) if prop else pack
        for f in r.match("Dockerfile") if prop else []:
            over = re.search(rf"-D{re.escape(prop)}=(\w+)", r.text(f))
            if over:
                m.ids[app]["attrs"]["container_packaging"] = over.group(1)
                if over.group(1) != pack:
                    m.risk(
                        "packaging-differs",
                        "The container ships a different build from the default one",
                        "Delivery",
                        "low",
                        f"The build file makes a {pack} and the container build makes a {over.group(1)}, so a "
                        f"plain build tests something that is not shipped.",
                        "Use one packaging type everywhere.",
                        [(f, r.line(f, rf"-D{re.escape(prop)}=")), ("pom.xml", r.line("pom.xml", rf"<{prop}>"))],
                    )
        m.ids[app]["attrs"].update(group=get("groupId"), version=get("version"), packaging=pack)
        for c in (x for x in m.kind("DeploymentPath") if x["name"] == "Helm chart"):
            av = c["attrs"].get("app_version")
            if av and get("version") and str(av) != get("version"):
                e = c["evidence"][0]["path"]
                m.risk(
                    "version-mismatch",
                    "The release version is not the app version",
                    "Delivery",
                    "low",
                    f"The chart says it ships {av}; the build file says {get('version')}. In an incident nobody "
                    f"can tell which code is running.",
                    "Set both from one place when releasing.",
                    [
                        (e, r.line(e, "^appVersion")),
                        ("pom.xml", r.line("pom.xml", rf"<version>{re.escape(get('version'))}")),
                    ],
                )
        for g in re.finditer(r"<(parent|dependency)>(.*?)</\1>", t, re.S):
            b = g.group(2)
            art = re.search(r"<artifactId>([^<]+)", b)
            if not art:
                continue
            art = art.group(1)
            ver = re.search(r"<version>([^<]+)", b)
            ln = t[: g.start()].count("\n") + 1 + b[: b.index("<artifactId>")].count("\n")
            scope = re.search(r"<scope>([^<]+)", b)
            i = m.node(
                "Dependency",
                art,
                [("pom.xml", ln)],
                version=ver.group(1) if ver else "managed",
                scope=scope.group(1) if scope else "compile",
            )
            m.edge(app, "depends_on", i, [("pom.xml", ln)])


def truth(r, m, external):
    """Compare what the docs say with what the committed code says."""
    docs = [
        (f, r.text(f))
        for f in r.files
        if f.endswith(".md") and not NOT_PRODUCT.match(f) and f not in ("AGENTS.md", "CHANGELOG.md")
    ]
    for p in external:
        full = (FACTORY / p).resolve()
        if not full.is_relative_to(FACTORY) or full.suffix != ".md":
            raise SystemExit(f"--docs takes a Markdown file inside {FACTORY}: {p}")
        docs.append((f"@factory/{full.relative_to(FACTORY)}", full.read_text()))
    docs += [(f, r.text(f)) for f in r.match("Chart.yaml")]
    body = {f: r.text(f) for f in r.files if not f.endswith((".md", ".log", ".lock")) and not NOT_PRODUCT.match(f)}
    real = {}
    deps = {n["name"]: n for n in m.kind("Dependency")}
    if "spring-boot-starter-parent" in deps:
        real["Spring Boot"] = (
            deps["spring-boot-starter-parent"]["attrs"]["version"],
            deps["spring-boot-starter-parent"]["evidence"][0],
        )
    jv = r.line("pom.xml", r"<java.version>") if "pom.xml" in r.files else None
    if jv:
        real["Java"] = (
            re.search(r"<java.version>([^<]+)", r.text("pom.xml")).group(1),
            {"path": "pom.xml", "line": jv},
        )
    drift, numbers, admits = [], [], []
    proof = {k: next((f for f, t in body.items() if re.search(p, t, re.I)), None) for k, p in TECH.items()}
    for f, t in docs:
        if f.endswith(".md") and t.strip():
            m.node("Document", f, [(f, 1)])
        seen = set()
        for i, row in enumerate(t.splitlines(), 1):
            for name, (ver, ev) in real.items():
                for v in re.findall(rf"{name}\s+v?(\d+(?:\.\d+)*)", row):
                    if not (ver + ".").startswith(v + ".") and (name, v) not in seen:
                        seen.add((name, v))
                        drift.append(
                            dict(path=f, line=i, claim=f"{name} {v}", reality=f"{name} {ver}", proof=ev, wrong=True)
                        )
            for name in TECH:
                if (
                    proof[name] is None
                    and name not in seen
                    and re.search(rf"\b{re.escape(name)}", row, re.I if name.islower() else 0)
                ):
                    seen.add(name)
                    drift.append(
                        dict(
                            path=f,
                            line=i,
                            claim=name,
                            reality="nothing in this repo supports it",
                            proof=None,
                            wrong=False,
                        )
                    )
            a = ADMIT.search(row)
            if a and f.endswith(".md"):
                admits.append(dict(path=f, line=i, claim=a.group(0).strip()))
            g = re.search(r"\b\d{2,3}(?:\.\d+)?%[^|.]*", row)
            if g and not re.search(r"threshold|utili[sz]ation|coverage", row, re.I):
                numbers.append(dict(path=f, line=i, claim=g.group(0).strip()[:90]))
    return drift, numbers, admits


def history(r, m, product):
    rows = [
        x.split("\x1f")
        for x in r.git("log", "--no-merges", "--use-mailmap", "--format=%H%x1f%as%x1f%aN%x1f%aE%x1f%s").splitlines()
    ]

    def bot(x):
        return "[bot]" in x[2] or "[bot]" in x[3]

    human = [x for x in rows if not bot(x)]
    m.metric("commits_human", len(human), "commits", "git log --no-merges, bot authors removed")
    m.metric("commits_bot", len(rows) - len(human), "commits", "git log --no-merges, bot authors only")
    m.metric("active_days", len({x[1] for x in human}), "days", "distinct dates with a human commit; not hours worked")
    m.metric("first_commit", min(x[1] for x in rows), "date", "git log")
    m.metric("last_commit", max(x[1] for x in rows), "date", "git log")
    years = collections.Counter(x[1][:4] for x in human)
    m.metric("commits_by_year", dict(sorted(years.items())), "commits", "human commits by year")
    intent = collections.Counter()
    for x in human:
        g = re.match(r"(\w+)(\([^)]*\))?!?:", x[4])
        t = g.group(1).lower() if g else ""
        intent[
            "New capability"
            if t == "feat"
            else "Repair"
            if t == "fix"
            else "Upkeep"
            if t in ("chore", "ci", "build", "refactor", "test", "style", "perf")
            else "Documentation"
            if t == "docs"
            else "Unlabelled"
        ] += 1
    m.metric("work_mix", dict(intent.most_common()), "commits", "human commits by conventional-commit prefix")
    changed = collections.defaultdict(set)
    cur = None
    for row in r.git("log", "--no-merges", "--format=@%H", "--name-only").splitlines():
        if row.startswith("@"):
            cur = row[1:]
        elif row in product:
            changed[row].add(cur)
    humans = {x[0] for x in human}
    hot = []
    for f, cs in changed.items():
        n = len(cs & humans)
        loc = r.text(f).count("\n")
        if n >= 3 and loc:
            hot.append(dict(path=f, changes=n, lines=loc, score=n * loc))
    pairs = collections.Counter()
    by = collections.defaultdict(list)
    for f, cs in changed.items():
        for c in cs & humans:
            by[c].append(f)
    for fs in by.values():
        # A commit touching many files is a sweep and says nothing about coupling
        if 2 <= len(fs) <= 12:
            pairs.update(itertools.combinations(sorted(fs), 2))
    couple = [
        dict(a=a, b=b, together=n, share=round(n / min(len(changed[a] & humans), len(changed[b] & humans)), 2))
        for (a, b), n in pairs.items()
        if n >= 3
    ]
    return sorted(hot, key=lambda h: (-h["score"], h["path"]))[:10], sorted(
        (c for c in couple if c["share"] >= 0.5), key=lambda c: (-c["together"], -c["share"], c["a"], c["b"])
    )[:8]


def ownership(r, m):
    f = next((x for x in r.files if x.endswith("CODEOWNERS")), None)
    rules = [x for x in r.text(f).splitlines() if not x.startswith("#")] if f else []
    owners = sorted(set(re.findall(r"@[\w/-]+", "\n".join(rules))))
    m.metric("code_owners", owners, "people or teams", "CODEOWNERS" if f else "no CODEOWNERS file")
    if len(owners) == 1:
        m.risk(
            "single-owner",
            "One person owns everything",
            "People",
            "high",
            "Every path has the same single owner, so review, recovery and knowledge all depend on one person's "
            "availability.",
            "Name a second owner for infrastructure and for the application.",
            [(f, r.line(f, r"^\*"))],
        )


def scan_risks(r, m, scan):
    if not scan:
        return
    if scan["commit"] != m.d["commit"]:
        raise SystemExit("scan results are for a different commit; run scan.py again")
    groups = collections.defaultdict(list)
    for x in scan["findings"]:
        groups["iac" if x["tool"] == "checkov" else x["tool"]].append(x)
    if groups["iac"]:
        net = [x for x in groups["iac"] if re.search(r"0\.0\.0\.0|public IP|TLS|SSL", x["title"])]
        rest = [x for x in groups["iac"] if x not in net]
        for rid, title, sev, xs, why, act in (
            (
                "network-exposure",
                "Cloud network rules are open or unencrypted",
                "high",
                net,
                "The code allows traffic from or to anywhere, public addresses, or listeners without TLS.",
                "Close these before the Terraform path is used, or delete that path.",
            ),
            (
                "cloud-hygiene",
                "Cloud settings miss good practice",
                "low",
                rest,
                "Logging, encryption and metadata settings fall short of the scanner's baseline.",
                "Fix them with normal maintenance.",
            ),
        ):
            if xs:
                m.risk(
                    rid,
                    f"{title} ({len(xs)} checks failed)",
                    "Security",
                    sev,
                    why,
                    act,
                    list(dict.fromkeys((x["path"], x["line"]) for x in xs))[:8],
                )
    for tool, title in (
        ("gitleaks", "Possible secrets in committed files"),
        ("osv", "Direct dependencies with known vulnerabilities"),
    ):
        if groups[tool]:
            m.risk(
                tool,
                f"{title} ({len(groups[tool])})",
                "Security",
                "high",
                "Reported by " + tool + ".",
                "Review each one.",
                [(x["path"], x["line"]) for x in groups[tool]][:8],
            )
    # Scanners skip weak-looking passwords; a literal in a committed tfvars file is still a credential habit to stop
    for f in r.match("*.tfvars"):
        ln = r.line(f, r'^\s*\w*(password|secret|token)\w*\s*=\s*"[^"]+"', re.I)
        if ln:
            m.risk(
                "password-in-config",
                "A database password is written in a committed file",
                "Security",
                "medium",
                "It may be only a test value, but the repo cannot show that it is unused elsewhere.",
                "Remove it, confirm it was never used for a real system, and supply it from a secret store.",
                [(f, ln)],
            )


def build(path, app_name, scan=None, external=()):
    r = Repo(path)
    m = Model(app_name, r.commit)
    readme = next((f for f in r.files if f.lower() == "readme.md"), None)
    desc = ("pom.xml", r.line("pom.xml", "<description>") or 1) if "pom.xml" in r.files else (readme or r.files[0], 1)
    about = re.search(r"<description>([^<]+)", r.text("pom.xml")) if "pom.xml" in r.files else None
    app = m.node("Application", app_name, [desc], "declared", purpose=about.group(1).strip() if about else None)
    java(r, m, app)
    terraform(r, m, app)
    platform(r, m, app)
    runtime_data(r, m, app)
    dependencies(r, m, app)
    ownership(r, m)
    scan_risks(r, m, scan)
    drift, numbers, admits = truth(r, m, external)
    if admits:
        m.risk(
            "never-run",
            "Its own documents say parts have never been run for real",
            "Delivery",
            "high",
            " ".join(a["claim"] for a in admits[:3]),
            "Install it on a test cluster and record the result before planning around it.",
            [(a["path"], a["line"]) for a in admits],
            "declared",
        )
    wrong, loose = [x for x in drift if x["wrong"]], [x for x in drift if not x["wrong"]]
    if drift:
        m.risk(
            "docs-drift",
            f"Documents make {len(drift)} claims this repo does not support",
            "Decision quality",
            "high",
            f"{len(wrong)} state a wrong version. {len(loose)} name technology found nowhere in this repo; it may "
            f"live in another one.",
            "Correct the documents, or build what they describe.",
            [(d["path"], d["line"]) for d in drift][:10],
        )
    product = [f for f in r.files if not NOT_PRODUCT.match(f) and f.endswith(CODE + (".yaml", ".yml", ".xml"))]
    hot, couple = history(r, m, product)
    loc = collections.Counter()
    for f in product:
        loc[Path(f).suffix.lstrip(".")] += r.text(f).count("\n")
    m.metric("lines", dict(loc.most_common()), "lines", "committed product files, agent and planning folders excluded")
    m.metric(
        "repo_bytes",
        sum(
            len(r.text(f).encode())
            for f in r.files
            if Path(f).suffix in CODE + (".md", ".yaml", ".yml", ".xml", ".json")
        ),
        "bytes",
        "committed text files",
    )
    tests = [f for f in r.files if re.search(r"(^|/)tests?/|_test\.", f) and f.endswith(CODE)]
    m.metric("test_files", len(tests), "files", "files under test folders or named *_test")
    return r, m, dict(drift=drift, numbers=numbers, admits=admits, hot=hot, couple=couple)
