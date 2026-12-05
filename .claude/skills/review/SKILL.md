---
name: review
description: The weekly PARA review of the home - proposes projects to archive, areas to merge or widen, stale inbox notes and stale next.md actions, and applies only what the owner approves. Use when the owner says "review", "/review" or "weekly review".
---

Follow the Knowledge section of the root `AGENTS.md`; read it first.

## 0. Preflight

Run the start of every write operation from `AGENTS.md` (Git): pull, push what the remote lacks, stop on unknown changes.
Run `python .claude/lint.py --drift` and report its findings in one line each.

## 1. Look

Read `knowledge/projects/INDEX.md`, `knowledge/areas/INDEX.md`, `knowledge/resources/INDEX.md`, every `next.md`, and `ls inbox`.
Today is the date of the review.

## 2. Propose

One message, one numbered list, each item with your recommendation and its reason:

- **Projects to archive**: `due` passed, `## Done when` met, or idle: no commit touches the bundle in 60 days (`git log -1 --format=%cs -- <folder>`) and no `next.md` action is dated within the last 60 days.
  For each, what lasts and where it goes first (for a trip: preferences and places to `knowledge/areas/travel`), and the open actions of its `next.md` (move to the area, or drop).
- **Areas to merge or widen**: an area with fewer than 2 between projects and documents, or two areas a broader name would hold.
  Propose the new name and the moves.
  Never propose archiving an area: one that stopped being a responsibility is merged into another.
- **Inbox**: notes older than 7 days; propose to ingest them now.
- **Stale actions**: `next.md` items older than 14 days; ask to do, reschedule or drop.

Nothing found in a group: skip it. Nothing at all: say so in one line and stop.

## 3. Apply what the owner approves

- Extract what lasts first, as a normal edit, in the same diff the owner approved.
- Archive with `python .claude/lint.py --move knowledge/projects/<x> knowledge/archives/projects/<x>`, then add `archived: YYYY-MM-DD` to its `CONTEXT.md`.
- Merge or widen areas with `--move`, then point each project's `area` at the result (`--move` already rewrote the links to a moved area).
- Update the `SYNTHESIS.md` of each area touched and `knowledge/SYNTHESIS.md`: an archived bundle leaves it. Bump `version`, add a `## Changelog` line.
- Inbox notes go through the `ingest` skill.

## 4. Validate and checkpoint

```bash
python .claude/lint.py --write-index
```

Resolve every finding, then commit and run the drift checks on the commit:

```bash
git add -A && git commit -m "review: <what>" && python .claude/lint.py --drift
```

Resolve each new finding in another commit, or bring it to the owner; then push if `origin` exists:

```bash
[ -z "$(git remote)" ] || git push
```

Report what moved, what was extracted, and what the owner left for next time.
