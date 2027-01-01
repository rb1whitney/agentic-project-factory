#!/usr/bin/env python3
"""Show what a Java or Kotlin Spring app needs, and what provides it in each environment. Reads files only.

  deploy.py DEPLOYMENTS.yaml OUT_DIR [--ref REPO=REF ...]     each repository is read at HEAD unless told otherwise

What the app needs comes from its build file, application*.yml and annotations. What provides it comes from rendering
every deployment with its own tool (`kubectl kustomize`, `helm template`) and then applying Spring's rules: active
profiles, environment variables over files, ${NAME:default}. Secret values are never read or written: a value that
comes from a Secret is reported as such. Nothing here contacts a cluster or a cloud account.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import snapshot
import yaml

LIBRARIES = [
    (r"org\.postgresql", "database driver", "PostgreSQL"),
    (r"mysql-connector", "database driver", "MySQL"),
    (r"com\.h2database", "database driver", "H2"),
    (r"org\.hsqldb", "database driver", "HSQLDB"),
    (r"kafka", "messaging", "Kafka"),
    (r"data-redis|jedis|lettuce", "cache", "Redis"),
    (r"openfeign", "HTTP client", "Feign"),
]
TARGET = re.compile(r"(^|[.-])(urls?|uri|host|hosts|address|endpoint|bootstrap-servers|brokers)$", re.I)
PLACEHOLDER = re.compile(r"\$\{([^${}:]+)(?::([^${}]*))?\}")
HOST = re.compile(r"^(?:jdbc:)?[a-z][a-z0-9+]*://([^/:;?,]+)", re.I)


class Unsupported(Exception):
    pass


# ---- what the app needs ----------------------------------------------------------------------------------------


def line_of(text, needle):
    at = text.find(needle)
    return text[:at].count("\n") + 1 if at >= 0 else 0


def flatten(value, prefix=""):
    if isinstance(value, dict):
        for k, v in value.items():
            yield from flatten(v, f"{prefix}.{k}" if prefix else str(k))
    elif isinstance(value, list):
        yield prefix, ",".join(str(v) for v in value)
    else:
        yield prefix, "" if value is None else value if isinstance(value, str) else str(value).lower()


def spring_files(src):
    """[(profile expression or None, {property: value}, file, text)], in the order Spring applies them."""
    folder = src / "src/main/resources"
    found = []
    for path in sorted(folder.glob("application*.y*ml")) + sorted(folder.glob("application*.properties")):
        named = re.match(r"application-([\w-]+)\.", path.name)
        text, file = path.read_text(), str(path.relative_to(src))
        if path.suffix == ".properties":
            pairs = (s.split("=", 1) for s in text.splitlines() if "=" in s and not s.lstrip().startswith("#"))
            docs = [{k.strip(): v.strip() for k, v in pairs}]
        else:
            # @project.version@ is filled in by Maven and is not YAML until then
            quoted = re.sub(r"(?<=: )@([\w.]+)@", r"'@\1@'", text)
            docs = [dict(flatten(d)) for d in yaml.safe_load_all(quoted) if d]
        for doc in docs:
            found.append((named[1] if named else doc.get("spring.config.activate.on-profile"), doc, file, text))
    return sorted(found, key=lambda f: bool(re.match(r".*application-", f[2])))  # profile files win over shared ones


def libraries(src):
    found = []
    for name in ("pom.xml", "build.gradle.kts", "build.gradle"):
        path = src / name
        if not path.exists():
            continue
        text = path.read_text()
        spans = re.finditer(r"<dependency>.*?</dependency>", text, re.S) if name == "pom.xml" else re.finditer(
            r"^[ \t]*(?:implementation|api|runtimeOnly|compileOnly)\b.*$", text, re.M)
        for m in spans:
            line = text[: m.start()].count("\n") + 1
            for pattern, kind, label in LIBRARIES:
                if re.search(pattern, m[0]):
                    found.append({"kind": kind, "name": label, "where": f"{name}:{line}"})
    return found


def annotations(src):
    """Calls and topics named in Java and Kotlin annotations. Values may still hold ${...}."""
    found = []
    for path in sorted(p for ext in ("java", "kt") for p in (src / "src/main").rglob(f"*.{ext}")):
        text, file = path.read_text(), str(path.relative_to(src))
        text = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)
        text = re.sub(r"(?m)^\s*//.*$", "", text).replace("\\$", "$")  # Kotlin writes \${...} in strings
        for m in re.finditer(r"@(FeignClient|KafkaListener)\s*\(((?:[^()\"]|\"[^\"]*\")*)\)", text):
            line, body = text[: m.start()].count("\n") + 1, m[2]
            if m[1] == "FeignClient":
                url = re.search(r"\burl\s*=\s*\"([^\"]+)\"", body)
                name = re.search(r"\b(?:name|value)\s*=\s*\"([^\"]+)\"", body) or re.match(r"\s*\"([^\"]+)\"", body)
                value = url[1] if url else f"http://{name[1]}" if name else None
                if value:
                    found.append({"kind": "calls", "value": value, "where": f"{file}:{line}"})
            else:
                topics = re.search(r"\btopics\s*=\s*[\[{]?((?:\s*\"[^\"]*\"\s*,?)+)", body)
                for topic in re.findall(r"\"([^\"]+)\"", topics[1] if topics else ""):
                    found.append({"kind": "reads topic", "value": topic, "where": f"{file}:{line}"})
    return found


# ---- Spring's rules --------------------------------------------------------------------------------------------


def env_name(prop):
    return re.sub(r"[^A-Z0-9]", "_", prop.replace("-", "").upper())


class Config:
    """The settings one deployment ends up with. env maps NAME -> value, or None when a Secret provides it."""

    def __init__(self, files, env):
        self.env, self.props, self.where, self.problems = env, {}, {}, []
        base = [f for f in files if f[0] is None]
        for _, doc, file, text in base:
            self.add(doc, file, text)
        asked = self.get("spring.profiles.active") or ""
        self.profiles = [p.strip() for p in asked.split(",") if p.strip()] or ["default"]
        for profile, doc, file, text in files:
            if profile is not None and self.active(str(profile)):
                self.add(doc, file, text)

    def active(self, expression):
        if re.search(r"[&|()]", expression):
            self.problems.append(f"profile rule not understood: {expression}")
            return False
        names = [n.strip() for n in expression.split(",")]
        return any((n[1:].strip() not in self.profiles) if n.startswith("!") else n in self.profiles for n in names)

    def add(self, doc, file, text):
        for k, v in doc.items():
            self.props[k], self.where[k] = v, f"{file}:{line_of(text, v)}" if v else file

    def get(self, prop, depth=0):
        """The final value, or None if it is not set or only a Secret knows it."""
        for name in (prop, env_name(prop)):
            if name in self.env:
                return self.env[name]
        return self.fill(self.props[prop], depth) if prop in self.props else None

    def fill(self, value, depth=0):
        while depth < 10 and (m := PLACEHOLDER.search(value)):
            known = m[1] in self.env or env_name(m[1]) in self.env or m[1] in self.props
            new = self.get(m[1], depth + 1) if known else m[2]
            if new is None:
                new = f"<{m[1]} from a Secret>" if known else f"<{m[1]} not set>"
            value, depth = value[: m.start()] + new + value[m.end():], depth + 1
        return value

    def source(self, prop):
        name = env_name(prop)
        return f"{name} in the deployment" if name in self.env else self.where.get(prop, "")


# ---- rendering -------------------------------------------------------------------------------------------------


def run(*command):
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    if done.returncode:
        raise Unsupported(f"{command[0]} {command[1]} failed: {done.stderr.strip()[:300]}")
    return [d for d in yaml.safe_load_all(done.stdout) if d]


def tfvars_list(text, name):
    m = re.search(rf"^[ \t]*{name}\s*=\s*\[([^\]]*)\]", text, re.M)
    if not m:
        raise Unsupported(f"no {name} list")
    return re.findall(r'"([^"]*)"', re.sub(r"#.*", "", m[1])), text[: m.start(0)].count("\n") + 1


def kustomize(route, root):
    repo = root / route["repo"]
    for env, overlay in route.get("overlays", {}).items():
        path = repo / route["apps"] / overlay
        yield env, run("kubectl", "kustomize", path), f"{route['apps']}/{overlay}/kustomization.yaml", {}
    for cloud in route.get("clouds", []):
        for tfvars in sorted(repo.glob(route["choices"].format(cloud=cloud))):
            names, line = tfvars_list(tfvars.read_text(), route["variable"])
            with tempfile.TemporaryDirectory() as tmp:
                apps = Path(tmp) / "apps"
                shutil.copytree(repo / route["apps"], apps)
                (apps / "overlays/rendered").mkdir()
                example = (apps / f"overlays/{cloud}/deployment.yaml").read_text()
                (apps / "overlays/rendered/deployment.yaml").write_text(example)
                (apps / "overlays/rendered/kustomization.yaml").write_text(yaml.safe_dump({
                    "apiVersion": "kustomize.config.k8s.io/v1beta1", "kind": "Kustomization",
                    "resources": [f"../../{route['base']}", "deployment.yaml"],
                    "components": [*(f"../../components/{n}" for n in names), f"../../clouds/{cloud}"]}))
                docs = run("kubectl", "kustomize", apps / "overlays/rendered")
            yield f"{cloud} {tfvars.stem}", docs, f"{tfvars.relative_to(repo)}:{line}", {}


def chart(path, app, values=(), inline=None):
    with tempfile.NamedTemporaryFile("w", suffix=".yaml") as f:
        yaml.safe_dump(inline or {}, f)
        f.flush()
        return run("helm", "template", app, path, *(x for v in values for x in ("-f", v)), "-f", f.name)


def helm(route, root, app):
    repo = root / route["repo"]
    for env, files in route.get("values", {}).items():
        chosen = (files or [f"{route['chart']}/values.yaml"])[-1]
        yield env, chart(repo / route["chart"], app, [repo / f for f in files]), chosen, {}
    for file in route.get("releases", []):
        release = yaml.safe_load((repo / file).read_text())["spec"]["forProvider"]
        values = release.get("values") or {}
        for item in release.get("set", []):  # these win over values, and may come from a Secret nobody here can read
            ref = next(iter(item.get("valueFrom", {}).values()), {})
            write(values, item["name"], item["value"] if "value" in item else f"<{ref.get('name', 'value')} Secret>")
        yield Path(file).name, chart(repo / route["chart"], app, inline=values), file, {}


def parts(path):
    return [a or b for a, b in re.findall(r"\['([^']+)'\]|([^.\[\]]+)", path)]


def read(obj, path):
    for p in parts(path):
        obj = obj[int(p)] if isinstance(obj, list) else obj.get(p) if isinstance(obj, dict) else None
        if obj is None:
            return None
    return obj


def write(obj, path, value):
    *head, last = parts(path)
    for p in head:
        obj = obj.setdefault(p, {})
    obj[last] = value


def go_format(fmt, values):
    """Go's Sprintf for %s, %v and %d, including what it does with a value the text has no place for."""
    left = list(values)
    text = re.sub(r"%[svd]", lambda _: str(left.pop(0)) if left else "%!s(MISSING)", fmt)
    return text + (f"%!(EXTRA {', '.join(f'string={v}' for v in left)})" if left else "")


