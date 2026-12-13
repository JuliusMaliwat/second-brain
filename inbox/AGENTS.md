# Inbox

The user's raw notes: daily notes (`YYYY-MM-DD.md`, from `templates/daily.md`) and free notes, with whatever names and frontmatter happen.
Everything here is waiting for the `ingest` skill; the inbox empties.

- Leave every note as the user wrote it.
  `ingest` moves a note to `knowledge/archives/notes/YYYY/` with `python .claude/lint.py --move`, once the whole note is ingested, and never today's.
- The only file an agent writes here is a temporary capture the user asks for: `claude-YYYY-MM-DD-<slug>.md`, ingested like their notes.
- "The new notes" are every note here except today's, `AGENTS.md` and `CLAUDE.md`.
- A subfolder holds notes with a procedure of their own, in the `ingest` skill.
- The validator ignores this folder and `knowledge/archives/notes/`.
- Obsidian Git, where installed, commits this folder as `notes: update`; `git add` a note only when `ingest` moves it.
