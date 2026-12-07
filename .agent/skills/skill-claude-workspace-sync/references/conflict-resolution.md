# Conflict Resolution: Repo and Artifact Both Changed

**Read when**: `sync_artifacts.py plan` prints `conflict`, or `publish_version` is rejected for a stale `base_version`. Orient with `plan --remote`; this page interprets it. All changes are propose-only.

## Signal -> Probe -> Decision
| Signal | Secondary probe | Decision (propose, then wait) |
| :--- | :--- | :--- |
| `conflict` | Docs `export` markdown to the scratchpad, then `diff -u <local> <export>` | Show diff to USER. Options: keep local, keep artifact, merge by hand. Never auto-merge. |
| Stale `base_version` | `get_artifact <slug>` for live version | Re-read, re-diff, retry once with the live version. Second rejection: treat as conflict. |
| Remote change is only comments or suggestions | Docs `query` utterances | Not a content conflict. Content stays; handle comments in claude.ai. |
| USER picks artifact side | `git status -s <path>` | Write export to path on feature branch, then `record`. |
| USER picks local side | none | Push with `edit_version`/Docs `update` using `find` targets, then `record`. |

## Gotchas
- Never use `force` on Docs ops to win a conflict: a guard mismatch means the other side edited that block, and their edit wins until USER says otherwise.
- Export to the scratchpad, not the repo, until USER chooses a side.