def transform(value, steps):
    for t in steps or []:
        if t["type"] == "map":
            if str(value) not in t["map"]:
                raise Unsupported(f"no mapping for {value}")
            value = t["map"][str(value)]
        elif t["type"] == "string" and t["string"].get("type", "Format") == "Format":
            value = go_format(t["string"]["fmt"], [value])
        else:
            raise Unsupported(f"transform {t['type']} not supported")
    return value


def compose(claim, resources):
    """Apply a composition's patches. A value only the cloud knows becomes '<resource.field>'."""
    made = {r["name"]: json.loads(json.dumps(r["base"])) for r in resources}
    for _ in range(4):  # patches feed each other through the claim's status
        for r in resources:
            obj = made[r["name"]]
            for p in r.get("patches", []):
                kind = p.get("type", "FromCompositeFieldPath")
                if kind == "FromCompositeFieldPath":
                    value, target = read(claim, p["fromFieldPath"]), obj
                elif kind == "ToCompositeFieldPath":
                    value, target = read(obj, p["fromFieldPath"]), claim
                    if value is None and p["fromFieldPath"].startswith("status."):
                        value = f"<{r['name']}.{parts(p['fromFieldPath'])[-1]}>"
                elif kind == "CombineFromComposite":
                    got = [read(claim, v["fromFieldPath"]) for v in p["combine"]["variables"]]
                    value = None if None in got else go_format(p["combine"]["string"]["fmt"], got)
                    target = obj
                else:
                    raise Unsupported(f"patch {kind} not supported")
                if value is not None:
                    write(target, p.get("toFieldPath", p.get("fromFieldPath")), transform(value, p.get("transforms")))
    return made


