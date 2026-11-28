---
name: interview
description: Interview the owner about an idea for one of their repos until nothing material is open, then write a numbered spec in development/specs/. Use when the owner asks for /interview or to turn an idea into a spec.
---

Turn an idea into a spec the owner approves before any code is written.

## Before the first question

Read what the home already knows: `AGENTS.md`, `development/AGENTS.md`, the specs the idea builds on, and the `SYNTHESIS.md` of the bundle it is about.
Never ask what those answer.
If the idea is about a repo not listed in `development/AGENTS.md`, this is its first spec: register the repo there, and create or clone it, as that file says.
Reserve the spec's number as `development/AGENTS.md` says (Specs, Numbering), so a parallel session cannot take it.

## The interview

Ask in chat, in numbered rounds of at most 5 questions.
Each question comes with your recommendation and its reason, so the owner can answer "ok" or by number.
Ask about purpose, scope, what done looks like, trade-offs and risks: the questions the owner would not think to ask themselves.
Decide the technical how yourself (`AGENTS.md`, Development), and say what you decided.
Keep going until nothing material is open.

## The spec

Fill the reserved file, following the format in `development/AGENTS.md` (Specs), in the home's content language.
State the path you wrote.
Finish with the checkpoint: commit `development: NNN <slug>`, and push if `origin` exists.

<instructions>$ARGUMENTS</instructions>
