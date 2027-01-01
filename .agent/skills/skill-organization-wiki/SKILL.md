---
name: skill-organization-wiki
description: Build and refresh a wiki that explains many applications to someone who did not write them, from committed code only. Shows what each app connects to in every environment (Helm, Kustomize, Crossplane, Compose, Spring, Kotlin and Java), which service calls which, risks and assets, and what a pull request changes about all that. Use when asked to build or refresh the organization wiki, map service dependencies, answer "what uses X", check whether a PR changes a dependency or database, list the decisions the code shows, or draft a decision record.
---
# Organization Wiki

<!-- SAP_BUNDLE_START -->
> **SaP Substituted Bundle**: `invoke(...)` is structural pseudocode notation in this skill document, not an executable shell binary. Emit the concrete CLI/script commands in **Action Templates** first.

## 1. Action Templates (Concrete How — Read First)
```bash
# [κ: organization-wiki-refresh] parent=skill-organization-wiki required_inputs=['wiki_dir', 'app_name']
.venv/bin/python .agent/skills/skill-organization-wiki/scripts/refresh.py {wiki_dir}/wiki.yaml | bin/rtk
.venv/bin/python .agent/skills/skill-organization-wiki/scripts/refresh.py {wiki_dir}/wiki.yaml --only {app_name} | bin/rtk
.venv/bin/python .agent/skills/skill-organization-wiki/scripts/compare.py {wiki_dir}/{app_name}/deployments.yaml --change {repo_dir}={base_ref}..{head_ref} --fail | bin/rtk
.venv/bin/python .agent/skills/skill-organization-wiki/scripts/review.py {repo_dir} {base_ref}..{head_ref} | bin/rtk
.venv/bin/python .agent/skills/skill-organization-wiki/scripts/connections.py {wiki_dir} --used-by {service_name} | bin/rtk
```

## 2. Procedural Skeleton (Where Calls Fit)
```text
PROCEDURE run_skill_organization_wiki_workflow(wiki_dir, app_name):
  1. PRE-CHECK: helm, kubectl and git on PATH; Python packages from requirements.txt installed; wiki_dir holds wiki.yaml listing each system and the ref to read
  2. result <- invoke(organization-wiki-refresh, {wiki_dir: "<wiki_dir>", app_name: "<app_name>"})
  3. POST-CHECK: every fact cites a file and line or is marked unknown; owner.yaml, notes and deployments.yaml written by people are unchanged
  4. RETURN {Location, Problem, Fix, outputs: ['wiki_pages', 'connections_jsonl', 'dependency_changes']}
```

## 3. Inlined Child Contracts (Abstract Guarantees)
- **`κ: organization-wiki-refresh`**
  - `trigger`: Build or refresh the organization wiki, map what each app connects to in every environment, and compare dependencies, decisions and risks before and after a pull request
  - `inputs`: required `['wiki_dir', 'app_name']`, optional `['repo_dir', 'base_ref', 'head_ref', 'service_name']`
  - `outputs`: `['wiki_pages', 'connections_jsonl', 'dependency_changes']`
  - `preconditions`: helm, kubectl and git on PATH; Python packages from requirements.txt installed; wiki_dir holds wiki.yaml listing each system and the ref to read
  - `postconditions`: every fact cites a file and line or is marked unknown; owner.yaml, notes and deployments.yaml written by people are unchanged
  - `side_effects`: filesystem=writes generated pages under wiki_dir, which git ignores; review.py --record adds a numbered draft, network=read-only vulnerability database lookup by osv-scanner
<!-- SAP_BUNDLE_END -->

Programs collect the facts. AI may explain them, never add to them.

## What this is for

Someone takes over many services they did not write. The wiki tells them what each one is, what it depends on, what could
go wrong and which choices were deliberate. The pull request check then shows what each change does to that picture.

Read it from the outside in:

1. `start-here.md`: the whole system, and the five services to read first. The rank is 3 points for each way to lose
   money, orders or data, and 1 for each customer action that stops with it and each service that uses it.
2. `services/<name>/page.md`: one service, what it uses and who uses it, and which of its files use which.
3. `what-could-go-wrong.md` and `decisions.md`: each risk and choice, its cost, and the line of code it came from.

## Which script answers which question

| Question | Script | Result |
| :--- | :--- | :--- |
| Rebuild everything | `refresh.py` | All pages below, for each system in `wiki.yaml` |
| Is this page out of date? | `refresh.py`, using `freshness.py` | A line under each main page's title: the version it was built from, how many commits newer code has, and which risks changed. Run `git fetch` in the repository first; it compares with the local copy only |
| What does this pull request change about the architecture? | `review.py` | New dependencies, shared tables, lost time limits and new risks, with a draft decision record |
| Which choices does the code show, and why? | `wiki.py`, `decisions.py` | `decisions.md`; says "not recorded" when nobody wrote a reason |
| What does this pull request change for its databases? | `compare.py` | Before and after per environment; `--fail` exits 1 if a database gets worse |
| How do I show this to someone in two minutes? | `showcase.py` | `showcase.html`: a map to click, a box to ask questions, and every service in one table. No server, no AI. For Compose systems with `journeys` only |
| What breaks if X stops, answered now? | `showcase.py WIKI_DIR --ask "..."` | An answer that follows the links, marked tested, from code, predicted, settings only, written by people or unknown; `--json` for an agent |
| What uses X, and what does Y use? | `connections.py` | One list from every scanner, with how each row is known |
| What does an app use in each environment? | `deploy.py` | `environments.md` |
| How can an app be deployed? | `discover.py` | `deployments.yaml`, with what it could not place under `check_by_hand` |
| Which service calls which? | `svcmap.py`, `infer.py` | `service-map.md`, `inferred.json` |
| How does the whole system work? | `wiki.py`, `understand.py` | `start-here.md` with a diagram, `workflows.md` step by step |
| What does one service do, and who depends on it? | `wiki.py` | `start-here.md`, journeys and service pages |
| What could lose money, orders or uptime? | `risks.py` | `what-could-go-wrong.md`, from code alone in seconds |
| What is this app, its risks and its assets? | `scan.py`, `orgwiki.py` | `README.md`, `risk.md`, `assets.md`, `facts.jsonl` |

