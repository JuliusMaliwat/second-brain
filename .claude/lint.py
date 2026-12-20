#!/usr/bin/env python3
"""lint: the validator for this home's knowledge contract (knowledge/AGENTS.md).

Decides every mechanical rule of the contract. Violations are true the instant a
file is written; drift means every file is valid and the home is out of sync.
Nothing here blocks: findings are reported, never written to a file.

Standard library only, so it runs on any machine with Python and no install step.

The root is the folder holding `.claude/`. Notes (`inbox/`, `knowledge/archives/notes/`) and the
daily template are never validated: notes are raw, and the user's alone.

Usage
  lint.py                     violations across the home
  lint.py --drift             violations plus the offline drift checks
  lint.py --paths a.md b.md   violations for named files only
  lint.py --hook              read a PostToolUse payload on stdin
  lint.py --write-index       write every INDEX.md, every `## Relations` section and,
                              when `.obsidian/` exists, the local Obsidian graph settings
  lint.py --json              machine-readable findings
  lint.py --move SRC DST      move a file or folder and rewrite every relative link
                              to, from and inside it

`INDEX.md`, the `## Relations` sections and `.obsidian/graph.json` are derived:
the check and the writer of each read a single definition (index_children,
relations_block). They and `--move` are the only things in this file that write.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import zlib
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parents[1]

STRUCTURAL = {"CLAUDE.md", "CONTEXT.md", "INDEX.md", "REGISTRY.md", "SYNTHESIS.md"}
# Instructions for agents and people, not knowledge: no frontmatter, upper-case names.
INSTRUCTIONS = {"AGENTS.md", "CLAUDE.md", "README.md", "BOOTSTRAP.md"}
# Raw notes and the daily template: never validated, never rewritten.
# The PARA shelves live under one folder, so the root reads inbox, knowledge, development.
KNOWLEDGE = "knowledge"
# The clones of the registered repos are code, not knowledge (development/AGENTS.md).
UNVALIDATED = {"inbox", KNOWLEDGE + "/archives/notes", "templates", "development/repos"}
NOTES_ROOTS = ("inbox", KNOWLEDGE + "/archives/notes")
SHELVES = {"projects", "areas", "resources", "archives"}
ANCHORS = ("INDEX.md", "CONTEXT.md", "AGENTS.md")
# A project's open actions: read by `review`, never summarized by a synthesis.
NEXT = "next.md"
# What a document in `knowledge/` can be; every `.kb.md` is a source, and nothing else is.
TYPES = ("note", "source", "artifact")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".bmp"}

INVERSES = {
    "depends-on": "required-by",
    "required-by": "depends-on",
    "elaborates": "elaborated-by",
    "elaborated-by": "elaborates",
    "summarizes": "summarized-by",
    "summarized-by": "summarizes",
    "supersedes": "superseded-by",
    "superseded-by": "supersedes",
    "references": "referenced-by",
    "referenced-by": "references",
    "alternative": "alternative",
    "related": "related",
}

POINTER_RE = re.compile(r"^\[[^\]\n]+\]\(([^)\s]+)\)$")
SNAKE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
WIKILINK_RE = re.compile(r"\[\[[^\]]+\]\]")
MDLINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
RELATIONS_START = "<!-- relations:start -->"
RELATIONS_END = "<!-- relations:end -->"
# Line-anchored: markers quoted inline in prose (knowledge/AGENTS.md) are not a block.
RELATIONS_RE = re.compile(r"\n*^" + re.escape(RELATIONS_START) + r"$.*?^"
                          + re.escape(RELATIONS_END) + r"$\n*", re.S | re.M)


# ─────────────────────────────────────────────────────────── frontmatter

class FrontmatterError(Exception):
    pass


def _strip_comment(text):
    """Remove a trailing # comment that is not inside quotes."""
    out, quote_ch = [], None
    for i, ch in enumerate(text):
        if quote_ch:
            out.append(ch)
            if ch == quote_ch and text[i - 1: i] != "\\":
                quote_ch = None
        elif ch in "\"'":
            quote_ch = ch
            out.append(ch)
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _scalar(text):
    text = _strip_comment(text).strip()
    if not text:
        return ""
    if text[0] == text[-1] and text[0] in "\"'" and len(text) > 1:
        return text[1:-1]
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_scalar(p) for p in _split_flow(inner)]
    return text


def _split_flow(text):
    parts, depth, quote_ch, cur = [], 0, None, []
    for ch in text:
        if quote_ch:
            cur.append(ch)
            if ch == quote_ch:
                quote_ch = None
        elif ch in "\"'":
            quote_ch = ch
            cur.append(ch)
        elif ch in "[{":
            depth += 1
            cur.append(ch)
        elif ch in "]}":
            depth -= 1
            cur.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def _indent_of(line):
    return len(line) - len(line.lstrip(" "))


def _parse_block(lines, i, indent):
    """Parse a mapping or sequence at the given indent. Returns (value, i)."""
    if i >= len(lines):
        return "", i
    if lines[i].lstrip().startswith("- "):
        return _parse_seq(lines, i, indent)
    return _parse_map(lines, i, indent)


def _parse_seq(lines, i, indent):
    items = []
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if _indent_of(line) != indent or not line.lstrip().startswith("- "):
            break
        rest = line.lstrip()[2:]
        if ":" in rest and not rest.lstrip().startswith(("\"", "'")):
            # a mapping whose first key sits on the dash line
            item_indent = _indent_of(line) + 2
            synthetic = [" " * item_indent + rest]
            i += 1
            while i < len(lines):
                nxt = lines[i]
                if not nxt.strip():
                    i += 1
                    continue
                if _indent_of(nxt) < item_indent or nxt.lstrip().startswith("- "):
                    break
                synthetic.append(nxt)
                i += 1
            value, _ = _parse_map(synthetic, 0, item_indent)
            items.append(value)
        else:
            items.append(_scalar(rest))
            i += 1
    return items, i


