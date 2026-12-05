---
name: ingest
description: Distil the owner's notes in inbox/, or external material (a URL, a file), into the right project, area or resource, following the Knowledge section of AGENTS.md. Use when the owner says "ingest" with a note, a date range, "the new notes", a link or a file.
---

Follow the Knowledge section of the root `AGENTS.md`; read it first.

## 0. Preflight

Run the start of every write operation from `AGENTS.md` (Git): pull, push what the remote lacks, stop on unknown changes.
Then run `python .claude/lint.py --drift` and report its findings in one line each; they do not block.

## 1. Pin the source

- One note, a date range, or "the new notes" in `inbox/`. The new notes are every note in `inbox/` except today's, `AGENTS.md` and `CLAUDE.md`:
  ```bash
  ls inbox | grep -v -x -e AGENTS.md -e CLAUDE.md -e "$(date +%F).md"
  ```
- External material: a URL or a file. A file comes from any path the owner gives (Downloads, Desktop); the home never keeps the original, only its `.kb.md`.
  A web page that could disappear or change: the `.kb.md` is the copy; write in its body the date you read it.
- A YouTube video: get the transcript with the `baoyu-youtube-transcript` skill, using `--output-dir .out/youtube-transcript --chapters`, in the video's original language and never with `--translate`. Add `--speakers` only when more than one person speaks.
  It needs `bun` or `npx`: if neither runs, give the owner the command to install Node.js (Windows `winget install -e --id OpenJS.NodeJS.LTS`, macOS `brew install node`, Linux https://nodejs.org/en/download).
  Its output is raw material: the `.kb.md` gets the contract's frontmatter, `resource` is the video URL, and the cover image stays out.
- Another video: ask the owner for its transcript.

If the source is ambiguous, ask once.

A path may arrive with `\` separators (Windows): read it as `/`.
If a named note is not under `inbox/`, or is an `AGENTS.md` or `CLAUDE.md`, reply only "`<path>` is not in inbox/, nothing to ingest" and stop.
A note already in `knowledge/archives/notes/` was ingested before: update the documents that cite it instead of creating new ones, and leave the note where it is.

## 2. Place every piece

A note is ingested whole: every piece goes somewhere, or is discarded out loud.
For each piece, decide:

- **Knowledge**: which bundle. Read `knowledge/SYNTHESIS.md`, `knowledge/projects/INDEX.md`, `knowledge/areas/INDEX.md`, `knowledge/resources/INDEX.md`, and the candidates' `CONTEXT.md` and `SYNTHESIS.md`.
  A goal that ends is a project; a responsibility is an area; reference with neither is a resource.
  If nothing fits: first try widening an existing area (rename or broaden its `CONTEXT.md`), then propose a new bundle: its path and its `CONTEXT.md` (`description`, `language` if it differs, two lines on why; a project adds `area`, `due` if any and `## Done when`, and gets a `next.md`; an area adds `## Standard`).
  A new project always has an area; propose a new area only when no existing one can be widened to hold it.
- **To-do**: an action the owner has to take goes into the `next.md` of its project (or of its area) as `- [ ] <action> (YYYY-MM-DD)`, the date of the note.
  A to-do with no project is a doubt: it goes into the question of step 3.
- **Discard**: a piece that yields nothing (shopping list, a passing remark) is discarded and listed in the report ("discarded: shopping list").

Placement is yours.
The owner decides only what the Guardrails of `AGENTS.md` reserve to them (a new project or area; widening, renaming or merging an area; any `CONTEXT.md`; an artifact with `delivered`) and your doubts (a piece fits two bundles equally well, project or area unclear).
Those pieces become the one question of step 3; write nothing into a new bundle before the owner's answer.
A topic worth less than one document is not a bundle.

## 3. Write

- From notes: a `<topic>.md` with `type`, `title`, `description`, `tags`, and `derived_from` listing the notes' relative paths in `inbox/`. Distil; do not copy the note. Content in the bundle's `language`.
- From external material: a `<topic>.kb.md`, a faithful conversion in markdown, with `resource`: a URL as `"[display name](url)"`, or for a file plain text, `"<file>, <from whom>, received on YYYY-MM-DD"`, never a relative path. Images it needs go in `img/` beside it.
  Material from another repo or vault is external too: a `.kb.md`, never a `derived_from`; `resource` is a GitHub URL at the commit, or a `file:///` URL when the original is not in git.
  Say what the conversion lost (speaker notes, a diagram, unreadable pages).
  If the source cannot be converted, write nothing for it: ask the owner for a file that can.
- Prefer extending an existing document over creating a near-duplicate.
- Never edit a note.

Add typed `links.forward` to related documents and the inverse `links.backward` in each target.
A document distilled from a `.kb.md` links to it with `rel: summarizes`.

Write everything else now, without asking: new documents, extensions, `links.backward`, `next.md`, syntheses (step 4).
If pieces need the owner (step 2), ask one question for the whole ingest, with your recommendation, once the rest is written and committed.
Their note stays in `inbox/` until the owner answers; then write those pieces and archive the note.

## 4. Synthesis

For every bundle touched, its area if it is a project, and `knowledge/`, draft the change to each `SYNTHESIS.md` that exists: bump `version`, add a `## Changelog` line.
A synthesis says only what its documents and its children's syntheses say; an area's children include its projects.
Create a bundle's `SYNTHESIS.md` when `--drift` reports D6 for it, or when the owner asks.
Write them without asking.

## 5. Archive the notes

Each note whose every piece is placed or discarded leaves the inbox, unless it is today's; a note waiting for the owner's answer stays:

```bash
python .claude/lint.py --move "inbox/<note>.md" "knowledge/archives/notes/<YYYY>/<note>.md"
```

`--move` rewrites the `derived_from` that point at it. Never move a note by hand.

## 6. Validate and checkpoint

```bash
python .claude/lint.py --write-index
```

Fix the findings in the files you wrote in this ingest.
A finding in any other file: fix it if the Guardrails let you write it without asking, otherwise show the fix and ask.
Then commit, the moved notes and the regenerated indexes included (the preflight already stopped on changes you did not make), and run the drift checks on the commit:

```bash
git add -A && git commit -m "ingest: <what>" && python .claude/lint.py --drift
```

Resolve each new finding in another commit, or bring it to the owner; then push if `origin` exists:

```bash
[ -z "$(git remote)" ] || git push
```

Report, short: where each piece went (files written, to-dos added), one line per synthesis changed, the discards, and the notes or URL they came from.
End with the question, if any.