def matching(repo, patterns):
    """Files for one pattern or a list of them."""
    return sorted({p for x in ([patterns] if isinstance(patterns, str) else patterns) for p in repo.glob(x)})


# Names that look right and are not served by any provider, with the one that is
WRONG_GROUPS = {"database.aws.upbound.io": "rds.aws.upbound.io"}


def mistakes(made):
    """Crossplane problems a render does not fail on, but a live installation would."""
    for name, obj in made.items():
        group = obj.get("apiVersion", "").split("/")[0]
        if group in WRONG_GROUPS:
            yield f"{name} uses the API group {group}, which does not exist; {WRONG_GROUPS[group]} does"
        for path, value in flatten(obj):
            if "%!(" in value:
                yield (f"{name}: {path} ends in '{value[value.index('%!('):]}': the Crossplane text has no "
                       "%s for the value it is given, and Go adds it to the end")


def crossplane(route, root, app):
    repo = root / route["repo"]
    compositions = [yaml.safe_load(p.read_text()) for p in matching(repo, route["compositions"])]
    schema = yaml.safe_load((repo / route["definition"]).read_text())["spec"]["versions"][0]["schema"]
    params = read(schema, "openAPIV3Schema.properties.spec.properties.parameters.properties")
    for path in matching(repo, route["claims"]):
        claim = yaml.safe_load(path.read_text())
        given = claim["spec"]["parameters"]
        claim["spec"]["parameters"] = {**{k: v["default"] for k, v in params.items() if "default" in v}, **given}
        want = claim["spec"]["compositionSelector"]["matchLabels"]
        [comp] = [c for c in compositions if want.items() <= c["metadata"].get("labels", {}).items()]
        resources = [r for s in comp["spec"]["pipeline"] for r in s.get("input", {}).get("resources", [])]
        made = compose(claim, resources)
        docs = []
        for obj in made.values():
            if obj["kind"] == "Release":
                docs += chart(repo / route["chart"], app, inline=obj["spec"]["forProvider"].get("values"))
            elif obj["kind"] == "Object":
                docs.append(obj["spec"]["forProvider"]["manifest"])
        yield path.stem.removeprefix("claim-"), docs, str(path.relative_to(repo)), made