def _parse_map(lines, i, indent):
    data = {}
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        cur = _indent_of(line)
        if cur < indent:
            break
        if cur > indent:
            raise FrontmatterError("unexpected indentation at line %d" % (i + 1))
        if line.lstrip().startswith("- "):
            break
        key, sep, rest = line.strip().partition(":")
        if not sep:
            raise FrontmatterError("line %d is not a key" % (i + 1))
        key = key.strip()
        rest = _strip_comment(rest).strip()
        if rest:
            data[key] = _scalar(rest)
            i += 1
            continue
        # nested block: find the child indent
        j = i + 1
        while j < len(lines) and not lines[j].strip():
            j += 1
        if j >= len(lines):
            data[key] = ""
            return data, j
        child = _indent_of(lines[j])
        if child <= indent and not lines[j].lstrip().startswith("- "):
            data[key] = ""
            i += 1
            continue
        if lines[j].lstrip().startswith("- ") and child <= indent:
            child = indent  # a sequence may sit at the parent's indent
        value, i = _parse_block(lines, j, child)
        data[key] = value
    return data, i


def parse_frontmatter(text):
    """Return (data, body, error). data is None when there is no frontmatter."""
    if not text.startswith("---"):
        return None, text, None
    lines = text.split("\n")
    if lines[0].strip() != "---":
        return None, text, None
    for n in range(1, len(lines)):
        if lines[n].strip() == "---":
            block = lines[1:n]
            body = "\n".join(lines[n + 1:])
            try:
                data, _ = _parse_map(block, 0, 0)
            except FrontmatterError as exc:
                return None, body, str(exc)
            return data, body, None
    return None, text, "frontmatter is opened and never closed"


def walk_keys(data, prefix=""):
    """Yield (dotted_path, key) for every key in a nested structure."""
    if isinstance(data, dict):
        for key, value in data.items():
            path = "%s.%s" % (prefix, key) if prefix else key
            yield path, key
            yield from walk_keys(value, path)
    elif isinstance(data, list):
        for item in data:
            yield from walk_keys(item, prefix)


# ─────────────────────────────────────────────────────────────── model

class Finding:
    def __init__(self, code, path, message, line=None):
        self.code = code
        self.path = path
        self.message = message
        self.line = line

    @property
    def kind(self):
        return "violation" if self.code.startswith("V") else "drift"

    def __str__(self):
        where = self.path if self.line is None else "%s:%d" % (self.path, self.line)
        return "%-4s %s  %s" % (self.code, where, self.message)

    def as_dict(self):
        return {"code": self.code, "kind": self.kind, "path": self.path,
                "line": self.line, "message": self.message}


class Document:
    def __init__(self, root, path):
        self.path = path
        self.rel = path.relative_to(root).as_posix()
        self.name = path.name
        self.raw = path.read_text(encoding="utf-8", errors="replace")
        self.data, self.body, self.fm_error = parse_frontmatter(self.raw)
        self.fm = self.data if isinstance(self.data, dict) else {}

    @property
    def is_structural(self):
        return self.name in STRUCTURAL

    @property
    def is_ingested(self):
        return self.name.endswith(".kb.md")

    def get(self, key, default=None):
        return self.fm.get(key, default)


class KnowledgeBase:
    def __init__(self, root):
        self.root = root.resolve()
        # Their AGENTS.md maps them: no INDEX.md, and no CONTEXT.md needed to count as a folder.
        self.mapped = (self.root, self.root / KNOWLEDGE)
        self.docs = []
        self.other_files = []
        self.folders = []
        self._scan()
        self.by_rel = {d.rel: d for d in self.docs}

    def _scan(self):
        knowledge = self.root / KNOWLEDGE
        for dirpath, dirnames, filenames in os.walk(self.root):
            here = Path(dirpath)
            dirnames[:] = sorted(d for d in dirnames if not d.startswith(".")
                                 and not is_unvalidated(self.root, here / d))
            if "INDEX.md" in filenames or "CONTEXT.md" in filenames or here in self.mapped \
                    or (here.parent == knowledge and here.name in SHELVES):
                self.folders.append(here)
            for name in sorted(filenames):
                if name.startswith("."):
                    continue
                path = here / name
                if name.endswith(".md"):
                    self.docs.append(Document(self.root, path))
                else:
                    self.other_files.append(path)

    def folder_of(self, path):
        """The nearest enclosing knowledge folder."""
        folder = path.parent if path.is_file() else path
        while True:
            if folder in self.folders or folder == self.root:
                return folder
            folder = folder.parent

    def resolve(self, doc, target):
        """Resolve a relative target against a document. Returns (path, escapes)."""
        clean = unquote(target.split("#", 1)[0].strip())
        if not clean:
            return None, False
        candidate = (doc.path.parent / clean).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError:
            return candidate, True
        return candidate, False


def is_unvalidated(root, path):
    rel = path.relative_to(root).as_posix()
    return any(rel == u or rel.startswith(u + "/") for u in UNVALIDATED)


def para(kb, folder):
    """A folder's PARA kind, read from its path: project, area, resource, archived or None."""
    try:
        parts = folder.relative_to(kb.root / KNOWLEDGE).parts
    except ValueError:
        return None
    if len(parts) == 2 and parts[0] in ("projects", "resources"):
        return parts[0][:-1]
    if len(parts) >= 2 and parts[0] == "areas":
        return "area"
    if len(parts) == 3 and parts[0] == "archives" and parts[1] in ("projects", "areas", "resources"):
        return "archived"
    return None


def project_area(kb, project):
    """The folder a project's `area` points at, or None when it declares none."""
    context = kb.by_rel.get((project / "CONTEXT.md").relative_to(kb.root).as_posix())
    value = str(context.get("area") or "").strip() if context else ""
    return (project / unquote(value)).resolve() if value else None


def area_projects(kb, area):
    """The active projects whose `area` is this folder."""
    return [p for p in kb.folders if para(kb, p) == "project" and project_area(kb, p) == area.resolve()]


def is_external(target):
    return bool(re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target)) or target.startswith("//")


def is_asset_folder(folder, root):
    """A folder holding a document's images and no markdown of its own.

    Its images belong to the document beside it, which is why they are allowed
    there at all, and why neither they nor the folder are indexed.
    """
    if folder == root:
        return False
    files = [p for p in folder.iterdir() if p.is_file()]
    return bool(files) and not any(p.suffix == ".md" for p in files)


def neutralize(text):
    """Blank out fenced blocks and inline code, keeping every line in place.

    A document may quote what it forbids: the contract explains the wikilink ban
    by writing one in backticks. Prose is checked, examples are not.
    """
    return INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), strip_fences(text))


