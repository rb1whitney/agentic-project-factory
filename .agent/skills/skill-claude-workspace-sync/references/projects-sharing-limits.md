# Projects and Sharing: What Cannot Be Automated

**Read when**: USER asks to put work into a Claude Project, share an artifact, or make it public. Orient with `list_artifacts` (shows owner and slug); this page interprets it. Probe status: facts below come from the Docs `guide` topic `sharing`, read 2026-12-06. Re-read that guide before relying on them.

## Signal -> Probe -> Decision
| Signal | Secondary probe | Decision (propose, then wait) |
| :--- | :--- | :--- |
| "Add this doc to a Project" | Docs `guide` items `["topic.sharing"]` | No tool moves a doc into a Project. In a Project's chats, docs tools reach what the USER can reach by link. Give USER the link. |
| Project members need access | Project URL shape | URL `claude.ai/code/project/...`: doc author or Owner pastes the project link into Share as Commenter or Editor. URL `claude.ai/project/...`: Share cannot add it, add members by name. |
| "Make it public / share with team" | none | Sharing is not available through the artifact tools. State this, print the Share steps, do nothing else. |
| Repo files as Project knowledge | `git ls-files <dir>` | Manual upload in the claude.ai Project UI. Propose the file list, stop. |

## Gotchas
- Publishing through MCP always starts private. Nothing here changes who can see it.
- A pasted artifact link may be a Doc or another type. Try Docs `read` first, fall back to `read_artifact`.
- Do not copy security findings into a shared Project. They stay in chat.
