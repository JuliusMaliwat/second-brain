"""Run: python .claude/test_lint.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import lint  # noqa: E402

# The real home is clean.
left = lint.run()
assert not left, "\n".join(map(str, left))

# A scratch home: each rule this home adds, and V23 still firing.
tmpdir = tempfile.TemporaryDirectory()
tmp = Path(tmpdir.name)
home = tmp / "home"
PROJECT = "---\ndescription: %s\narea: ../../areas/%s\ndue: %s\n---\n\n## Done when\n"
FILES = {
    "CONTEXT.md": "---\nlanguage: it\n---\n",
    "development/repos/app/README.md": "no frontmatter, [broken](nowhere.md)\n",
    "AGENTS.md": "# no frontmatter, upper-case name\n",
    "README.md": "# idem\n",
    "BOOTSTRAP.md": "# setup steps, no frontmatter\n",
    "LICENSE": "MIT\n",
    "CLAUDE.md": "@AGENTS.md\n",
    "sub/CLAUDE.md": "---\nversion: 1\n---\n\n@AGENTS.md\n",
    "inbox/My Note.md": "[[wikilink]] [broken](nowhere.md)\n",
    "inbox/AGENTS.md": "# inbox\n",
    "templates/daily.md": "# {{title}}\n",
    "k/ok.kb.md": "---\ntype: guide\nresource: \"a b.pdf, Trip.com, received on 2026-11-20\"\n---\n",
    "k/page.kb.md": "---\ntype: guide\nresource: \"[page](https://example.com/a#b)\"\n---\n",
    "k/outside.kb.md": "---\ntype: guide\nresource: \"[x](../AGENTS.md)\"\n---\n",
    "k/missing.kb.md": "---\ntype: guide\nresource: \"[x](../../originals/nope.pdf)\"\n---\n",
    "k/a.md": "---\ntype: note\nlinks:\n  forward:\n    - target: b.md\n      rel: related\n---\n",
    "k/b.md": "---\ntype: note\n---\n",
    "k/AGENTS.md": "# k\n\nRelations go between `<!-- relations:start -->` and `<!-- relations:end -->`.\n",
    "k/CLAUDE.md": "@AGENTS.md\n",
    "s/AGENTS.md": "# s, with no CLAUDE.md beside it\n",
    "k/CONTEXT.md": "---\ndescription: k\n---\n",
    "k/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\n- [c](c/INDEX.md): c\n\n## Changelog\n",
    "k/c/CONTEXT.md": "---\ndescription: c\n---\n",
    "k/d/CONTEXT.md": "---\ndescription: d\n---\n",
    "s/CONTEXT.md": "---\ndescription: s\nforbidden_terms: [Acme]\n---\n",
    "s/leak.md": "---\ntype: artifact\n---\n\nWhat I learned at ACME.\n",
    "s/clean.md": "---\ntype: artifact\n---\n\nWhat I learned at work.\n",
    "s/ideas.md": "---\ntype: backlog\n---\n\n- Acme story\n",
    # PARA: the shelves sit under knowledge/; a clean project and area, then one fault each.
    # knowledge/'s synthesis covers areas and resources through their shelves, never projects or archives.
    "knowledge/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\n- [travel](areas/travel/INDEX.md)\n"
                              "- [bare](areas/bare/INDEX.md)\n- [big](areas/big/INDEX.md)\n\n## Changelog\n",
    # D6 counts the subtree: an area whose 5 projects hold 4 documents each owes a synthesis.
    "knowledge/areas/big/CONTEXT.md": "---\ndescription: big\n---\n\n## Standard\n",
    **{"knowledge/projects/p%d/%s" % (i, name): (PROJECT % ("p", "big", "2027-01-01") if name == "CONTEXT.md"
                                                else "---\ntype: note\n---\n")
       for i in range(5) for name in ("CONTEXT.md", "a.md", "b.md", "c.md", "d.md")},
    # Five empty child folders hold nothing to summarize; a child with its synthesis is already summarized.
    **{"hollow/c%d/CONTEXT.md" % i: "---\ndescription: c\n---\n" for i in range(5)},
    "hollow/CONTEXT.md": "---\ndescription: hollow\n---\n",
    "deep/CONTEXT.md": "---\ndescription: deep\n---\n",
    "deep/one.md": "---\ntype: note\n---\n",
    "deep/inner/CONTEXT.md": "---\ndescription: inner\n---\n",
    "deep/inner/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\n## Changelog\n",
    **{"deep/inner/n%d.md" % i: "---\ntype: note\n---\n" for i in range(5)},
    "knowledge/areas/travel/CONTEXT.md": "---\ndescription: travel\n---\n\n## Standard\n",
    "knowledge/areas/travel/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\n## Changelog\n",
    # V53: `type` is closed in knowledge/, and `source` is for every .kb.md and only there.
    "knowledge/areas/travel/guide.md": "---\ntype: guide\n---\n",
    "knowledge/areas/travel/copy.md": "---\ntype: source\n---\n",
    "knowledge/areas/travel/page.kb.md": "---\ntype: note\nresource: https://example.com\n---\n",
    "knowledge/areas/travel/good.kb.md": "---\ntype: source\nresource: https://example.com\n---\n",
    "knowledge/areas/travel/cv.md": "---\ntype: artifact\n---\n",
    "knowledge/areas/bare/CONTEXT.md": "---\ndescription: bare\n---\n",
    "knowledge/projects/trip/CONTEXT.md": PROJECT % ("trip", "travel", "2027-05-11"),
    "knowledge/projects/trip/next.md": "---\ntype: next\n---\n\n- [ ] book (2026-11-25)\n",
    "knowledge/projects/trip/plan.md": "---\ntype: note\n"
                             "derived_from:\n  - ../../../inbox/day one.md\n"
                             "links:\n  forward:\n    - target: ../../../k/b2.md\n      rel: related\n---\n\n"
                             "[up](../../areas/travel/CONTEXT.md)\n",
    "k/b2.md": "---\ntype: note\nlinks:\n  backward:\n    - target: ../knowledge/projects/trip/plan.md\n"
               "      rel: related\n---\n",
    "inbox/day one.md": "a raw note\n",
    "knowledge/projects/lost/CONTEXT.md": PROJECT % ("lost", "nowhere", "soon"),
    "knowledge/archives/projects/old/CONTEXT.md": "---\ndescription: old\n---\n",
}
for rel, text in FILES.items():
    (home / rel).parent.mkdir(parents=True, exist_ok=True)
    (home / rel).write_text(text, encoding="utf-8", newline="\n")

findings = lint.run(home, drift=True)
found = {(f.code, f.path) for f in findings}
d7 = sorted(f.message for f in findings if f.code == "D7")
# c is linked and d is not; travel's synthesis owes its project.
assert d7 == ["does not link the child folder `d`", "does not link the child folder `trip`"], d7
# Markers quoted inline in prose are not a relations block: --write-index leaves the file alone.
prose = (home / "k/AGENTS.md").read_text(encoding="utf-8")
lint.write_relations(lint.KnowledgeBase(home))
assert (home / "k/AGENTS.md").read_text(encoding="utf-8") == prose
assert not {("V46", "INDEX.md"), ("V46", "knowledge/INDEX.md")} & found, "the root and knowledge/ owe no INDEX.md"
assert ("V46", "knowledge/areas/INDEX.md") in found, "a shelf with no CONTEXT.md still owes its INDEX.md"
# --write-index creates the missing INDEX.md, but never the root's, and V46 goes quiet.
lint.write_index(lint.KnowledgeBase(home))
assert not (home / "INDEX.md").exists(), "--write-index created the root INDEX.md"
assert not (home / "knowledge/INDEX.md").exists(), "--write-index created knowledge/INDEX.md"
# knowledge/ has neither INDEX.md nor CONTEXT.md, and D7 still reads its synthesis.
top = home / "knowledge/SYNTHESIS.md"
text = top.read_text(encoding="utf-8")
top.write_text(text.replace("- [bare](areas/bare/INDEX.md)\n", ""), encoding="utf-8", newline="\n")
missed = [f.message for f in lint.run(home, drift=True) if (f.code, f.path) == ("D7", "knowledge/SYNTHESIS.md")]
assert missed == ["does not link the child folder `bare`"], missed
top.write_text(text, encoding="utf-8", newline="\n")
assert not any(f.code == "V46" for f in lint.run(home)), "V46 after --write-index"
assert "](c/INDEX.md)" in (home / "k/INDEX.md").read_text(encoding="utf-8"), "parent points at child CONTEXT.md"
# An area's index lists its projects; the projects index is the dashboard.
travel = (home / "knowledge/areas/travel/INDEX.md").read_text(encoding="utf-8")
assert "- [trip/](../../projects/trip/INDEX.md): project, due 2027-05-11, trip" in travel, travel
assert "](trip/INDEX.md): area travel, due 2027-05-11, trip" in (home / "knowledge/projects/INDEX.md").read_text(encoding="utf-8")
# Without Obsidian: no V15 (asserted through `clean` below), and no graph is written.
assert lint.write_graph(lint.KnowledgeBase(home)) is None and not (home / ".obsidian").exists()
# Graph: a project is its area lighter, the inbox orange, archives out of the global view.
colors = lint.folder_colors(lint.KnowledgeBase(home))
assert colors["knowledge/projects/trip"] == lint.lighten(colors["knowledge/areas/travel"]), colors
assert colors["inbox"] == lint.INBOX_ORANGE and "archives" not in lint.GRAPH_FILTER
expected = {("V5", "k/outside.kb.md"), ("V5", "k/missing.kb.md"), ("V42", "sub/CLAUDE.md"),
            ("V23", "k/a.md"), ("V45", "s/leak.md"), ("V46", "k/INDEX.md"),
            ("D7", "k/SYNTHESIS.md"), ("D7", "knowledge/areas/travel/SYNTHESIS.md"),
            ("V47", "knowledge/projects/lost/CONTEXT.md"), ("V48", "knowledge/projects/lost"),
            ("V48", "knowledge/areas/bare/CONTEXT.md"), ("V49", "knowledge/projects/lost/CONTEXT.md"),
            ("V49", "knowledge/archives/projects/old/CONTEXT.md")}
assert expected <= found, expected - found
# The root and the shelves owe no synthesis of their own.
assert not any(c == "D6" and (p == "." or p.startswith("knowledge/") and p.count("/") == 1) for c, p in found), found
kb = lint.KnowledgeBase(home)
names = sorted(b.name for b in lint.synthesis_children(kb, kb.root / "knowledge"))
assert names == ["bare", "big", "travel"], names
assert ("D6", "knowledge/areas/big") in found and ("D6", "hollow") not in found, found
assert lint.subtree_docs(kb, kb.root / "deep")
clean = ("AGENTS.md", "README.md", "BOOTSTRAP.md", "LICENSE", ".obsidian/app.json", "CLAUDE.md", "CONTEXT.md", "k/ok.kb.md", "k/page.kb.md", "s/clean.md",
         "s/ideas.md", "knowledge/projects/trip/CONTEXT.md", "knowledge/projects/trip",
         "knowledge/areas/travel/CONTEXT.md")
assert not any(p.startswith(("inbox/", "templates/", "development/")) or p in clean for _, p in found), found
assert not any(p == "knowledge/projects/trip/plan.md" and c != "V44" for c, p in found), found
v42 = {p for c, p in found if c == "V42"}
assert v42 == {"sub/CLAUDE.md", "s/AGENTS.md"}, v42
v53 = {p for c, p in found if c == "V53"}
assert v53 == {"knowledge/areas/travel/%s" % n for n in ("guide.md", "copy.md", "page.kb.md")}, v53

# --move: archive the project and the note it came from; every link follows, both ways.
lint.move(home, home / "inbox/day one.md", home / "knowledge/archives/notes/2026/day one.md")
lint.move(home, home / "knowledge/projects/trip", home / "knowledge/archives/projects/trip")
plan = (home / "knowledge/archives/projects/trip/plan.md").read_text(encoding="utf-8")
assert "  - ../../notes/2026/day one.md\n" in plan, plan
assert "    - target: ../../../../k/b2.md\n" in plan, plan
assert "](../../../areas/travel/CONTEXT.md)" in plan, plan
assert "area: ../../../areas/travel\n" in (home / "knowledge/archives/projects/trip/CONTEXT.md").read_text(encoding="utf-8")
assert "target: ../knowledge/archives/projects/trip/plan.md" in (home / "k/b2.md").read_text(encoding="utf-8")
assert (home / "knowledge/archives/notes/2026/day one.md").read_text(encoding="utf-8") == "a raw note\n"
after = {(f.code, f.path) for f in lint.run(home) if f.code in ("V5", "V22", "V23", "V43")}
assert after == {("V5", "k/outside.kb.md"), ("V5", "k/missing.kb.md"), ("V23", "k/a.md")}, after
# With Obsidian: V15 wants app.json, and --write-index writes the graph.
(home / ".obsidian").mkdir()
assert ("V15", ".obsidian/app.json") in {(f.code, f.path) for f in lint.run(home)}
(home / ".obsidian/app.json").write_text('{"useMarkdownLinks": true, "newLinkFormat": "relative"}', encoding="utf-8")
assert not any(f.code == "V15" for f in lint.run(home))
assert lint.write_graph(lint.KnowledgeBase(home)) and (home / ".obsidian/graph.json").is_file()
# D1 reads git: a scratch repo with controlled commit dates.
import os  # noqa: E402
import subprocess  # noqa: E402
repo = tmp / "repo"
D1_FILES = {
    "CONTEXT.md": "---\nlanguage: it\n---\n",
    "p/CONTEXT.md": "---\ndescription: p\n---\n",
    "p/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\n- [c](c/INDEX.md)\n\n## Changelog\n",
    "p/c/CONTEXT.md": "---\ndescription: c\n---\n",
    "p/c/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\nC says x.\n\n## Changelog\n\n- 1: created\n",
}


def commit(day, changes):
    for rel, text in changes.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8", newline="\n")
    stamp = "2026-01-%02dT12:00:00" % day
    env = dict(os.environ, GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp, GIT_AUTHOR_NAME="t",
               GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    for args in (["add", "-A"], ["commit", "-qm", "c%d" % day]):
        subprocess.run(["git", "-c", "core.autocrlf=false", *args], cwd=repo, env=env, check=True)


def d1():
    return {f.path for f in lint.run(repo, drift=True) if f.code == "D1"}


repo.mkdir()
subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
commit(1, D1_FILES)
assert d1() == set(), d1()
# A CONTEXT.md is not what a synthesis summarizes.
commit(2, {"p/CONTEXT.md": "---\ndescription: p, wider\n---\n", "p/c/CONTEXT.md": "---\ndescription: c2\n---\n"})
assert d1() == set(), d1()
# A child synthesis closed with only a version and a changelog line leaves its parent current.
commit(3, {"p/c/SYNTHESIS.md": D1_FILES["p/c/SYNTHESIS.md"].replace("version: 1", "version: 2")
           + "- 2: nessun contenuto cambiato\n"})
assert d1() == set(), d1()
# A changed body makes the parent stale.
commit(4, {"p/c/SYNTHESIS.md": D1_FILES["p/c/SYNTHESIS.md"].replace("x.", "y.")})
assert d1() == {"p/SYNTHESIS.md"}, d1()
# knowledge/ has neither INDEX.md nor CONTEXT.md, and D1 still reads its synthesis.
commit(5, {"knowledge/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\n- [a](areas/a/INDEX.md)\n\n## Changelog\n",
           "knowledge/areas/a/SYNTHESIS.md": "---\ntype: synthesis\nversion: 1\n---\n\nx\n\n## Changelog\n"})
assert d1() == {"p/SYNTHESIS.md"}, d1()
commit(6, {"knowledge/areas/a/SYNTHESIS.md": "---\ntype: synthesis\nversion: 2\n---\n\ny\n\n## Changelog\n"})
assert d1() == {"p/SYNTHESIS.md", "knowledge/SYNTHESIS.md"}, d1()
tmpdir.cleanup()
print("ok")