def strip_fences(body):
    """Blank out fenced code blocks so links inside them are not scanned."""
    out, fence = [], None
    for line in body.split("\n"):
        match = FENCE_RE.match(line)
        if fence:
            out.append("")
            if match and line.strip().startswith(fence):
                fence = None
            continue
        if match:
            fence = match.group(1)
            out.append("")
            continue
        out.append(line)
    return "\n".join(out)


def as_list(value):
    if value is None or value == "":
        return []
    if isinstance(value, list):
        return value
    return [value]


# ─────────────────────────────────────────────────────────── violations

def check_instructions(doc, findings):
    # V42  a CLAUDE.md is a one-line pointer to the AGENTS.md beside it, and every AGENTS.md
    # has one: Claude Code loads only CLAUDE.md on its own
    if doc.name == "AGENTS.md" and not (doc.path.parent / "CLAUDE.md").exists():
        findings.append(Finding("V42", doc.rel, "no `CLAUDE.md` beside it, with the one line `@AGENTS.md`"))
    if doc.name == "CLAUDE.md" and doc.raw.strip() != "@AGENTS.md":
        findings.append(Finding("V42", doc.rel, "`CLAUDE.md` is not the one line `@AGENTS.md`"))


def check_forbidden(kb, doc, findings):
    # V45  an artifact names none of its folder's `forbidden_terms`
    if doc.get("type") != "artifact":
        return
    context = kb.by_rel.get((kb.folder_of(doc.path) / "CONTEXT.md").relative_to(kb.root).as_posix())
    # The generated relations list file paths, which are never published.
    text = (str(doc.get("title") or "") + "\n" + RELATIONS_RE.sub("\n", doc.body)).casefold()
    for term in as_list(context.get("forbidden_terms") if context else None):
        if str(term).casefold() in text:
            findings.append(Finding("V45", doc.rel, "names `%s`, a forbidden term of its folder" % term))


def check_resource(doc, findings):
    """V5: `resource` names the original, which the home never keeps: a page is its URL
    (bare or `[display name](url)`), a file is plain text. A relative path is an error."""
    value = str(doc.get("resource") or "")
    match = POINTER_RE.match(value)
    if match and not is_external(match.group(1)):
        findings.append(Finding("V5", doc.rel, "`resource` is a relative path; a file is plain text, "
                                "a page is a URL: %s" % value))


def check_type(doc, findings):
    """V53: `type` is closed in `knowledge/`. A missing one is V1's."""
    value = doc.get("type")
    if not value or not doc.rel.startswith(KNOWLEDGE + "/") or doc.name in ("CONTEXT.md", "INDEX.md"):
        return
    fixed = {"SYNTHESIS.md": "synthesis", NEXT: "next"}.get(doc.name)
    allowed = (fixed,) if fixed else ("source",) if doc.is_ingested else tuple(x for x in TYPES if x != "source")
    if value not in allowed:
        findings.append(Finding("V53", doc.rel, "`type: %s`; here it is %s" % (value, " or ".join(allowed))))


def check_frontmatter(kb, doc, findings):
    if doc.fm_error:
        findings.append(Finding("V1", doc.rel, "frontmatter does not parse: %s" % doc.fm_error))
        return
    if doc.data is None:
        findings.append(Finding("V1", doc.rel, "no frontmatter block; every .md file has one"))
        return

    # V9  every key snake_case
    for dotted, key in walk_keys(doc.fm):
        if not SNAKE_RE.match(key):
            findings.append(Finding("V9", doc.rel, "frontmatter key `%s` is not snake_case" % dotted))

    # V1  type on every knowledge document
    if not doc.is_structural and not doc.get("type"):
        findings.append(Finding("V1", doc.rel, "knowledge document with no `type`"))

    check_type(doc, findings)

    # V2  resource on every ingested document
    if doc.is_ingested and not doc.get("resource"):
        findings.append(Finding("V2", doc.rel, "`*.kb.md` with no `resource`"))

    check_resource(doc, findings)

    # V6  corrections come in pairs
    has_by, has_at = bool(doc.get("corrected_by")), bool(doc.get("corrected_at"))
    if has_by != has_at:
        missing = "corrected_by" if has_at else "corrected_at"
        findings.append(Finding("V6", doc.rel, "`%s` is missing; the pair records one edit" % missing))

    # V4  the root binds the default content language
    if doc.rel == "CONTEXT.md" and not doc.get("language"):
        findings.append(Finding("V4", doc.rel, "root `CONTEXT.md` is missing `language`"))

    # V36 / V37  versioning
    if doc.get("version") and not re.search(r"^##\s+Changelog\s*$", doc.body, re.M):
        findings.append(Finding("V36", doc.rel, "`version` present with no `## Changelog` section"))
    if doc.name == "SYNTHESIS.md" and not doc.get("version"):
        findings.append(Finding("V37", doc.rel, "`SYNTHESIS.md` with no `version`"))


def check_filename(doc, findings):
    # V11  kebab-case, excluding the structural and instruction files
    if doc.is_structural or doc.name in INSTRUCTIONS:
        return
    stem = doc.name[:-3]
    if stem.endswith(".kb"):
        stem = stem[:-3]
    if not KEBAB_RE.match(stem):
        findings.append(Finding("V11", doc.rel, "filename is not kebab-case"))


def check_links(kb, doc, findings):
    body = neutralize(doc.body)

    # V21  wikilinks anywhere, frontmatter included
    for offset, line in enumerate(neutralize(doc.raw).split("\n"), start=1):
        if WIKILINK_RE.search(line):
            findings.append(Finding("V21", doc.rel, "`[[wikilink]]`; internal links are "
                                    "relative paths", line=offset))

    targets = []
    body_offset = len(doc.raw.split("\n")) - len(body.split("\n"))
    for offset, line in enumerate(body.split("\n"), start=1):
        for match in MDLINK_RE.finditer(line):
            targets.append((match.group(1), offset + body_offset))

    links = doc.fm.get("links") if isinstance(doc.fm.get("links"), dict) else {}
    for direction in ("forward", "backward"):
        for entry in as_list(links.get(direction)):
            if isinstance(entry, dict) and entry.get("target"):
                targets.append((str(entry["target"]), None))

    for target, line in targets:
        if is_external(target) or target.startswith("#"):
            continue
        resolved, escapes = kb.resolve(doc, target)
        if escapes:
            findings.append(Finding("V25", doc.rel, "relative path escapes the home: %s"
                                    % target, line=line))
        elif resolved is not None and not resolved.exists():
            findings.append(Finding("V22", doc.rel, "link target does not resolve: %s"
                                    % target, line=line))


