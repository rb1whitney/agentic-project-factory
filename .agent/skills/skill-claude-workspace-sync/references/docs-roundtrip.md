# Docs Roundtrip: Push and Pull One Artifact

**Read when**: a repo markdown file must appear as a claude.ai doc, or a claude.ai doc must land in the repo. Orient with `sync_artifacts.py plan`; this page interprets the result. All changes are propose-only. Probe status: script validated locally; MCP steps validated by reading a live Docs artifact, not by a live push.

## Signal -> Probe -> Decision
| Signal | Secondary probe | Decision (propose, then wait) |
| :--- | :--- | :--- |
| `push` | `git diff --stat <path>`; `get_artifact <slug>` for live version | Propose `edit_version` for small deltas, `publish_version` for rewrites. Show diff. Stop for approval. |
| `pull` | Docs `read` on the slug lists tabs | Propose `export` format markdown, write to manifest path, show `git diff`. Stop for approval. |
| `linked-unverified` | Docs `export` markdown, then `diff` against local | Report which side is newer by content. USER picks side. |
| Doc has several tabs | Docs `read` lists `files[]` | Export is per tab. Manifest holds one path per slug: split tabs into separate links or pull the main tab only. |
| No artifact for the file yet | `list_artifacts --query <title>` | Create private artifact. Docs content goes through the Docs `batch` birth, not `publish_version`. Then `link` and `record`. |

## Gotchas
- Docs artifacts are living documents with comments and suggestions. Markdown export drops comment threads. Pull never deletes them in claude.ai.
- A Docs artifact is edited with Docs tools (`update` with `find` targets). `publish_version` replaces HTML artifacts. Do not publish raw markdown over a Docs artifact.
- Edits to a doc that takes suggestions arrive as suggestions when the person is in Suggesting mode. Re-read before `record`.
- Chips (dates, mentions) export as plain text, so a pull then push can flatten them. Push with `find`-targeted edits instead of whole-doc replace.
- `record` hashes the local file at call time. Run it right after the sync, before further edits.