# ---- joining the two -------------------------------------------------------------------------------------------


def settings(docs, app):
    """The app container's environment. Secret-backed names map to None; unreadable Secrets are listed."""
    for d in docs:
        if d["kind"] not in ("Deployment", "StatefulSet", "Rollout"):
            continue
        for c in d["spec"]["template"]["spec"]["containers"]:
            if app not in (c["name"], d["metadata"]["name"]):
                continue
            env, unknown = {}, []
            maps = {m["metadata"]["name"]: m.get("data", {}) for m in docs if m["kind"] == "ConfigMap"}
            keys = {}
            for e in (e for e in docs if e["kind"] == "ExternalSecret"):
                name = e["spec"].get("target", {}).get("name", e["metadata"]["name"])
                if "dataFrom" not in e["spec"]:
                    keys[name] = [x["secretKey"] for x in e["spec"].get("data", [])]
            for source in c.get("envFrom", []):
                name = next(iter(source.values()))["name"]
                if name in (maps if "configMapRef" in source else keys):
                    env.update(maps[name] if "configMapRef" in source else dict.fromkeys(keys[name]))
                else:
                    unknown.append(name)
            for e in c.get("env", []):
                ref = e.get("valueFrom", {}).get("configMapKeyRef")
                env[e["name"]] = maps.get(ref["name"], {}).get(ref["key"]) if ref else (
                    None if "valueFrom" in e else str(e.get("value", "")))
            return env, unknown
    raise Unsupported(f"no container for {app}")


