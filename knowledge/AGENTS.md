# Knowledge

What the user knows, organized with PARA and kept by the agent.
`SYNTHESIS.md` is the entry point: one page on every area and resource.

## Shelves

| Folder | Holds | Its `CONTEXT.md` has |
|--------|-------|----------------------|
| `projects/<x>/` | A goal that ends. A flat list | `area: ../../areas/<y>`, `due: YYYY-MM-DD` if any, `## Done when` |
| `areas/<y>/` | A responsibility that never ends, named as broadly as holds (`travel`, not `usa-trip`). An area can hold areas | `## Standard`: what keeping it well means |
| `resources/<z>/` | Reference, with neither a goal nor a responsibility | - |
| `archives/projects/<x>/` | A closed or suspended project, as it was | `archived: YYYY-MM-DD` |
| `archives/notes/YYYY/` | The ingested notes, the sources of the documents. Read-only | no `CONTEXT.md` |

Every project has an area: when none fits, widen an existing one before proposing a new one.
Only projects are archived, once what lasts has moved into their area.
An area that stops being a responsibility merges into another; an idle resource stays.

## Files in a folder

| File | What it says | Who writes it |
|------|--------------|---------------|
| `CONTEXT.md` | Why the folder exists. `description` is its line in the parent's index; `language` overrides the home's | The user, or you with their ok |
| `SYNTHESIS.md` | What the folder's documents and its children's syntheses say, and nothing else. Links every child; an area's children include its projects | You, at every ingest |
| `next.md` | Open actions: `- [ ] <action> (YYYY-MM-DD)`. A done one is removed. Required in a project, optional in an area | You |
| `AGENTS.md` | Optional: the folder's own procedures, also for actions through tools. With a `CLAUDE.md` beside it, the one line `@AGENTS.md` | You, with the user's ok |
| `INDEX.md` | The list of what is inside. `projects/INDEX.md` is the dashboard, with areas and due dates | Generated |
| anything else | A document, below | You or the user |

A synthesis carries `version` and a `## Changelog`, one line per version. Create one when `lint.py --drift` asks for it.
When a document changed but its meaning did not, the new version's line says so.

## Approval

Ask the user before:

- a new project or area; widening, renaming or merging an area; archiving a project;
- a change to a `CONTEXT.md` or `AGENTS.md`, to an artifact with `delivered`, or in a folder whose `CONTEXT.md` asks for approval;
- placing a piece that fits two folders equally well.

Write everything else yourself and report it afterwards.

## Documents

`<name>.md` is written by the user, or distilled.
`<name>.kb.md` is converted: the only copy kept of external material (a page, a video, a pdf, a file from another repo), left as converted.

```yaml
---
# Every document
type: note                  # required: note | source (every .kb.md, only there) | artifact (a CV, a deck)
title: VPC peering          # expected
description: How two VPCs talk over private addresses, and its limits  # expected, one line
tags: [aws, networking]     # expected
links:                      # when related to another document
  forward:
    - target: aws-vpc-peering.kb.md  # required, relative path
      rel: summarizes                # required, from the pairs below
      note: the AWS guide            # optional
  backward:                 # the inverse of every forward that points here
    - target: aws-networking.md
      rel: elaborated-by

# Only when distilled from notes: required, notes only, relative paths
derived_from:
  - ../../archives/notes/2026/2026-11-17.md

# Only in a .kb.md
resource: "[VPC peering, AWS](https://docs.aws.amazon.com/vpc/latest/peering/)"  # required
corrected_by: the user      # only after a hand correction, both keys
corrected_at: 2026-11-20

# Only in an artifact, on delivery
delivered: 2026-11-20
---
```

- `rel` pairs: `depends-on`/`required-by`, `elaborates`/`elaborated-by`, `summarizes`/`summarized-by`, `supersedes`/`superseded-by`, `references`/`referenced-by`, `alternative`, `related`.
- A document distilled from external material links each `.kb.md` with `summarizes`.
- `resource` is pinned to the commit for a file on GitHub. For a file received it is plain text: its name, from whom, when.
- An artifact lives in the folder it belongs to and contains none of the `forbidden_terms` in that folder's `CONTEXT.md`. Its render goes to `.out/`. On delivery, add the git tag `artifact/<slug>/<YYYY-MM-DD>` too.

## Names and links

Names are kebab-case, from general to specific: `aws-vpc-peering.md`. Folder names have no numbers.
Links are relative markdown links: `[VPC peering](../aws/aws-vpc-peering.md)`.

## Commands

`.claude/lint.py` checks these rules after every write. It also owns what is generated:

- `--write-index`: every `INDEX.md`, and the `## Relations` section of each document, from its frontmatter.
- `--move <from> <to>`: moves a document or a folder and rewrites every link to, from and inside it.
- `--drift`: syntheses older than what they cover, missing syntheses, work not pushed.
