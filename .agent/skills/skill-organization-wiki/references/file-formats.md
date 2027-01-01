# File Formats

Read when writing or correcting `wiki.yaml`, `deployments.yaml`, notes or journeys. All paths are relative to the
folder the scripts run in, unless stated.

## wiki.yaml: the systems in the wiki

See `examples/wiki.yaml`. A system with `compose` is read as many services. Any other is read as one Spring app.

| Key | Meaning |
| :--- | :--- |
| `name` | Folder for its pages. For a Spring app it is best to use the repository's folder name |
| `repo`, `ref` | Repository, and the commit, tag or branch to read. Default `HEAD` |
| `platform` | Other repositories that deploy the app, as `{path: ref}` |
| `docs` | Extra Markdown documents to check against the code |
| `compose`, `notes`, `journeys`, `only` | For many services: Compose files inside `repo`, then files and filters for the pages |

## deployments.yaml: the ways one app can be deployed

`discover.py` writes it once. After that it belongs to people.

| `kind` | Keys |
| :--- | :--- |
| `helm` | `repo`, `chart`, `values` as `{environment: [files]}`, `releases` as a list of Crossplane Release files |
| `kustomize` | `repo`, `apps`, `overlays` as `{environment: folder}`. When tfvars choose the components: `base`, `choices`, `variable`, `clouds` |
| `crossplane` | `repo`, `claims`, `compositions`, `definition`, `chart` |

Every route also has a `name`. Two routes may not produce the same name and environment.

## Notes: judgements that code cannot settle

See `examples/opentelemetry-demo.yaml`. Each entry quotes the line it rests on. If that line changes, the build stops
so that a person looks again.

## Journeys: what customers do

See `examples/opentelemetry-demo-journeys.yaml`. People name a journey and where it enters. The program works out what
it needs.

## connections.jsonl: one row per known connection

`system`, `from`, `to`, `environment`, `basis`, `evidence`, `commit`. `basis` is one of: seen in traffic, configured and
used in code, deployment files, configured only, inferred from code.