def clean(url):
    """An address without the parts that can carry a password."""
    return re.sub(r"[?;].*", "", re.sub(r"//[^/@]*@", "//", url))


def provider(url, docs, made):
    """(short answer, kind) for one address."""
    url = clean(url)
    if m := re.match(r"jdbc:(h2|hsqldb):mem", url):
        return f"{m[1].upper()}, in memory", "memory"
    m = HOST.match(url if "//" in url else f"x://{url}")
    host = m[1] if m else url
    if m := re.match(r"<([\w-]+)\.\w+>", host):
        obj = made.get(m[1], {})
        spec = obj.get("spec", {}).get("forProvider", {})
        clouds = {".aws.": "AWS RDS", ".gcp.": "Google Cloud SQL"}
        cloud = next((name for part, name in clouds.items() if part in obj.get("apiVersion", "")), m[1])
        engine = spec.get("engine") or spec.get("databaseVersion", "").split("_")[0].lower()
        return f"{cloud} ({engine})" if engine else cloud, "managed"
    if missing := re.search(r"<(\S+) not set>", url):
        return f"nothing: {missing[1]} is not set", "broken"
    if "<" in host:
        return f"set by {host.strip('<>')}", "unknown"
    if host in ("localhost", "127.0.0.1"):
        return "localhost: nothing outside the app's own pod", "broken"
    if host.endswith(".rds.amazonaws.com"):
        return "AWS RDS", "managed"
    for d in docs:
        if d["kind"] == "ServiceEntry" and host in [*d["spec"].get("hosts", []), *d["spec"].get("addresses", [])]:
            return f"{d['metadata']['name']}, outside the cluster", "external"
    name = host.split(".")[0]
    if any(d["metadata"]["name"] == name and d["kind"] in ("Service", "StatefulSet", "postgresql") for d in docs):
        return f"{name}, in the cluster", "cluster"
    return f"{host}, not defined in these files", "external"


def resolve(app, src, route, env, docs, chosen, made):
    found, unknown = settings(docs, app)
    config = Config(spring_files(src), found)
    row = {"route": route["name"], "environment": env, "chosen_by": chosen, "profiles": config.profiles, "uses": [],
           "warnings": [*config.problems, *mistakes(made)]}
    extra = {p for n in found for p in ("spring.datasource.url",) if env_name(p) == n}
    for prop in sorted({p for p in config.props if TARGET.search(p)} | extra):
        value = config.get(prop)
        secret = value is None
        name, kind = ("set by a Secret", "unknown") if secret else provider(value, docs, made)
        address = None if secret else clean(value)
        where = config.source(prop)
        row["uses"].append({"setting": prop, "address": address, "provider": name, "kind": kind, "where": where})
        if kind == "broken":
            row["warnings"].append(f"{prop} needs {name.split()[1]}, which is not set, so the app would not start"
                                   if name.startswith("nothing") else
                                   f"{prop} points at localhost because no host is set")
    for a in annotations(src):
        value = config.fill(a["value"])
        name, kind = provider(value, docs, made) if a["kind"] == "calls" else (value, "topic")
        use = {"setting": a["kind"], "address": clean(value), "provider": name, "kind": kind, "where": a["where"]}
        row["uses"].append(use)
    host, url = found.get("DATABASE_HOST"), config.get("spring.datasource.url")
    actual = HOST.match(clean(url)) if url else None
    if host and url and (not actual or actual[1] != host):
        row["warnings"].append(f"DATABASE_HOST is set to {host}, but the active profiles do not use it")
    if unknown:
        row["warnings"].append(f"Secret contents not visible, and could override a setting: {', '.join(unknown)}")
    return row


