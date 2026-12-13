---
name: interview
description: Interview the user about an idea for one of their repos until nothing material is open, then write a numbered spec in development/specs/. Use when the user asks for /interview or to turn an idea into a spec.
---

Turn an idea into a spec the user approves before any code is written.

## Before the first question

Read what the home already knows: `AGENTS.md`, `development/AGENTS.md`, the specs the idea builds on, and the `SYNTHESIS.md` of the project, area or resource it is about.
Never ask what those answer.
If the idea is about a repo not in `development/registry.md`, this is its first spec: add the repo as `development/AGENTS.md` says (Adding a repo).
Reserve the spec's number (Numbering, below), so a parallel session cannot take it.

## The interview

Ask in chat, in numbered rounds of at most 5 questions.
Each question comes with your recommendation and its reason, so the user can answer "ok" or by number.
Ask about purpose, scope, what done looks like, trade-offs and risks: the questions the user would not think to ask themselves.
Decide the technical how yourself (`AGENTS.md`, Decisions), and say what you decided.
Keep going until nothing material is open.

## The spec

Fill the reserved file, in the format below.
State the path you wrote.
Finish with the checkpoint: commit `development: NNN <slug>`, and push if `origin` exists.

## Format

A spec records why a change to the home or to a repo is the way it is; the rules in force live in `AGENTS.md` files, skills and code.

- `development/specs/NNN-<slug>-spec.md`: NNN zero-padded to 3 digits, slug in kebab-case, content in the home's `language`.
- Frontmatter: `type: spec`, `title`, `description`, `status: draft | approved | applied | suspended`, `follows: [NNN, ...]` (the specs it builds on), `repos: [...]` (names in `development/registry.md`, or `home`).
- Sections: `Goal`, `Decisions` (numbered, each with its reason), `Steps`, `Verification` (end to end, as the user would), `Out of scope` (each with the trigger that would bring it in), `Open`. `Outcome` only once applied.

## Numbering

NNN is the highest number in `development/specs/` plus 1.
With `origin`, parallel sessions could pick the same NNN, so reserve it on the remote before the first question:

1. `git pull --ff-only`, then pick NNN from `git ls-tree --name-only origin/main development/specs/`.
2. Write the stub: the frontmatter with `status: draft`, the section headings, `Open` saying the interview is in progress. Commit only it as `development: NNN reserve <slug>` and push.
3. Push rejected: `git reset HEAD~1` (the stub stays on disk), `git pull --ff-only`, back to step 1, renaming the stub if its number is taken.

A reserved spec that is dropped becomes `suspended`, so its number is never reused.

## Status

- `draft`: the interview is open, or waits for the user's go.
- `approved`: the user says go.
- `suspended`: dropped; `Open` says why.
- `applied`: the `Steps` are done. `Outcome` records the date, the commits, what was verified, and what the user still has to check by hand.
- An applied spec is frozen. When a later spec changes one of its decisions, the only edit allowed is one line under that decision: `Superseded by NNN, decision M.`

<instructions>$ARGUMENTS</instructions>
