# Development

The repos the owner develops from this home, and how they are set up.
The development specs on these repos live here too, in `specs/`.

## Repos

One line per repo: `<name> (<what it is>): development/repos/<name>. Clone from <remote> if missing.`
The clone is named as the repo on GitHub, so a plain `git clone <remote>` inside `development/repos/` recreates it.
`development/repos/` is gitignored, and out of the Obsidian vault and the validator: nothing in a clone ever enters the home's commits.
Worktrees of a repo live inside its clone.
Inside a repo, follow its own AGENTS.md or CLAUDE.md.

None yet.

## New repos

Create them private, under the owner's GitHub account (`gh repo create <name> --private`), in `development/repos/<name>`, then register them above.
Every repo created or cloned from here uses the home's git identity in its local config:

```bash
git -C development/repos/<name> config user.name "$(git config user.name)"
git -C development/repos/<name> config user.email "$(git config user.email)"
```

## Specs

A spec records why a change to a repo is the way it is, written by the `interview` skill.
Current rules live in the repo's AGENTS.md files and code, never only in a spec.

- `specs/NNN-<slug>-spec.md`: NNN zero-padded to 3 digits, slug in kebab-case, content in the home's `language`.
- Frontmatter: `type: spec`, `title`, `description`, `status: draft | approved | applied | suspended`, `follows: [NNN, ...]` (the specs it builds on), `repos: [...]`.
- Sections: `Goal`, `Decisions` (numbered, each with its reason), `Steps`, `Verification` (end to end, as the owner would), `Out of scope` (each with the trigger that would bring it in), `Open`. `Outcome` only once applied.

### Numbering

NNN is the highest number in `specs/` plus 1.
With `origin`, parallel sessions could pick the same NNN, so reserve it on the remote before the first question:

1. `git pull --ff-only`, then pick NNN from `git ls-tree --name-only origin/main development/specs/`.
2. Write the stub: the frontmatter with `status: draft`, the section headings, `Open` saying the interview is in progress. Commit only it as `development: NNN reserve <slug>` and push.
3. Push rejected: `git reset HEAD~1` (the stub stays on disk), `git pull --ff-only`, back to step 1, renaming the stub if its number is taken.

A reserved spec that is dropped becomes `suspended`, so its number is never reused.

### Lifecycle

- `draft`: written by `interview`.
- `approved`: the owner says go.
- `suspended`: dropped; `Open` says why.
- `applied`: the `Steps` are done. `Outcome` records the date, the commits, what was verified, and what the owner still has to check by hand.
- An applied spec is frozen. When a later spec changes one of its decisions, the only edit allowed is one line under that decision: `Superseded by NNN, decision M.`
