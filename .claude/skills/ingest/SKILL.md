---
name: ingest
description: Distil the user's notes in inbox/, or external material (a URL, a file), into the right project, area or resource, following `knowledge/AGENTS.md`. Use when the user says "ingest" with a note, a date range, "the new notes", a link or a file.
---

Follow `knowledge/AGENTS.md`; read it first.

## 0. Preflight

Run the start of every write operation from `AGENTS.md` (Git): pull, push what the remote lacks, stop on unknown changes.
Then run `python .claude/lint.py --drift` and report its findings in one line each; they do not block.

## 1. Pin the source

- One note, a date range, or "the new notes" in `inbox/`. The new notes are every note in `inbox/` except today's, `AGENTS.md` and `CLAUDE.md`:
  ```bash
  ls inbox | grep -v -x -e AGENTS.md -e CLAUDE.md -e "$(date +%F).md"
  ```
- External material: a URL or a file. A file comes from any path the user gives (Downloads, Desktop); the home never keeps the original, only its `.kb.md`.
  A web page that could disappear or change: the `.kb.md` is the copy; write in its body the date you read it.
- A YouTube video: get the transcript with the `baoyu-youtube-transcript` skill, using `--output-dir .out/youtube-transcript --chapters`, in the video's original language and never with `--translate`. Add `--speakers` only when more than one person speaks.
  It needs `bun` or `npx`: if neither runs, give the user the command to install Node.js (Windows `winget install -e --id OpenJS.NodeJS.LTS`, macOS `brew install node`, Linux https://nodejs.org/en/download).
  Its output is raw material: the `.kb.md` gets the contract's frontmatter, `resource` is the video URL, and the cover image stays out.
- Another video: ask the user for its transcript.

If the source is ambiguous, ask once.

A path may arrive with `\` separators (Windows): read it as `/`.
If a named note is not under `inbox/`, or is an `AGENTS.md` or `CLAUDE.md`, reply only "`<path>` is not in inbox/, nothing to ingest" and stop.
A note already in `knowledge/archives/notes/` was ingested before: update the documents that cite it instead of creating new ones, and leave the note where it is.

## 2. Place every piece

A note is ingested whole: every piece goes somewhere, or is discarded out loud.
For each piece, decide:

- **Knowledge**: which project, area or resource. Read `knowledge/SYNTHESIS.md`, `knowledge/projects/INDEX.md`, `knowledge/areas/INDEX.md`, `knowledge/resources/INDEX.md`, and the candidates' `CONTEXT.md` and `SYNTHESIS.md`.
  A goal that ends is a project; a responsibility is an area; reference with neither is a resource.
  If nothing fits: first try widening an existing area (rename or broaden its `CONTEXT.md`), then propose a new folder: its path and its `CONTEXT.md` (`description`, `language` if it differs, two lines on why; a project adds `area`, `due` if any and `## Done when`, and gets a `next.md`; an area adds `## Standard`).
  A new project always has an area; propose a new area only when no existing one can be widened to hold it.
- **To-do**: an action the user has to take goes into the `next.md` of its project (or of its area) as `- [ ] <action> (YYYY-MM-DD)`, the date of the note.
  A to-do with no project is a doubt: it goes into the question of step 3.
- **Discard**: a piece that yields nothing (shopping list, a passing remark) is discarded and listed in the report ("discarded: shopping list").

Placement is yours.
The user decides only what the Approval section of `knowledge/AGENTS.md` reserves to them, and your doubts (a piece fits two folders equally well, project or area unclear).
Those pieces become the one question of step 3; write nothing into a new folder before the user's answer.
A topic worth less than one document gets no folder of its own.

## 3. Write

- From notes: a `<topic>.md` with `type`, `title`, `description`, `tags`, and `derived_from` listing the notes' relative paths in `inbox/`. Distil; do not copy the note. Content in the folder's `language`.
- From external material: a `<topic>.kb.md`, a faithful conversion in markdown, with `resource`: a URL as `"[display name](url)"`, or for a file plain text, `"<file>, <from whom>, received on YYYY-MM-DD"`, never a relative path. Images it needs go in `img/` beside it.
  Material from another repo or vault is external too: a `.kb.md`, never a `derived_from`; `resource` is a GitHub URL at the commit, or a `file:///` URL when the original is not in git.
  Say what the conversion lost (speaker notes, a diagram, unreadable pages).
  If the source cannot be converted, write nothing for it: ask the user for a file that can.
- Prefer extending an existing document over creating a near-duplicate.
- Never edit a note.

Add typed `links.forward` to related documents and the inverse `links.backward` in each target.
A document distilled from a `.kb.md` links to it with `rel: summarizes`.

Write everything else now, without asking: new documents, extensions, `links.backward`, `next.md`, syntheses (step 4).
If pieces need the user (step 2), ask one question for the whole ingest, with your recommendation, once the rest is written and committed.
Their note stays in `inbox/` until the user answers; then write those pieces and archive the note.

## 4. Synthesis

For every project, area or resource touched, the area of each project, and `knowledge/`, draft the change to each `SYNTHESIS.md` that exists: bump `version`, add a `## Changelog` line.
A synthesis says only what its documents and its children's syntheses say; an area's children include its projects.
Create a missing `SYNTHESIS.md` when `--drift` reports D6 for its folder, or when the user asks.
Write them without asking.

## 5. Archive the notes

Each note whose every piece is placed or discarded leaves the inbox, unless it is today's; a note waiting for the user's answer stays:

```bash
python .claude/lint.py --move "inbox/<note>.md" "knowledge/archives/notes/<YYYY>/<note>.md"
```

`--move` rewrites the `derived_from` that point at it. Never move a note by hand.

## 6. Validate and checkpoint

```bash
python .claude/lint.py --write-index
```

Fix the findings in the files you wrote in this ingest.
A finding in any other file: fix it if the Approval section lets you write it without asking, otherwise show the fix and ask.
Then commit, the moved notes and the regenerated indexes included (the preflight already stopped on changes you did not make), and run the drift checks on the commit:

```bash
git add -A && git commit -m "ingest: <what>" && python .claude/lint.py --drift
```

Resolve each new finding in another commit, or bring it to the user; then push if `origin` exists:

```bash
[ -z "$(git remote)" ] || git push
```

Report, short: where each piece went (files written, to-dos added), one line per synthesis changed, the discards, and the notes or URL they came from.
End with the question, if any.
