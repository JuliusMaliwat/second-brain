# inbox

The owner's raw notes, written in any editor (or Obsidian): daily notes (`YYYY-MM-DD.md`, from `templates/daily.md`) and free notes, with whatever names and frontmatter happen.
Everything here is waiting for `ingest`; the inbox empties.

- Never edit a note.
  `ingest` moves a note to `knowledge/archives/notes/YYYY/` with `python .claude/lint.py --move`, once the whole note is ingested; it never moves today's note.
- The only file an agent writes here is a temporary capture the owner asks for: `claude-YYYY-MM-DD-<slug>.md`, ingested like their notes.
- The validator ignores this folder and `knowledge/archives/notes/`.
- "The new notes" are every note here except today's, `AGENTS.md` and `CLAUDE.md`.
- With Obsidian, Obsidian Git commits this folder as `notes: update`; never `git add` a note yourself, except when `ingest` moves it.