def read_all(spec, root):
    src, app, rows = root / spec["source"], spec["app"], []
    for route in spec["routes"]:
        render = {"kustomize": lambda r: kustomize(r, root), "helm": lambda r: helm(r, root, app),
                  "crossplane": lambda r: crossplane(r, root, app)}[route["kind"]]
        for env, docs, chosen, made in render(route):
            rows.append(resolve(app, src, route, env, docs, chosen, made))
    return {"app": app, "libraries": libraries(src), "annotations": annotations(src), "deployments": rows}


def repos(spec):
    """Every repository the spec reads. The source may be a folder inside one of them, or a repository of its own."""
    found = {r["repo"] for r in spec["routes"]}
    inside = any(spec["source"] == r or spec["source"].startswith(r + "/") for r in found)
    return found if inside else found | {spec["source"]}


def read_commits(spec, root, refs=None):
    """read_all, but from commits. Loose edits in a working copy never reach a report."""
    refs = refs or {}
    with snapshot.many(root, {r: refs.get(r, "HEAD") for r in sorted(repos(spec))}) as (copy, commits):
        owner = max((r for r in commits if (spec["source"] + "/").startswith(r + "/")), key=len)
        return {**read_all(spec, copy), "commits": commits, "source_repo": owner}


def database(row):
    return next((u for u in row["uses"] if u["setting"] == "spring.datasource.url"), None)


def page(data):
    rows = data["deployments"]
    out = [f"# {data['app']}: what it connects to in each environment", "",
           "Worked out from files by `deploy.py`, with no AI. It shows what each deployment **would** use. It does "
           "not know which ones are running.", "",
           "Read from " + ", ".join(f"`{r}` at `{c[:10]}`" for r, c in data["commits"].items()) + ".", "",
           "## Database", "",
           "| Route | Environment | Spring profiles | Database | Chosen by |", "|---|---|---|---|---|"]
    for r in rows:
        d = database(r)
        out.append(f"| {r['route']} | {r['environment']} | {', '.join(r['profiles'])} | "
                   f"{'**' + d['provider'] + '**' if d else 'none configured'} | `{r['chosen_by']}` |")
    memory = [f"{r['route']} {r['environment']}" for r in rows if (d := database(r)) and d["kind"] == "memory"]
    if memory:
        out += ["", f"**Data is lost on every restart in:** {', '.join(memory)}."]
    if len({d["provider"] for r in rows if (d := database(r))}) > 1:
        out += ["", "**The database differs between environments**, so a change that works in one may fail in another."]
    other = [(r, u) for r in rows for u in r["uses"] if u["setting"] != "spring.datasource.url"]
    if other:
        out += ["", "## Everything else it connects to", "", "| Route | Environment | Setting | Goes to | Evidence |",
                "|---|---|---|---|---|"]
        for r, u in other:
            out.append(f"| {r['route']} | {r['environment']} | {u['setting']} | {u['provider']} | `{u['where']}` |")
    warnings = [f"- **{r['route']}, {r['environment']}:** {w}" for r in rows for w in r["warnings"]]
    out += ["", "## Worth checking", "", *(warnings or ["Nothing found."]), "", "## What the build includes", "",
            "These show what the app *can* use, not what it does use.", ""]
    out += [f"- {x['name']} ({x['kind']}): `{x['where']}`" for x in data["libraries"]]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("deployments", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--ref", action="append", default=[], help="REPO=REF")
    a = ap.parse_args()
    spec, out = yaml.safe_load(a.deployments.read_text()), a.out
    data = read_commits(spec, Path.cwd(), dict(r.split("=", 1) for r in a.ref))
    out.mkdir(parents=True, exist_ok=True)
    (out / "environments.json").write_text(json.dumps(data, indent=1) + "\n")
    (out / "environments.md").write_text(page(data))
    print(f"{len(data['deployments'])} deployments -> {out / 'environments.md'}")


if __name__ == "__main__":
    try:
        main()
    except Unsupported as error:
        sys.exit(f"stopped: {error}")
