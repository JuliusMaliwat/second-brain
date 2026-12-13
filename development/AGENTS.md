# Development

The repos developed from this home, the home included, and the specs that evolve them.

- `registry.md`: every repo, with its remote and its knowledge folder.
- `repos/<name>/`: the clones, outside the home's git, the vault and the validator. Worktrees live inside their clone.
- `specs/`: why each repo is the way it is. The `interview` skill owns their format and lifecycle. Current rules live in `AGENTS.md` files, skills and code, so working here needs no spec.

## Working in a repo

Find it in `registry.md`; if the clone is missing, `git clone <remote>` inside `repos/`.
Follow the repo's own `AGENTS.md` or `CLAUDE.md`.

## Adding a repo

1. Create it private, under the user's account: `gh repo create <name> --private`. Skip this for a repo that exists.
2. Clone it into `repos/<name>`, named as on the remote.
3. Copy the home's git identity into its local config: `user.name`, `user.email` and, when set, `credential.https://github.com.username`.
4. Add its row to `registry.md`.

## Skills

A skill lives in the folder that uses it, in its `.claude/skills/`; in the root one when two folders do.
The commit that installs a third-party skill names its source and commit.
