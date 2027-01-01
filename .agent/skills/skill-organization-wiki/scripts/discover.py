#!/usr/bin/env python3
"""Find the ways a Spring app can be deployed, and write them as a deployments file for deploy.py.

  discover.py APP_REPO [PLATFORM_REPO ...]

Looks for Helm charts, Crossplane claims and releases, and Kustomize overlays. What it cannot place is listed under
`check_by_hand`, never guessed. Paths are relative to the folder you run this in.
"""

import re
import sys
from pathlib import Path

import yaml

SKIP = {".git", ".terraform", "node_modules", "target", "build", "graphify-out"}


def files(root, *patterns):
    found = {p for pattern in patterns for p in root.rglob(pattern) if p.is_file()}
    return sorted(p for p in found if not SKIP & set(p.relative_to(root).parts))


def documents(path):
    """The YAML documents in a file. Chart templates are not YAML until they are rendered, so they give none."""
    try:
        return [d for d in yaml.safe_load_all(path.read_text()) if isinstance(d, dict)]
    except (yaml.YAMLError, UnicodeDecodeError):
        return []


def helm(root, repo, releases):
    for chart in files(root / repo, "Chart.yaml"):
        folder = chart.parent
        values = {"chart defaults": []}
        for extra in sorted(folder.glob("values?*.yaml")):
            values[extra.stem.removeprefix("values").strip("-_.")] = [str(extra.relative_to(root / repo))]
        route = {"name": "Helm", "kind": "helm", "repo": repo, "chart": str(folder.relative_to(root / repo))}
        yield {**route, "values": values, **({"releases": releases} if releases else {})}


def crossplane(root, repo, chart):
    """(route or None, [release files])"""
    kinds = {"definition": [], "compositions": [], "releases": []}
    parsed = [(p, d) for p in files(root / repo, "*.yaml", "*.yml") for d in documents(p)]
    names = set()
    for path, doc in parsed:
        kind, file = doc.get("kind"), str(path.relative_to(root / repo))
        if kind == "CompositeResourceDefinition":
            kinds["definition"].append(file)
            names.add(((doc.get("spec") or {}).get("claimNames") or {}).get("kind"))
        elif kind == "Composition":
            kinds["compositions"].append(file)
        elif kind == "Release" and str(doc.get("apiVersion", "")).startswith("helm.crossplane.io"):
            kinds["releases"].append(file)
    claims = [str(p.relative_to(root / repo)) for p, d in parsed if d.get("kind") in names - {None}]
    if not (len(kinds["definition"]) == 1 and kinds["compositions"] and claims and chart):
        return None, kinds["releases"]
    route = {"name": "Crossplane", "kind": "crossplane", "repo": repo, "claims": claims,
             "compositions": kinds["compositions"], "definition": kinds["definition"][0], "chart": chart}
    return route, kinds["releases"]


def listed(path, key):
    return [x for d in documents(path) for x in d.get(key) or [] if isinstance(x, str)]


def mentions(folder, app):
    return any(d.get("kind") == "Deployment" and (d.get("metadata") or {}).get("name") == app
               for p in files(folder, "*.yaml") for d in documents(p))


def kustomize(root, repo, app):
    """Each folder laid out as base/, overlays/ and perhaps components/ and clouds/. Yields (route, [questions])."""
    for overlays in sorted({p.parents[1] for p in files(root / repo, "kustomization.yaml")
                            if p.parents[1].name == "overlays"}):
        apps, questions = overlays.parent, []
        if not mentions(apps, app):
            continue
        name = str(apps.relative_to(root / repo))
        plain = {p.name: f"overlays/{p.name}" for p in sorted(overlays.iterdir())
                 if (p / "kustomization.yaml").exists()}
        route = {"name": "Kustomize", "kind": "kustomize", "repo": repo, "apps": name}
        parts = apps / "components"
        pieces = {str(p.parent.relative_to(parts)) for p in files(parts, "kustomization.yaml")}
        clouds = [p.name for p in sorted((apps / "clouds").glob("*")) if p.name in plain]
        choices = chosen_in_terraform(root / repo, pieces, clouds)
        if len(choices) == 1:  # the example overlays are replaced by what each environment's tfvars choose
            [(variable, pattern)] = choices
            example = listed(overlays / clouds[0] / "kustomization.yaml", "resources")
            bases = {Path(r).relative_to("../..") for r in example if r.startswith("../../")}
            if len(bases) == 1:
                route |= {"base": str(bases.pop()), "choices": pattern, "variable": variable, "clouds": clouds}
                plain = {k: v for k, v in plain.items() if k not in clouds}
        elif choices:
            questions.append(f"{repo}: several tfvars lists name the components under {name}: {sorted(choices)}")
        if plain:
            route["overlays"] = plain
        if "choices" not in route and clouds:
            questions.append(f"{repo}/{name}: are overlays {', '.join(clouds)} really deployed, or only examples?")
        yield route, questions


def chosen_in_terraform(repo, pieces, clouds):
    """{(variable, file pattern)} for tfvars lists that hold only component names."""
    found = set()
    for path in files(repo, "*.tfvars") if pieces and clouds else []:
        for m in re.finditer(r"^[ \t]*(\w+)\s*=\s*\[([^\]]*)\]", path.read_text(), re.M):
            names = re.findall(r'"([^"]*)"', re.sub(r"#.*", "", m[2]))
            parts = list(path.relative_to(repo).parts)
            cloud = next((i for i, p in enumerate(parts) if p in clouds), None)
            if names and set(names) <= pieces and cloud is not None:
                found.add((m[1], "/".join([*parts[:cloud], "{cloud}", *parts[cloud + 1 : -1], "*.tfvars"])))
    return found


def discover(root, app_repo, platform_repos=()):
    sources = sorted({p.parents[3] for p in files(root / app_repo, "application*.yml", "application*.yaml",
                                                  "application*.properties")
                      if p.parts[-4:-1] == ("src", "main", "resources")})
    if len(sources) != 1:
        raise SystemExit(f"stopped: expected one Spring app in {app_repo}, found {len(sources)}")
    app, routes, questions = Path(app_repo).name, [], []
    charts = [str(c.parent.relative_to(root / app_repo)) for c in files(root / app_repo, "Chart.yaml")]
    route, releases = crossplane(root, app_repo, charts[0] if len(charts) == 1 else None)
    routes += [route] if route else []
    routes += helm(root, app_repo, releases if len(charts) == 1 else [])
    if len(charts) > 1 and (releases or route is None):
        questions.append(f"{app_repo}: {len(charts)} charts, so Crossplane files were not matched to one")
    for repo in (app_repo, *platform_repos):
        before = len(routes)
        for route, asked in kustomize(root, repo, app):
            routes.append(route)
            questions += asked
        if repo != app_repo and len(routes) == before:
            questions.append(f"{repo}: no Kustomize overlay that deploys {app} was found")
    spec = {"app": app, "source": str(sources[0].relative_to(root)), "routes": routes}
    return {**spec, **({"check_by_hand": questions} if questions else {})}


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__)
    print(yaml.safe_dump(discover(Path.cwd(), *sys.argv[1:2], sys.argv[2:]), sort_keys=False), end="")


if __name__ == "__main__":
    main()