def check_derived_from(kb, doc, findings):
    # V43  `derived_from` cites notes only, and each one exists
    notes = [kb.root / n for n in NOTES_ROOTS]
    for target in as_list(doc.get("derived_from")):
        path = (doc.path.parent / unquote(str(target))).resolve()
        if not any(path.is_relative_to(n) for n in notes):
            findings.append(Finding("V43", doc.rel, "`derived_from` is not a note under `inbox/` or "
                                    "`knowledge/archives/notes/`; external material is a `.kb.md`: %s" % target))
        elif not path.is_file():
            findings.append(Finding("V43", doc.rel, "`derived_from` does not resolve: %s" % target))


def check_reciprocity(kb, findings):
    """V23 and V24: every forward link has its inverse, and custom rels declare one."""
    custom_pairs = {}

    def entries(doc, direction):
        links = doc.fm.get("links") if isinstance(doc.fm.get("links"), dict) else {}
        for entry in as_list(links.get(direction)):
            if isinstance(entry, dict) and entry.get("target"):
                resolved, escapes = kb.resolve(doc, str(entry["target"]))
                if resolved is None or escapes or not resolved.exists():
                    continue
                yield resolved.relative_to(kb.root).as_posix(), entry.get("rel", "")

    for doc in kb.docs:
        for direction, opposite in (("forward", "backward"), ("backward", "forward")):
            for target_rel, rel in entries(doc, direction):
                target = kb.by_rel.get(target_rel)
                if target is None:
                    continue
                back = [(t, r) for t, r in entries(target, opposite) if t == doc.rel]
                if not back:
                    findings.append(Finding(
                        "V23", doc.rel,
                        "`links.%s` to %s has no inverse `links.%s` in the target"
                        % (direction, target_rel, opposite)))
                    if rel and rel not in INVERSES:
                        findings.append(Finding(
                            "V24", doc.rel, "custom `rel: %s` with no declared inverse" % rel))
                    continue
                if not rel:
                    continue
                observed = back[0][1]
                if rel in INVERSES:
                    if direction == "forward" and observed and observed != INVERSES[rel]:
                        findings.append(Finding(
                            "V23", doc.rel,
                            "`rel: %s` should pair with `%s`, and the target says `%s`"
                            % (rel, INVERSES[rel], observed)))
                elif direction == "forward":
                    if not observed:
                        findings.append(Finding("V24", doc.rel,
                                                "custom `rel: %s` with no declared inverse" % rel))
                    elif custom_pairs.setdefault(rel, observed) != observed:
                        findings.append(Finding(
                            "V24", doc.rel,
                            "custom `rel: %s` is used with two different inverses, `%s` and `%s`"
                            % (rel, custom_pairs[rel], observed)))