`refresh.py` runs the others in the right order, so start there. Run everything from the folder that holds the
repositories, with the Python that has `requirements.txt` installed.

## First use

To see a finished one first, open `docs/organization-wiki/opentelemetry-demo-3.2.0/start-here.md`.

1. Copy `examples/wiki.yaml` to `docs/organization-wiki/wiki.yaml` and list the systems, each with the ref to read.
2. Run `refresh.py`.
3. Read every `CHECK BY HAND` line with the user, and correct `<app>/deployments.yaml`. It is never overwritten.
4. Ask the user the blank questions in `<app>/owner.yaml`. Do not answer them yourself.

## Rules

1. **Facts come from the scripts.** Cite the file and line they give. If they do not know, say so.
2. **No connection found does not mean none exists.** Code can build an address at run time. Say how a link is known.
3. **These pages show what a deployment would use, not what is running.** Only live data can show that.
4. **Keep AI text apart.** Put it in `notes.yaml` with `basis: ai-suggestion`. Check a report written from `facts.jsonl`
   with `orgwiki.py check-report`; it rejects lines without a source.
5. **Never commit pages about your own systems to a public repository.** They list weaknesses. `refresh.py` makes git
   ignore them. `docs/organization-wiki/.gitignore` lets through only the public OpenTelemetry demo.
6. **Secret values are never read.** A setting that comes from a Secret is reported as that, and no more.

7. **Never guess a reason.** A reason comes from a comment beside the code. Otherwise it stays "not recorded", which does
   not mean the choice was a mistake.
8. **Keep it cheap.** The scripts take seconds and use no AI. Run them and read the summary lines, not whole pages or
   logs. Prefer reading code to starting the system.
9. **After changing a scanner,** refresh both OpenTelemetry demos and commit their pages with the change.

## Limits

- Environments are worked out for Java and Kotlin apps that use Spring. One app is read per repository.
- Compose is the only source for a map of many services. Kubernetes manifests are read for one app at a time.
- Kustomize components picked in tfvars are found only in the layout `base/`, `components/`, `clouds/`, `overlays/`.
- Crossplane patch sets and most transforms are not supported. The script stops and names the one it met.
- Workflows come from matching a call to the function that answers it. Calls made through reflection or a name built at
  run time are missed, and steps that run only sometimes look like the rest.
- `risks.py` knows seven patterns. It is a list of likely problems to check, and a clean result proves nothing.
- `risks.py` skips time limits for a service that sets any client timeout, so it can miss a call that has none.
- Table names are read from SQL and from `@Table`, `@Entity` and `[Table]`. Names built at run time are missed, and the
  page then says the tables could not be read.
- `review.py` compares connections between services only when given Compose files with `-f`. It warns, and blocks nothing
  unless `--fail` is set.
- `infer.py` found 20 of 23 links seen in traffic in the OpenTelemetry demo 3.2.0. Expect it to miss some.

## References

| Need | File |
| :--- | :--- |
| What goes in `wiki.yaml`, `deployments.yaml`, notes and journeys | `references/file-formats.md` |
| Run the PR check in CI | `references/pull-request-check.md` |
| The kinds of thing and link in `model.json` | `references/org.ttl`; `references/shapes.ttl` is not run yet |

## Tests

```bash
.venv/bin/python -B -m unittest discover -s .agent/skills/skill-organization-wiki/tests | bin/rtk
```

They build two small made-up repositories, so no private code is needed.

## Error Recovery

| Failure / Symptom | Cause | Concrete Fix |
| :--- | :--- | :--- |
| `wiki.yaml not found` | First use, or run from the wrong folder | Copy `examples/wiki.yaml` to the wiki folder and run from the folder above the repositories |
| `expected one Spring app` | The repository holds none, or several | Write `<app>/deployments.yaml` by hand with the right `source`, then run `deploy.py` |
| `no container for <app>` | The Deployment has another name | Set `app` in `deployments.yaml` to the container name |
| `patch ... not supported` | A Crossplane feature the reader lacks | Remove that route from `deployments.yaml` and record it under `check_by_hand` |
| `NEW, not in deployments.yaml` | A new way to deploy appeared | Run `discover.py`, then copy the new route into `deployments.yaml` |
| `give the commits as BASE..HEAD` | `review.py` got one commit, or three dots | Pass two commits, such as `origin/main..HEAD` |
| `ast-grep` not found | `risks.py` needs it | `pip install ast-grep-cli==0.51.3` |
| `git clone failed` or bad ref | The ref is not in the local copy | Run `git fetch` in that repository, then refresh |
