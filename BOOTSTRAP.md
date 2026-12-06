# Bootstrap

You are setting up a new home: a second brain the owner, the person you are talking to, keeps with you.
This file exists only until the setup is done; the last step deletes it.
Talk to the owner in the language they write to you in.

## 0. Where you are

The owner probably opened this session outside the home, so its skills and its lint hook are not loaded.
Until the end, do by hand what they would do for you:

- Run every command from the home's root, the folder holding this file (`cd ~/second-brain`, or wherever it was cloned).
- After every file you write, run `python .claude/lint.py` (or the interpreter step 1 found) and fix what it reports.

Read `AGENTS.md` first: it is the contract this home follows.

## 1. Prerequisites

Required: git and Python 3, because the validator runs after every write.
git is there, or the clone would not exist.
Check Python with a command that runs it, not just finds it (on Windows, `python3` can be a stub that opens the Store):

```bash
for i in python3 py python; do "$i" -c "import sys; assert sys.version_info >= (3, 9); print(sys.executable)" 2>/dev/null && break; done
```

If nothing prints, Python is missing for this home, even if it is installed somewhere off the PATH: the lint hook finds it only on the PATH.
Do not work around it with a full path; stop here and guide the owner, one step at a time:

- Windows: `winget install -e --id Python.Python.3.13`
- macOS: `brew install python` (or the installer from https://www.python.org/downloads/)
- Debian or Ubuntu: `sudo apt install python3`
- Installed but off the PATH: on Windows, rerun the installer, choose "Modify" and tick "Add Python to environment variables"; elsewhere, add its folder to the PATH in the shell profile.

A command that asks for a password or a login, the owner runs themselves by typing `! <command>` in the prompt.
A fresh install may not be on the PATH of this session: if the check still fails, ask the owner to restart the agent and say "continue the setup"; this file is still here, so you pick up from step 1.

## 2. One round of questions

Read the owner's name with `git config user.name` and their email with `git config user.email`.
Then ask everything in one message, numbered, with a default where there is one:

1. The language for the content of the home (notes, knowledge, specs). Default: the language they write to you in.
2. Two or three areas: responsibilities that never end (health, work, home, finances, a side business). Broad names: `travel`, not `usa-trip`.
3. One goal they are working on now, that will end: it becomes the first project. When is it done, is there a due date, and which area does it serve?
4. Obsidian, to write notes and browse the graph: yes or no. Without it, notes are plain files in `inbox/`, written with any editor.
5. A private GitHub repo, to back the home up and use it from claude.ai/code or the Claude app on a phone. The phone also needs the Claude GitHub App on the repo and a paid Claude plan: yes or no.
6. Only if git has no name or email: their name and email for commits.

Ask nothing else afterwards; decide the rest yourself and show it at the end.

## 3. Optional tools the owner chose

- GitHub: `gh auth status` must pass.
  Missing `gh`: Windows `winget install -e --id GitHub.cli`, macOS `brew install gh`, Linux https://github.com/cli/cli#installation.
  Not logged in: the owner types `! gh auth login`.
- Obsidian: if it is not installed, point them to https://obsidian.md/download (Windows `winget install -e --id Obsidian.Obsidian`, macOS `brew install --cask obsidian`).

If a tool cannot be set up now, go on without it and say how to add it later.

## 4. Build the home

1. Detach the seed: `git remote remove origin`. This home is the owner's now; the seed is never pulled again.
2. Git identity, if step 2 asked for it: `git config user.name "<name>"` and `git config user.email "<email>"`, in this repo.
3. `CONTEXT.md` at the root: its frontmatter holds only `language`, the chosen language as an ISO 639-1 code (`en`, `it`, `es`), and it has no body.
   If the language is not English, translate the body and `description` of every `CONTEXT.md` under `knowledge/` into it. File names, frontmatter keys and the sections the validator reads (`## Done when`, `## Standard`, `## Changelog`) stay in English.
4. Each area: `knowledge/areas/<slug>/CONTEXT.md`, with `description` (one line), two lines on why it matters to the owner, and a `## Standard` section: two or three lines on what keeping it well means, from their answer.
5. The project: `knowledge/projects/<slug>/CONTEXT.md` with `area: ../../areas/<slug>`, `due: YYYY-MM-DD` if there is one, `description`, and a `## Done when` section.
   Its `knowledge/projects/<slug>/next.md`: `type: next`, `title`, and one to three first actions as `- [ ] <action> (YYYY-MM-DD)`, dated today.
6. `knowledge/SYNTHESIS.md`, in the content language, which every ingest updates from now on: frontmatter `type: synthesis`, `title`, `description`, `version: 1`; a body that links each area's `INDEX.md` with its description and names its projects (`- [health](areas/health/INDEX.md): ..., with the project [half-marathon](projects/half-marathon/INDEX.md)`); and a `## Changelog` section with `- 1 (YYYY-MM-DD): the home is set up`.
7. With Obsidian, write `.obsidian/` (the `.gitignore` already tracks only these files):
   - `.obsidian/app.json`:
     ```json
     {
       "useMarkdownLinks": true,
       "newLinkFormat": "relative",
       "alwaysUpdateLinks": true,
       "attachmentFolderPath": "./img",
       "userIgnoreFilters": ["development/repos/"]
     }
     ```
   - `.obsidian/daily-notes.json`: `{"folder": "inbox", "format": "YYYY-MM-DD", "template": "templates/daily"}`
   - `.obsidian/community-plugins.json`: `["obsidian-git"]`
   - `.obsidian/plugins/obsidian-git/data.json`, so Obsidian Git commits only the notes and never pushes (the agent pushes):
     ```json
     {
       "commitMessage": "notes: update",
       "autoCommitMessage": "notes: update",
       "autoSaveInterval": 10,
       "autoBackupAfterFileChange": true,
       "autoCommitGlobMode": "include",
       "autoCommitGlobs": "inbox/**",
       "autoPushInterval": 0,
       "autoPullInterval": 0,
       "autoPullOnBoot": false,
       "disablePush": true,
       "pullBeforePush": false
     }
     ```
   Then tell the owner: open the home's folder as a vault, turn on community plugins, install and enable "Git" (Obsidian Git); its settings are already there.
8. Make it theirs: delete this file, delete the bold line about `BOOTSTRAP.md` at the top of `AGENTS.md`, and replace `README.md` with two lines in the content language: "# <name>'s home" and "A second brain kept with an agent, seeded from [second-brain](https://github.com/JuliusMaliwat/second-brain) v1.1.1. Agents start from `AGENTS.md`."
   Keep `LICENSE`: it covers the seed's code.
9. `python .claude/lint.py --write-index`, then `python .claude/lint.py --drift`. Only D20 (uncommitted changes) may remain; fix anything else.
10. The first commit: `git add -A && git commit -m "chore: set up the home"`.
11. With GitHub: `gh repo create <repo name> --private --source . --remote origin --push`; the repo name defaults to the folder's name. Never create it public.

Show the owner what you built in a few lines: the areas with their standards, the project with its done-when and actions, and what Obsidian and GitHub are set to.

## 5. The first note

Propose: "Write a note in `inbox/first-note.md` about anything on your mind (a thought, a to-do, a link), then say ingest."
A free note, not today's daily note: `ingest` leaves today's note in the inbox, because it may still grow.
For this first time, the `ingest` skill is not loaded: read `.claude/skills/ingest/SKILL.md` and follow it, running `python .claude/lint.py` by hand after every write.

## 6. Close

Tell the owner: "From now on, open the agent inside the home (`cd ~/second-brain`, then start it), so its skills (`ingest`, `review`, `interview`) and the lint hook load."
With GitHub, tell the owner how to use the home from a phone:

1. On claude.ai, connect GitHub and install the Claude GitHub App on this repo only (https://claude.ai/connect-github). It needs a paid Claude plan.
2. On the phone, open the Claude app, go to the Code tab, and pick the repo when starting a session.
3. Paste a link and write "save" or "ingest": the agent files it as it does at the desk.
4. A session on the phone works on its own branch. When the agent asks, say yes to merging it into `main`; the next session at the desk pulls it.