def check_files_and_folders(kb, findings):
    root = kb.root

    # V12  non-md files outside a dot folder or an asset folder
    for path in kb.other_files:
        if path == root / "LICENSE":
            continue
        if is_asset_folder(path.parent, root) and path.suffix.lower() in IMAGE_SUFFIXES:
            continue
        findings.append(Finding("V12", path.relative_to(root).as_posix(), "non-md file outside "
                                "a dot folder or an asset folder beside its document"))

    # V13  line endings
    gitattributes = root / ".gitattributes"
    if not gitattributes.exists():
        findings.append(Finding("V13", ".gitattributes", "absent"))
    elif "* text=auto eol=lf" not in gitattributes.read_text(encoding="utf-8", errors="replace"):
        findings.append(Finding("V13", ".gitattributes", "does not set `* text=auto eol=lf`"))

    # V14  renders and one person's Obsidian layout stay out of git
    gitignore = root / ".gitignore"
    if not gitignore.exists():
        findings.append(Finding("V14", ".gitignore", "absent"))
    else:
        text = gitignore.read_text(encoding="utf-8", errors="replace")
        for needed in (".out/", ".obsidian/workspace.json"):
            if needed not in text:
                findings.append(Finding("V14", ".gitignore", "does not exclude `%s`" % needed))

    # V15  the link format arrives with the clone, for a home that uses Obsidian
    app = root / ".obsidian" / "app.json"
    if (root / ".obsidian").is_dir() and not app.exists():
        findings.append(Finding("V15", ".obsidian/app.json", "absent; the link format has to "
                                "arrive with every clone"))
    elif app.exists():
        try:
            settings = json.loads(app.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            findings.append(Finding("V15", ".obsidian/app.json", "does not parse: %s" % exc))
        else:
            if settings.get("useMarkdownLinks") is not True:
                findings.append(Finding("V15", ".obsidian/app.json",
                                        "does not set `useMarkdownLinks: true`"))
            if settings.get("newLinkFormat") != "relative":
                findings.append(Finding("V15", ".obsidian/app.json",
                                        "does not set `newLinkFormat: \"relative\"`"))


def check_para(kb, findings):
    """V47 to V49: what a folder owes for the PARA shelf it sits on."""
    areas = kb.root / KNOWLEDGE / "areas"
    for folder in kb.folders:
        kind = para(kb, folder)
        if not kind:
            continue
        rel = folder.relative_to(kb.root).as_posix()
        context = kb.by_rel.get(rel + "/CONTEXT.md")
        if context is None:
            findings.append(Finding("V47", rel, "a %s folder with no `CONTEXT.md`" % kind))
            continue
        # V47  every project has an area, and it exists
        if kind == "project":
            area = project_area(kb, folder)
            if area is None:
                findings.append(Finding("V47", context.rel, "a project with no `area`"))
            elif not (area.is_dir() and area.is_relative_to(areas) and area != areas):
                findings.append(Finding("V47", context.rel, "`area` is not a folder under `knowledge/areas/`: %s"
                                        % context.get("area")))
        # V48  a project says when it is done and what is next; an area, its standard
        section = {"project": "Done when", "area": "Standard"}.get(kind)
        if section and not re.search(r"^##\s+%s\s*$" % section, context.body, re.M):
            findings.append(Finding("V48", context.rel, "no `## %s` section" % section))
        if kind == "project" and not (folder / NEXT).is_file():
            findings.append(Finding("V48", rel, "a project with no `next.md`"))
        # V49  dates are YYYY-MM-DD, and an archived project says when
        for key in ("due", "archived"):
            value = str(context.get(key) or "")
            if value and not DATE_RE.match(value):
                findings.append(Finding("V49", context.rel, "`%s: %s` is not YYYY-MM-DD" % (key, value)))
            elif key == "archived" and kind == "archived" and not value:
                findings.append(Finding("V49", context.rel, "archived with no `archived` date"))


# ──────────────────────────────────────────────────────────────── index

class IndexEntry:
    """One line a folder's INDEX.md owes, and everything that line says."""

    def __init__(self, path, description, base=""):
        self.path = path
        self.description = description
        self.base = base  # the way out to an entry outside the folder: an area's projects
        self.is_folder = path.is_dir()
        self.name = path.name

    @property
    def display(self):
        return self.name + "/" if self.is_folder else self.name

    @property
    def target(self):
        """A folder's line points at a file inside it.

        Obsidian cannot open a link to a folder: clicking `[cv/](cv/)` creates an
        empty `cv.md` at the vault root. GitHub opens the file just as well.
        """
        if self.is_folder:
            for name in ANCHORS:
                if (self.path / name).exists():
                    return "%s%s/%s" % (self.base, quote(self.name), name)
        return self.base + quote(self.display)

    @property
    def line(self):
        said = ": " + self.description if self.description else ""
        return "- [%s](%s)%s" % (self.display, self.target, said)


def describe(kb, path):
    """The one line an entry carries: `description`, else `title`, of the entry
    itself or, for a folder, of its `CONTEXT.md`. Nothing is invented."""
    rel = (path / "CONTEXT.md" if path.is_dir() else path).relative_to(kb.root).as_posix()
    doc = kb.by_rel.get(rel)
    if doc is None:
        return ""
    for key in ("description", "title"):
        value = str(doc.get(key) or "").strip()
        if value:
            return value
    return ""


def project_line(kb, project, with_area):
    """What a project's line says: its area in the dashboard, or `project` in an area's
    index, then its due date and its description."""
    area = project_area(kb, project)
    context = kb.by_rel.get((project / "CONTEXT.md").relative_to(kb.root).as_posix())
    due = str(context.get("due") or "") if context else ""
    areas = kb.root / KNOWLEDGE / "areas"
    parts = [] if with_area else ["project"]
    if with_area and area is not None and area.is_relative_to(areas):
        parts.append("area " + area.relative_to(areas).as_posix())
    if due:
        parts.append("due " + due)
    return ", ".join(parts + [p for p in (describe(kb, project),) if p])


def index_children(kb, folder):
    """Every child of a folder its INDEX.md owes a line, in name order, then an
    area's active projects.

    One definition, read by V17 and by the writer, so the two cannot drift.
    """
    entries = []
    # Case-insensitive, so Windows (whose paths compare that way) and Linux agree.
    for child in sorted(folder.iterdir(), key=lambda c: (c.name.lower(), c.name)):
        if child.name.startswith("."):
            continue
        if child.is_file():
            if child.name in STRUCTURAL or not child.name.endswith(".md"):
                continue
        elif is_asset_folder(child, kb.root):
            continue
        elif is_unvalidated(kb.root, child) and not any((child / n).exists() for n in ANCHORS):
            continue  # raw notes and the template: nothing in them to open from an index
        is_project = para(kb, child) == "project"
        entries.append(IndexEntry(child, project_line(kb, child, True) if is_project
                                  else describe(kb, child)))
    if para(kb, folder) == "area":
        for project in area_projects(kb, folder):
            base = os.path.relpath(project.parent, folder).replace(os.sep, "/") + "/"
            entries.append(IndexEntry(project, project_line(kb, project, False), base))
    return entries


def index_text(kb, folder):
    """What this folder's INDEX.md says, derived whole, with an empty frontmatter."""
    lines = ["---", "---", "", "# Index", ""]
    lines += [entry.line for entry in index_children(kb, folder)]
    return "\n".join(lines).rstrip("\n") + "\n"


def write_index(kb, folders=None):
    """Write the INDEX.md of every folder, creating a missing one, and return what moved.

    Writes LF, as `.gitattributes` says, so Windows and Obsidian agree byte for byte.
    """
    wanted = None if folders is None else {Path(f).resolve() for f in folders}
    changed = []
    owed = [b for b in kb.folders if b not in kb.mapped]
    # Missing ones first: a parent's line points at its child's INDEX.md only once it exists.
    for folder in owed:
        if not (folder / "INDEX.md").exists() and (wanted is None or folder.resolve() in wanted):
            (folder / "INDEX.md").write_bytes(b"---\n---\n")
    for folder in owed:
        index_path = folder / "INDEX.md"
        if wanted is not None and folder.resolve() not in wanted:
            continue
        text = index_text(kb, folder)
        if index_path.exists() and index_path.read_text(encoding="utf-8", errors="replace") == text:
            continue
        index_path.write_bytes(text.encode("utf-8"))
        changed.append(index_path)
    return changed


def check_index(kb, findings):
    """V17, V18 and V46: INDEX.md against the filesystem, save the root's and `knowledge/`'s."""
    for folder in kb.folders:
        if folder in kb.mapped:
            continue
        index_path = folder / "INDEX.md"
        if not index_path.exists():
            # V46  every folder has its INDEX.md; `--write-index` creates it
            findings.append(Finding("V46", index_path.relative_to(kb.root).as_posix(),
                                    "is missing; run `--write-index`"))
            continue
        rel_index = index_path.relative_to(kb.root).as_posix()
        text = strip_fences(index_path.read_text(encoding="utf-8", errors="replace"))
        mentioned = {m.group(1).split("#")[0].strip().rstrip("/") for m in MDLINK_RE.finditer(text)}
        mentioned |= {Path(m).name for m in list(mentioned)}

        def is_mentioned(name):
            return name in mentioned or re.search(re.escape(name), text) is not None

        # V18  a dot folder that found its way in
        for child in sorted(folder.iterdir()):
            if child.name.startswith(".") and is_mentioned(child.name):
                findings.append(Finding("V18", rel_index, "lists the dot folder `%s`" % child.name))

        for entry in index_children(kb, folder):
            if not is_mentioned(entry.name):
                findings.append(Finding("V17", rel_index, "omits `%s`" % entry.name))


# ──────────────────────────────────────────────────────────── relations

def relations_block(kb, doc):
    """The `## Relations` section a document owes, or "" when it has no relations.

    Obsidian draws only body links, so the frontmatter's forward links and
    `derived_from` are projected here. The frontmatter stays the source.
    """
    if doc.is_structural or doc.name in INSTRUCTIONS or doc.data is None:
        return ""
    links = doc.fm.get("links") if isinstance(doc.fm.get("links"), dict) else {}
    rows = []
    for entry in as_list(links.get("forward")):
        if isinstance(entry, dict) and entry.get("target"):
            target = str(entry["target"])
            resolved, _ = kb.resolve(doc, target)
            label = resolved.name if resolved else target
            if resolved is not None and resolved.exists():
                other = kb.by_rel.get(resolved.relative_to(kb.root).as_posix())
                label = str(other.get("title") or label) if other else label
            rows.append("- %s: [%s](%s)" % (entry.get("rel") or "related", label,
                                            quote(target, safe="/#.-_~")))
    for target in as_list(doc.get("derived_from")):
        name = Path(str(target)).name
        rows.append("- derived from: [%s](%s)" % (name[:-3] if name.endswith(".md") else name,
                                                  quote(str(target), safe="/#.-_~")))
    if not rows:
        return ""
    return "\n".join([RELATIONS_START, "## Relations", ""] + rows + [RELATIONS_END])


def current_relations(doc):
    match = RELATIONS_RE.search(doc.raw)
    return match.group(0).strip("\n") if match else ""


def write_relations(kb):
    """Rewrite the `## Relations` section at the end of every document that drifted."""
    changed = []
    for doc in kb.docs:
        block = relations_block(kb, doc)
        if current_relations(doc) == block:
            continue
        text = RELATIONS_RE.sub("\n", doc.raw).rstrip("\n") + "\n"
        if block:
            text += "\n" + block + "\n"
        doc.path.write_bytes(text.encode("utf-8"))
        changed.append(doc.path)
    return changed


def check_relations(kb, doc, findings):
    # V44  the `## Relations` section says what the frontmatter says
    if current_relations(doc) != relations_block(kb, doc):
        findings.append(Finding("V44", doc.rel, "the `## Relations` section does not match the "
                                "frontmatter; run `python .claude/lint.py --write-index`"))


# ──────────────────────────────────────────────────────────────── graph

# Nine distinct colors for areas; the inbox's orange is not among them, so an orange
# dot is always a note waiting for ingest. Resources take a muted family.
PALETTE = [0x4E79A7, 0xE15759, 0x76B7B2, 0x59A14F,
           0xEDC948, 0xB07AA1, 0xFF9DA7, 0x9C755F, 0x17BECF]
MUTED = [0x8C9BAA, 0xA39E93, 0x9AA593, 0xA593A0, 0x93A3A5]
INBOX_ORANGE = 0xF28E2B
# The global graph shows what is alive: archives stay out, a local graph still reaches them.
GRAPH_FILTER = (r"path:/^(inbox|knowledge\/(projects|areas|resources))\// "
                r"-file:/^(AGENTS|CLAUDE|CONTEXT|INDEX|SYNTHESIS|README)\.md$/")


def lighten(rgb):
    channels = [(rgb >> shift) & 0xFF for shift in (16, 8, 0)]
    r, g, b = (c + (255 - c) * 45 // 100 for c in channels)
    return (r << 16) | (g << 8) | b


def slot_colors(names, palette):
    """{name: rgb}. A name keeps its color when another is born: crc32 of the name picks
    a slot, a taken slot passes to the next free one, names taken in order."""
    colors, taken = {}, set()
    for name in sorted(names):
        slot = zlib.crc32(name.encode("utf-8")) % len(palette)
        # ponytail: past len(palette) names colors repeat; add palette entries then.
        for step in range(len(palette)):
            if (slot + step) % len(palette) not in taken:
                slot = (slot + step) % len(palette)
                break
        taken.add(slot)
        colors[name] = palette[slot]
    return colors


def folder_colors(kb):
    """{folder relative to the root: rgb}. A top-level area takes a palette color, a
    nested area is its parent lighter, a project is its area lighter, a resource is
    muted, the inbox is orange."""
    def under(shelf):
        top = kb.root / KNOWLEDGE / shelf
        return sorted(b.relative_to(top).as_posix() for b in kb.folders
                      if b != top and b.is_relative_to(top))
    a, p, r = (KNOWLEDGE + "/" + s + "/" for s in ("areas", "projects", "resources"))
    areas = under("areas")
    top = slot_colors([x for x in areas if "/" not in x], PALETTE)
    colors = {}
    for rel in areas:
        colors[a + rel] = top.get(rel) or lighten(colors[a + rel.rsplit("/", 1)[0]])
    for rel in under("projects"):
        area = project_area(kb, kb.root / p / rel)
        key = area.relative_to(kb.root).as_posix() if area and area.is_relative_to(kb.root) else ""
        if key in colors:
            colors[p + rel] = lighten(colors[key])
    for rel, rgb in slot_colors([x for x in under("resources") if "/" not in x], MUTED).items():
        colors[r + rel] = rgb
    colors["inbox"] = INBOX_ORANGE
    return colors


def graph_settings(kb):
    colors = folder_colors(kb)
    # Obsidian applies the first group that matches: deeper folders first.
    order = sorted(colors, key=lambda rel: (-rel.count("/"), rel))
    groups = [{"query": r"path:/^%s\//" % rel.replace("/", r"\/"),
               "color": {"a": 1, "rgb": colors[rel]}} for rel in order]
    return {"search": GRAPH_FILTER, "colorGroups": groups,
            "showOrphans": True, "showArrow": False}


def write_graph(kb):
    """Merge the derived settings into the local, untracked `.obsidian/graph.json`,
    keeping zoom and forces. Returns the path if it changed."""
    path = kb.root / ".obsidian" / "graph.json"
    if not path.parent.is_dir():
        return None  # no Obsidian, no graph
    try:
        current = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        current = {}
    merged = dict(current, **graph_settings(kb))
    if merged == current:
        return None
    path.write_bytes((json.dumps(merged, indent=2) + "\n").encode("utf-8"))
    return path


# ──────────────────────────────────────────────────────────────── drift

def git_last_commit(root, path):
    try:
        out = subprocess.run(
            # Local time for all: ISO strings compare correctly only within one offset.
            ["git", "log", "-1", "--date=iso-strict-local", "--format=%cd", "--", str(path)],
            cwd=str(root), capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip() or None


def git_out(root, *args):
    try:
        out = subprocess.run(["git", *args], cwd=str(root), capture_output=True,
                             encoding="utf-8", errors="replace", timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def changelog_only(root, since, path):
    """True when `path` differs from its version at the last commit of `since` only in
    its `version` line and its `## Changelog` section."""
    sha = (git_out(root, "log", "-1", "--format=%H", "--", str(since)) or "").strip()
    rel = path.relative_to(root).as_posix()

    def body(rev):
        text = git_out(root, "show", "%s:%s" % (rev, rel))
        if text is None:
            return None
        return [line for line in text.split("\n## Changelog")[0].splitlines()
                if not line.startswith("version:")]

    old = body(sha) if sha else None
    return old is not None and old == body("HEAD")


def check_drift(kb, findings):
    root = kb.root

    # D1  a synthesis older than what it abstracts. Never filesystem mtime: a
    # fresh clone stamps every file with the checkout time. Instructions and the
    # derived INDEX.md are not knowledge; a new child folder is D7's.
    for folder in kb.folders:
        synthesis = folder / "SYNTHESIS.md"
        if not synthesis.exists():
            continue
        own = git_last_commit(root, synthesis)
        if own is None:
            continue
        newest, newest_path = None, None
        for child in folder.rglob("*.md"):
            parts = child.relative_to(root).parts
            if child == synthesis or is_unvalidated(root, child) or any(p.startswith(".") for p in parts):
                continue
            # Development specs evolve the home's repos; no synthesis abstracts them.
            if parts[0] == "development":
                continue
            # CONTEXT.md is why the folder exists, which a synthesis does not summarize.
            if child.name in INSTRUCTIONS or child.name in ("INDEX.md", NEXT, "CONTEXT.md"):
                continue
            if kb.folder_of(child) != folder and child.name != "SYNTHESIS.md":
                continue
            stamp = git_last_commit(root, child)
            # A child synthesis closed with only a changelog line would cascade up to the top.
            if stamp and stamp > own and child.name == "SYNTHESIS.md" \
                    and changelog_only(root, synthesis, child):
                continue
            if stamp and (newest is None or stamp > newest):
                newest, newest_path = stamp, child.relative_to(root).as_posix()
        if newest and newest > own:
            findings.append(Finding("D1", synthesis.relative_to(root).as_posix(),
                                    "last committed %s, and %s changed at %s"
                                    % (own, newest_path, newest)))

    # D6  a folder that has outgrown having no synthesis. `knowledge/`'s synthesis reads
    # through the shelves, so neither they nor the root owe one here.
    for folder in kb.folders:
        if folder == root \
                or (folder.parent == root / KNOWLEDGE and folder.name in SHELVES) \
                or (folder / "SYNTHESIS.md").exists():
            continue
        rel = folder.relative_to(root).as_posix() or "."
        docs = subtree_docs(kb, folder)
        with_synthesis = [b.name for b in synthesis_children(kb, folder)
                          if (b / "SYNTHESIS.md").exists()]
        if with_synthesis:
            findings.append(Finding("D6", rel, "the child folder `%s` has a `SYNTHESIS.md` and "
                                    "this one does not, which breaks the chain a parent synthesis "
                                    "reads" % with_synthesis[0]))
        elif docs >= 5:
            findings.append(Finding("D6", rel, "%d knowledge documents in its subtree and no `SYNTHESIS.md`"
                                    % docs))

    # D7  a synthesis that leaves out a child folder: whoever stops at it never
    # learns the child exists.
    for folder in kb.folders:
        synthesis = folder / "SYNTHESIS.md"
        if not synthesis.exists():
            continue
        text = strip_fences(synthesis.read_text(encoding="utf-8", errors="replace"))
        linked = [(folder / unquote(m.group(1).split("#")[0])).resolve()
                  for m in MDLINK_RE.finditer(text) if not is_external(m.group(1))]
        for child in synthesis_children(kb, folder):
            if not any(t.is_relative_to(child.resolve()) for t in linked):
                findings.append(Finding("D7", synthesis.relative_to(root).as_posix(),
                                        "does not link the child folder `%s`" % child.name))

    # D20  work the remote does not hold. Silent wherever git cannot answer.
    unsent = git_unsent(root)
    if unsent:
        ahead, dirty = unsent
        if ahead:
            findings.append(Finding("D20", ".", "%d commit%s the remote does not hold"
                                    % (ahead, "" if ahead == 1 else "s")))
        if dirty:
            findings.append(Finding("D20", ".", "%d uncommitted change%s in the working copy"
                                    % (dirty, "" if dirty == 1 else "s")))


def synthesis_children(kb, folder):
    """What a folder's SYNTHESIS.md covers: its child folders; for `knowledge/`, the areas
    and resources seen through their shelves, never archives; for an area, also its
    active projects."""
    if folder == kb.root / KNOWLEDGE:
        return [b for b in kb.folders if b.parent in (folder / "areas", folder / "resources")]
    children = [child for child in kb.folders if child.parent == folder and child != folder]
    if para(kb, folder) == "area":
        children += area_projects(kb, folder)
    return children


def subtree_docs(kb, folder):
    """D6's count: the knowledge documents a synthesis of this folder would read, down
    through its synthesis children, stopping at any child already summarized."""
    count = sum(1 for d in kb.docs if d.name not in STRUCTURAL | INSTRUCTIONS | {NEXT}
                and kb.folder_of(d.path) == folder)
    return count + sum(subtree_docs(kb, child) for child in synthesis_children(kb, folder)
                       if not (child / "SYNTHESIS.md").exists())


def git_unsent(root):
    """D20's two halves: commits the upstream lacks, and uncommitted changes."""
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain", "--branch"],
            cwd=str(root), capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = out.stdout.splitlines()
    if out.returncode != 0 or not lines or not lines[0].startswith("##"):
        return None
    ahead = re.search(r"\[ahead (\d+)", lines[0])
    dirty = [line for line in lines[1:] if line.strip()]
    return (int(ahead.group(1)) if ahead else 0), len(dirty)


# ────────────────────────────────────────────────────────────────── run

def run(root=ROOT, paths=None, drift=False):
    kb = KnowledgeBase(root)
    findings = []

    scope = kb.docs
    if paths:
        wanted = set()
        for raw in paths:
            try:
                wanted.add(Path(raw).resolve().relative_to(kb.root).as_posix())
            except ValueError:
                continue
        scope = [d for d in kb.docs if d.rel in wanted]

    for doc in scope:
        if doc.name in INSTRUCTIONS:
            check_instructions(doc, findings)
        else:
            check_frontmatter(kb, doc, findings)
            check_filename(doc, findings)
            check_derived_from(kb, doc, findings)
            check_relations(kb, doc, findings)
            check_forbidden(kb, doc, findings)
        check_links(kb, doc, findings)

    if not paths:
        check_reciprocity(kb, findings)
        check_files_and_folders(kb, findings)
        check_para(kb, findings)
        check_index(kb, findings)
        if drift:
            check_drift(kb, findings)

    order = {"V": 0, "D": 1}
    findings.sort(key=lambda f: (order.get(f.code[0], 2), int(f.code[1:]), f.path))
    return findings


# A frontmatter line whose value may be a path: `area: x`, `- x`, `- target: x`.
# Pointers (`[name](x)`) are markdown links and go through MDLINK_RE.
FM_PATH_RE = re.compile(r"^(\s*(?:-\s+)?(?:[a-z_]+:\s+)?)([\"']?)([^\"'\[\n]+?)\2\s*$")


def move(root, src, dst):
    """Move a file or folder and rewrite every relative link to, from and inside it:
    body links, `links`, `derived_from` and `area`. Notes are moved, never rewritten.

    A frontmatter value counts as a path only when it resolves to something that
    exists, so `type: note` is never touched. Returns the documents it rewrote.
    """
    root, src, dst = root.resolve(), Path(src).resolve(), Path(dst).resolve()
    if not src.exists():
        raise SystemExit("--move: %s does not exist" % src)
    if dst.exists():
        raise SystemExit("--move: %s already exists" % dst)

    def moved(path):
        return dst / path.relative_to(src) if path.is_relative_to(src) else path

    rewritten = []
    for doc in KnowledgeBase(root).docs:
        here, there = doc.path.parent, moved(doc.path).parent

        def fix(target):
            path, hash_, frag = target.partition("#")
            if not path or is_external(target):
                return target
            old = (here / unquote(path)).resolve()
            if not old.exists() or (here == there and moved(old) == old):
                return target
            new = os.path.relpath(moved(old), there).replace(os.sep, "/")
            new += "/" if path.endswith("/") else ""
            if "%" in path:
                new = quote(new, safe="/.-_~")
            return new + hash_ + frag

        text = MDLINK_RE.sub(lambda m: m.group(0).replace("(" + m.group(1), "(" + fix(m.group(1)), 1),
                             doc.raw)
        lines = text.split("\n")
        if lines[0].strip() == "---":
            for n in range(1, len(lines)):
                if lines[n].strip() == "---":
                    break
                match = FM_PATH_RE.match(lines[n])
                value = match.group(3) if match else ""
                if "/" in value or value.endswith(".md"):
                    lines[n] = lines[n][:match.start(3)] + fix(value) + lines[n][match.end(3):]
        text = "\n".join(lines)
        if text != doc.raw:
            doc.path.write_bytes(text.encode("utf-8"))
            rewritten.append(doc.path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    src.rename(dst)
    return [moved(p) for p in rewritten]


def hook_payload():
    """Read a PostToolUse payload and return the markdown paths it touched."""
    try:
        payload = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        return []
    tool_input = payload.get("tool_input") or {}
    candidates = [tool_input.get("file_path"), tool_input.get("notebook_path")]
    for edit in tool_input.get("edits") or []:
        if isinstance(edit, dict):
            candidates.append(edit.get("file_path"))
    return [c for c in candidates if c and str(c).endswith(".md")]


def main():
    parser = argparse.ArgumentParser(description="Validate this home against its knowledge contract.")
    parser.add_argument("--paths", nargs="*", help="check only these files")
    parser.add_argument("--drift", action="store_true", help="also run the offline drift checks")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--hook", action="store_true", help="read a PostToolUse payload on stdin")
    parser.add_argument("--write-index", nargs="*", metavar="FOLDER", default=None,
                        help="rewrite the INDEX.md of these folders, or of every folder")
    parser.add_argument("--move", nargs=2, metavar=("SRC", "DST"),
                        help="move a file or folder and rewrite every relative link to it")
    args = parser.parse_args()

    if args.move:
        for path in move(ROOT, *args.move):
            print("rewrote %s" % path.relative_to(ROOT).as_posix())
        print("moved %s -> %s" % tuple(args.move))
        return 0

    paths = args.paths
    if args.hook:
        paths = hook_payload()
        if not paths:
            return 0

    # The index is derived, so it is written before anything is reported.
    written = []
    if args.write_index is not None:
        written = write_index(KnowledgeBase(ROOT), folders=args.write_index or None)
        written += write_relations(KnowledgeBase(ROOT))
        graph = write_graph(KnowledgeBase(ROOT))
        written += [graph] if graph else []

    findings = run(ROOT, paths=paths, drift=args.drift)

    if args.hook:
        if findings:
            lines = ["lint found %d violation%s in what you just wrote:"
                     % (len(findings), "" if len(findings) == 1 else "s")]
            lines += ["  " + str(f) for f in findings]
            lines.append("Fix them now.")
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PostToolUse",
                "additionalContext": "\n".join(lines)}}))
        return 0

    if args.as_json:
        print(json.dumps({"root": str(ROOT),
                          "wrote": [p.relative_to(ROOT).as_posix() for p in written],
                          "findings": [f.as_dict() for f in findings]}, indent=2))
        return 0

    if args.write_index is not None:
        for path in written:
            print("wrote %s" % path.relative_to(ROOT).as_posix())
        if not written:
            print("every INDEX.md, relations section and graph setting is up to date")
        if findings:
            print()

    if not findings:
        print("lint: no findings")
        return 0

    for label, kind in (("Violations", "violation"), ("Drift", "drift")):
        group = [f for f in findings if f.kind == kind]
        if group:
            print("%s (%d)" % (label, len(group)))
            for f in group:
                print("  " + str(f))
    return 0


if __name__ == "__main__":
    sys.exit(main())
