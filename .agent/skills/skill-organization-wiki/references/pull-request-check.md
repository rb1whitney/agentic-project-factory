# Pull Request Check

Read when a pull request should show what it changes about an app's connections, or when adding that to CI.

```bash
.venv/bin/python .agent/skills/skill-organization-wiki/scripts/compare.py docs/organization-wiki/orders/deployments.yaml \
  --change projects/orders=origin/main..HEAD --fail
```

- Repeat `--change` when two linked pull requests must be judged together, one per repository.
- Other repositories are read at `HEAD` on both sides. Pick another commit with `--ref REPO=REF`.
- Exit codes: 0 is fine, 1 is worse than before or could not be checked.

"Worse" covers the database and every address the app uses, from best to worst: managed or outside the cluster, a pod in
the cluster, unknown, missing, in memory. A new environment with a missing or in-memory database also fails.

In CI, check out every repository that `deployments.yaml` names, at the same relative paths and with full history
(`fetch-depth: 0`), because both commits must be present. Commit `deployments.yaml` somewhere CI can read it: the wiki
folder itself is ignored by git.

It compares files. It cannot tell whether a change is right, only that the connections changed.
