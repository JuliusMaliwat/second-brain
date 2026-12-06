---
description: Finished or suspended projects, and the notes already ingested
---

# Archives

Finished or suspended projects end up in `projects/`, each with `archived` in its `CONTEXT.md`. Areas and resources are never archived.
`notes/` keeps the ingested notes, by year: they are the sources the `derived_from` fields point at.
Obsidian's global graph leaves this folder out; a document's local graph still reaches it.
