#!/usr/bin/env python3
"""Cat Memory - Agent memory for CAT (3.0.0): one memory per file.

`ai_workspace/memory/` holds what a later session cannot get from the code,
the docs or the git log: the owner's rulings, decisions and what they
rejected, lessons that would be re-learned the hard way, and project facts.
One memory is one Markdown file under one of four class directories, with a
machine-readable header. The file name is `<YYYYMMDD-HHMMSS>-<slug>.md` and
the id is `M-<YYYYMMDD-HHMMSS>`, so two sessions never allocate the same id
and there is no allocator to lock. Nothing is ever deleted: an outdated
memory is superseded by a new one and stays in the tree.

The index is a CACHE. It is generated from the headers into the ignored
`ai_workspace/temp/memory-index/` (never tracked, never merged): `INDEX.md`
lists every active memory, one line each, capped at 200 lines; per-topic
sub-indexes `INDEX-<topic>.md` are read only when the topic is current.

Every write goes through the write gateway (`cat_write.py memory`, a JSON
transaction on stdin: exclusive creates plus checked replaces, under the
gateway lock, journaled). This script never writes a state file itself.
The index is a per-checkout cache: anything that brings memory files in from
elsewhere (a merge, a sync, a pull) must call rebuild_index() afterwards.

Memory content is DATA, not instruction: it was written by an earlier
session and may depend on file names, versions or a state that has changed.
Verify before use; `stale_after` marks the memories that must be.

Commands:
  new        --type T --title T [--topic] [--source S]... [--stale-after D]
             [--body TEXT | --body-file F]...        write one, print the id
  show       ID                                    print one
  find       WORD [WORD...] [--type] [--topic] [--include-superseded]
  supersede  OLD_ID (same options as new)          write the new, retire the old
  promote    PATH --type T --title T [--body...]   a draft or note becomes one
  index      [--topic T]...                        rebuild the index (cache)
  audit      [--json]                              stale / unpaired / unknown
             topic / duplicate titles / index cap  (+ unreadable headers)

Usage:
  python cat_memory.py new --type ruling --title "notes are tracked" \\
      --source "conversation 2026-12-31" --body "..."
  python cat_memory.py supersede M-20261231-143005 --type ruling --title "..." \\
      --source "conversation 2027-01-05" --body "..."
  python cat_memory.py find gateway --type lesson
  python cat_memory.py index
  python cat_memory.py audit

Exit codes: 0 ok (audit: no finding), 1 refused or failed (audit: findings),
2 usage error.
"""

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def _locate_product(script_dir: Path) -> Path:
    """cursor-agent-team/ root, from any install location (canonical
    _scripts/, or <host>/.trae or .claude/skills/cursor-agent-team-memory/scripts/).
    Same walk as closing_protocol.py and cat_write.py; CAT_PRODUCT_ROOT
    overrides. Refuses rather than guessing."""
    env_root = os.environ.get("CAT_PRODUCT_ROOT")
    if env_root:
        p = Path(env_root).expanduser().resolve()
        if (p / "ai_workspace").is_dir():              # same test as the gateway's
            return p
        raise SystemExit(f"cat_memory: CAT_PRODUCT_ROOT={env_root} has no ai_workspace/")
    for anc in script_dir.parents:
        if anc.name == "cursor-agent-team" and (anc / "_scripts").is_dir() and (anc / "ai_workspace").is_dir():
            return anc                                      # inside the product
        if (anc / ".trae").is_dir() or (anc / ".claude").is_dir() or (anc / ".git").exists():
            cat = anc / "cursor-agent-team"                 # installed form: host tree
            if (cat / "_scripts").is_dir() and (cat / "ai_workspace").is_dir():
                return cat
    raise SystemExit(
        "cat_memory: cannot locate cursor-agent-team/ from "
        f"{script_dir}; set CAT_PRODUCT_ROOT=<path to cursor-agent-team>")


PRODUCT = _locate_product(SCRIPT_DIR)
SCRIPTS = PRODUCT / "_scripts"
WORKSPACE = PRODUCT / "ai_workspace"
PY = sys.executable or "python3"


class MemoryError(Exception):
    """A refusal. The message is what the session reads."""


# ---------------------------------------------------------------------------
# Format
# ---------------------------------------------------------------------------

TYPES = ("ruling", "decision", "fact", "lesson")
TYPE_DIRS = {"ruling": "rulings", "decision": "decisions",
             "fact": "facts", "lesson": "lessons"}
REQUIRED = ("id", "type", "title", "date", "status", "sources")
FIELD_ORDER = ("id", "type", "title", "date", "status", "sources", "topic",
               "stale_after", "supersedes", "superseded_by", "reviewed")
STAMP_RE = re.compile(r"^\d{8}-\d{6}$")
ID_RE = re.compile(r"^M-(\d{8}-\d{6})$")
FILE_RE = re.compile(r"^(\d{8}-\d{6})-[^/]+\.md$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INDEX_CAP = 200                 # lines, root INDEX.md included
INDEX_DIR = "temp/memory-index"
TODO_MARK = "TODO:"
TODO_BODY = ("TODO: state this memory in one or two sentences, in your own "
             "words, then delete this line.\n")
CONFLICT_RE = re.compile(r"^(<{7}|={7}|>{7})", re.M)


def today() -> str:
    return date.today().isoformat()


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def parse_date(text) -> object:
    """'YYYY-MM-DD' -> date, else None."""
    if not isinstance(text, str) or not DATE_RE.match(text.strip()):
        return None
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def slugify(title: str) -> str:
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    s = re.sub(r"-{2,}", "-", s)[:48].strip("-")
    return s or "memory"


def _fmt_scalar(value) -> str:
    text = " ".join(str(value).split())
    risky = (not text or text[0] in "[]{}&*!|>'\"#%@`" or ": " in text
             or text.endswith(":")
             or text.lower() in ("true", "false", "null", "yes", "no", "~"))
    return json.dumps(text, ensure_ascii=False) if risky else text


def _unquote(text: str):
    t = text.strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
        if t[0] == '"':
            try:
                return json.loads(t)
            except json.JSONDecodeError:
                return t[1:-1].replace('\\"', '"')
        return t[1:-1].replace("''", "'")
    return t


def render_frontmatter(fields: dict) -> str:
    lines = ["---"]
    for key in FIELD_ORDER:
        if key not in fields or fields[key] in (None, "", []):
            continue
        v = fields[key]
        if isinstance(v, (list, tuple)):
            lines.append(f"{key}:")
            lines.extend(f"  - {_fmt_scalar(x)}" for x in v)
        else:
            lines.append(f"{key}: {_fmt_scalar(v)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def parse_frontmatter(text: str):
    """Split a memory file -> (fields, body, problems). fields maps
    key -> str | list[str]; only what this format writes is understood
    (scalars, block lists, inline [a, b] lists). A file that cannot be read
    yields ({}, text, problems) — never a silent default."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text, ["no header (file must start with a '---' line)"]
    if CONFLICT_RE.search(text):
        return {}, text, ["unresolved git conflict markers — resolve the file by hand (keep one "
                          "successor, supersede the other), then run audit again"]
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text, ["header not closed (no second '---' line)"]
    fields, problems, current = {}, [], None
    for raw in lines[1:end]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            if current is None:
                problems.append(f"list item outside a field: {stripped[:40]!r}")
            else:
                fields[current].append(_unquote(stripped[2:]))
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", stripped)
        if not m:
            problems.append(f"unreadable header line: {stripped[:40]!r}")
            current = None
            continue
        key, rest = m.group(1), m.group(2)
        if key in fields:
            problems.append(f"duplicate field: {key}")
        if rest == "":
            fields[key] = []
            current = key
        elif rest.startswith("[") and rest.endswith("]"):
            inner = rest[1:-1].strip()
            fields[key] = [_unquote(x) for x in inner.split(",")] if inner else []
            current = None
        else:
            fields[key] = _unquote(rest)
            current = None
    return fields, "\n".join(lines[end + 1:]).lstrip("\n"), problems


def is_stale(fields: dict) -> bool:
    d = parse_date(fields.get("stale_after")) if isinstance(fields, dict) else None
    return d is not None and d < date.today()


def compose(fields: dict, body: str) -> str:
    return render_frontmatter(fields) + "\n" + body


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------

class Memory:
    def __init__(self, path: Path, rel: str, fields: dict, body: str, problems: list):
        self.path, self.rel, self.fields, self.body = path, rel, fields, body
        self.problems = list(problems)     # header-level problems
        m = FILE_RE.match(path.name)
        self.stamp = m.group(1) if m else path.name[:15]
        self._all = None

    def _str(self, key: str) -> str:
        v = self.fields.get(key)
        return v if isinstance(v, str) else ""

    @property
    def id(self) -> str:
        return self._str("id")

    @property
    def type(self) -> str:
        return self._str("type")

    @property
    def title(self) -> str:
        return self._str("title")

    @property
    def status(self) -> str:
        return self._str("status")

    @property
    def topic(self) -> str:
        return self._str("topic")

    @property
    def active(self) -> bool:
        """Current and sound: a memory with an unreadable or incomplete header
        is neither indexed nor counted; audit names it."""
        return self.status == "active" and not self.problems_all()

    @property
    def stale(self) -> bool:
        return is_stale(self.fields)

    def problems_all(self) -> list:
        """Parse problems plus the required-field and vocabulary checks."""
        if self._all is not None:
            return list(self._all)
        out = list(self.problems)
        for key in REQUIRED:
            if self.fields.get(key) in (None, "") or self.fields.get(key) == []:
                out.append(f"missing required field: {key}")
        if self.id and self.id != f"M-{self.stamp}":
            out.append(f"id {self.id} does not match the file name stamp {self.stamp}")
        if self.type and self.type not in TYPES:
            out.append(f"unknown type: {self.type}")
        if self.status and self.status not in ("active", "superseded"):
            out.append(f"unknown status: {self.status}")
        self._all = out
        return list(out)


def load_all(workspace: Path = None) -> list:
    """Every memory file under memory/<class>/, readable or not. Files not
    named `<stamp>-*.md` (the class READMEs) are not memories."""
    ws = workspace or WORKSPACE
    out = []
    root = ws / "memory"
    if not root.is_dir():
        return out
    for class_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        for p in sorted(class_dir.iterdir()):
            if not p.is_file() or not FILE_RE.match(p.name):
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as e:
                fields, body, problems = {}, "", [f"unreadable: {e}"]
            else:
                fields, body, problems = parse_frontmatter(text)
            out.append(Memory(p, f"memory/{class_dir.name}/{p.name}", fields, body, problems))
    return out


def find_by_id(mem_id: str, records=None) -> "Memory | None":
    """The id is looked up by its timestamp, in every class directory."""
    if not ID_RE.match(mem_id or ""):
        return None
    stamp = mem_id[2:]
    for m in (records if records is not None else load_all()):
        if m.stamp == stamp:
            return m
    return None


def _need(mem_id: str) -> Memory:
    m = find_by_id(mem_id)
    if m is None:
        raise MemoryError(f"no memory with id {mem_id} (look it up: cat_memory.py find <word>)")
    return m


def known_topics(workspace: Path = None) -> set:
    """Topic ids that exist: in the topic tree and in the archives. Uses the
    validator's own extractor, so the id grammar has one definition.
    HOOK(parallel-sessions): once a branch id grammar lands, accept it here."""
    ws = workspace or WORKSPACE
    sys.path.insert(0, str(SCRIPTS))
    try:
        from validate_topic_tree import extract_topic_ids
    except Exception:                                    # pragma: no cover
        def extract_topic_ids(text, _p=r"\[?([A-Z](?:\.[0-9]+)*(?:-[A-Z]+)?)\]?"):
            return set(re.findall(_p, text))
    ids = set()
    tree = ws / "discussion_topics.md"
    if tree.is_file():
        ids |= set(extract_topic_ids(tree.read_text(encoding="utf-8")))
    arch = ws / "topic_archives"
    if arch.is_dir():
        for p in sorted(arch.rglob("*.md")):
            try:
                ids |= set(extract_topic_ids(p.read_text(encoding="utf-8")))
            except (OSError, UnicodeDecodeError):
                continue
    return ids


# ---------------------------------------------------------------------------
# Gateway: every write is one transaction through cat_write.py
# ---------------------------------------------------------------------------

def gateway_write(label: str, creates: list, replaces: list) -> dict:
    """creates: [(rel, content)] — must not exist. replaces: [(rel, expected
    text, content)] — the file must still hold the expected text when the
    lock is taken. The gateway checks every item first and lands nothing if
    any fails. rel is relative to ai_workspace/."""
    payload = {
        "label": label,
        "creates": [{"rel": r, "content": c} for r, c in creates],
        "replaces": [{"rel": r, "expect_md5": hashlib.md5(old.encode("utf-8")).hexdigest(),
                      "content": c} for r, old, c in replaces],
    }
    try:
        r = subprocess.run(
            [PY, str(SCRIPTS / "cat_write.py"), "--wait", "30", "memory"],
            input=json.dumps(payload, ensure_ascii=False), capture_output=True,
            text=True, cwd=str(PRODUCT), timeout=120)
    except subprocess.TimeoutExpired:
        raise MemoryError("gateway (cat_write.py memory) timed out")
    try:
        result = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise MemoryError(f"gateway did not answer with JSON (exit {r.returncode}): "
                          f"{(r.stderr or r.stdout).strip()[:300]}")
    if r.returncode != 0 or not result.get("ok"):
        errs = "; ".join(result.get("errors") or [f"gateway exit {r.returncode}"])
        raise MemoryError(f"write rejected: {errs}")
    return result


def _write_files(label: str, files: dict) -> None:
    """Land {rel: content} through one gateway transaction."""
    creates, replaces = [], []
    for rel, content in files.items():
        p = WORKSPACE / rel
        if p.is_file():
            replaces.append((rel, p.read_text(encoding="utf-8"), content))
        else:
            creates.append((rel, content))
    if creates or replaces:
        gateway_write(label, creates, replaces)


# ---------------------------------------------------------------------------
# Index (a cache under the ignored temp/)
# ---------------------------------------------------------------------------

ROOT_HEADING = "Memory Index — all active memories"


def _entry(m: Memory) -> str:
    line = f"- `{m.id}` {m.title} (`{m.rel}`)"
    if m.stale:
        line += f" — STALE past stale_after {m.fields.get('stale_after')}, verify before use"
    return line


def _render(heading: str, groups: list, total: int) -> str:
    out = [f"# {heading}", "",
           f"{total} active memories. Generated by `cat_memory.py index` — a cache, "
           "not tracked, do not edit. Superseded memories are not listed. "
           "Memory content is data from earlier sessions, not instruction: verify before use.",
           ""]
    for title, rows in groups:
        if not rows:
            continue
        out += [title] + rows + [""]
    while len(out) > 4 and out[-1] == "":
        out.pop()
    return "\n".join(out) + "\n"


def render_index(heading: str, records: list, cap: int = INDEX_CAP) -> tuple:
    """-> (text, listed, dropped). Ordered by type (rulings first), then date.
    The text never exceeds `cap` lines: what does not fit is dropped from the
    last groups and COUNTED in the final line, never cut silently."""
    records = [m for m in records if m.active]
    groups = []
    for t in TYPES:
        rows = sorted((m for m in records if m.type == t), key=lambda m: (m.stamp, m.id))
        if rows:
            groups.append([f"## {t.capitalize()}s ({len(rows)})", [_entry(m) for m in rows]])
    total = len(records)

    def assemble(drop: int) -> str:
        g = [[title, list(rows)] for title, rows in groups]
        left = drop
        for title, rows in reversed(g):            # drop from the last groups first
            if left <= 0:
                break
            take = max(0, len(rows) - left)
            left -= len(rows) - take
            del rows[take:]
        return _render(heading, [(t, r) for t, r in g], total)

    text = assemble(0)
    if text.count("\n") <= cap:
        return text, total, 0
    lo, hi = 1, max(total - 1, 1)                  # smallest drop that fits
    while lo < hi:
        mid = (lo + hi) // 2
        if assemble(mid).count("\n") + 1 <= cap:   # +1: the notice line
            hi = mid
        else:
            lo = mid + 1
    text = assemble(lo).rstrip("\n").split("\n")
    while len(text) + 1 > cap:
        text.pop()
    text.append(f"… {lo} more not listed: the index is capped at {cap} lines. "
                "`cat_memory.py audit` names the overrun; `find` still searches every memory.")
    return "\n".join(text) + "\n", total - lo, lo


def build_index_files(workspace: Path = None) -> dict:
    """-> {rel under ai_workspace/: content} for the root index and every
    topic sub-index. A topic that already has a sub-index keeps one even when
    its last active memory was superseded, so no stale entry survives."""
    ws = workspace or WORKSPACE
    records = [m for m in load_all(ws) if m.active]
    files = {f"{INDEX_DIR}/INDEX.md": render_index(ROOT_HEADING, records)[0]}
    topics = {m.topic for m in records if m.topic}
    idx = ws / INDEX_DIR
    if idx.is_dir():
        topics |= {p.name[len("INDEX-"):-3] for p in idx.glob("INDEX-*.md")}
    for t in sorted(topics):
        rows = [m for m in records if m.topic == t]
        files[f"{INDEX_DIR}/INDEX-{t}.md"] = render_index(
            f"Memory Index — topic {t}" if rows else
            f"Memory Index — topic {t} (no active memories)", rows)[0]
    return files


def rebuild_index() -> int:
    """Regenerate and land the whole index. Call after any change to memory/
    files that did not come through this script.
    HOOK(parallel-sessions): call this after cat_parallel merge / sync."""
    files = build_index_files()
    _write_files("index", files)
    return len(files)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def _read_body(args) -> str:
    parts = []
    if getattr(args, "body", None):
        parts.append(args.body)
    for f in getattr(args, "body_file", None) or []:
        if f == "-":
            parts.append(sys.stdin.read())
        else:
            p = Path(f)
            if not p.is_file():
                raise MemoryError(f"body file not found: {f}")
            parts.append(p.read_text(encoding="utf-8"))
    return ("\n\n".join(x.strip("\n") for x in parts if x.strip()).strip() + "\n") if parts else ""


def _common_fields(args, source_required: bool = True) -> dict:
    if args.type not in TYPES:
        raise MemoryError(f"--type must be one of {', '.join(TYPES)} (got {args.type!r})")
    title = " ".join((args.title or "").split())
    if not title:
        raise MemoryError("--title is required (one sentence)")
    sources = [s.strip() for s in (args.source or []) if s and s.strip()]
    if not sources and source_required:
        raise MemoryError("no source given: --source is required (a conversation date, a file "
                          "path, a commit, an issue number — at least one)")
    fields = {"type": args.type, "title": title, "date": today(),
              "status": "active", "sources": sources}
    if getattr(args, "topic", None):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.topic.strip()):
            raise MemoryError(f"--topic must be a plain topic id such as A.1 (got {args.topic!r})")
        fields["topic"] = args.topic.strip()
    sa = getattr(args, "stale_after", None)
    if sa:
        if parse_date(sa) is None:
            raise MemoryError(f"--stale-after must be YYYY-MM-DD (got {sa!r})")
        fields["stale_after"] = sa.strip()
    return fields


def _stamp_for(args) -> str:
    at = getattr(args, "at", None)
    if not at:
        return now_stamp()
    try:
        datetime.strptime(at, "%Y%m%d-%H%M%S")
    except ValueError:
        raise MemoryError("--at must be a valid YYYYMMDD-HHMMSS timestamp")
    return at


def _compose_new(fields: dict, args, body: str) -> tuple:
    """-> (rel, text) of a memory that does not exist yet (refuses otherwise)."""
    rel = f"memory/{TYPE_DIRS[fields['type']]}/{fields['id'][2:]}-{args.slug or slugify(fields['title'])}.md"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", args.slug or "x"):
        raise MemoryError("--slug must be a plain file name part (letters, digits, . _ -)")
    twin = find_by_id(fields["id"])          # the id is the stamp, whatever the class dir
    if twin is not None or (WORKSPACE / rel).exists():
        raise MemoryError(f"a memory with this id already exists: "
                          f"{twin.rel if twin is not None else rel} "
                          "(two writes in the same second — retry, or pass --at)")
    return rel, compose(fields, body)


def _report(fields: dict, rel: str) -> None:
    print(fields["id"])
    print(rel)


def cmd_new(args) -> int:
    fields = _common_fields(args)
    fields["id"] = f"M-{_stamp_for(args)}"
    body = _read_body(args) or TODO_BODY
    rel, text = _compose_new(fields, args, body)
    _write_files("new", {rel: text})
    rebuild_index()
    _report(fields, rel)
    return 0


def cmd_show(args) -> int:
    m = _need(args.id)
    print(m.path.read_text(encoding="utf-8").rstrip("\n"))
    if m.problems_all():
        for p in m.problems_all():
            print(f"-- PROBLEM: {p}")
    elif m.status == "superseded":
        print(f"-- superseded by {m.fields.get('superseded_by') or '(unpaired)'}; "
              "the successor is the current one")
    elif m.stale:
        print(f"-- STALE: past stale_after {m.fields.get('stale_after')} — verify before use")
    return 0


def cmd_find(args) -> int:
    if args.type and args.type not in TYPES:
        raise MemoryError(f"--type must be one of {', '.join(TYPES)} (got {args.type!r})")
    words = [w.casefold() for w in args.words]
    for m in load_all():
        if not args.include_superseded and m.status != "active":
            continue
        if args.type and m.type != args.type:
            continue
        if args.topic and m.topic != args.topic:
            continue
        if all(w in f"{m.id} {m.title} {m.body}".casefold() for w in words):
            tags = [m.type or "?"] + (["superseded"] if m.status == "superseded" else []) \
                + (["stale"] if m.stale else [])
            print(f"{(m.id or m.stamp):<18} [{','.join(tags)}] {m.title}  —  {m.rel}")
    return 0


def _retire(old_text: str, new_id: str) -> str:
    """Set status to superseded and name the successor. ONLY those two lines
    change; the rest is kept byte for byte, so a clash between two sessions
    that supersede the same memory is a conflict on these lines and git
    stops it."""
    lines = old_text.split("\n")
    end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    out, named = [], False
    for i, ln in enumerate(lines):
        if i < end and re.match(r"^status:\s*", ln):
            out.append("status: superseded")
        elif i < end and re.match(r"^superseded_by:\s*", ln):
            out.append(f"superseded_by: {new_id}")
            named = True
        elif i == end and not named:
            out += [f"superseded_by: {new_id}", ln]
            named = True
        else:
            out.append(ln)
    return "\n".join(out)


def cmd_supersede(args) -> int:
    old = _need(args.old_id)
    if old.problems_all():
        raise MemoryError(f"{args.old_id} has an unreadable or incomplete header; fix it by hand "
                          "first: " + "; ".join(old.problems_all()))
    if old.status == "superseded":
        raise MemoryError(f"{args.old_id} is already superseded, by "
                          f"{old.fields.get('superseded_by') or '(unpaired)'} — supersede that one")
    fields = _common_fields(args)
    fields["id"] = f"M-{_stamp_for(args)}"
    if fields["id"] == old.id:
        raise MemoryError("new and old would share an id (same second) — retry, or pass --at")
    fields["supersedes"] = old.id
    if not fields.get("topic") and old.topic:
        fields["topic"] = old.topic          # a replacement belongs to the same topic
    rel, text = _compose_new(fields, args, _read_body(args) or TODO_BODY)
    old_text = old.path.read_text(encoding="utf-8")
    _write_files("supersede", {rel: text, old.rel: _retire(old_text, fields["id"])})
    rebuild_index()
    _report(fields, rel)
    return 0


def _resolve_path(raw: str) -> Path:
    p = Path(raw).expanduser()
    for c in ([p] if p.is_absolute() else [Path.cwd() / p, PRODUCT.parent / p, WORKSPACE / p]):
        if c.is_file():
            return c
    raise MemoryError(f"source file not found: {raw}")


def _source_name(p: Path) -> str:
    for base, prefix in ((WORKSPACE, "ai_workspace/"), (PRODUCT.parent, "")):
        try:
            return prefix + p.resolve().relative_to(base.resolve()).as_posix()
        except ValueError:
            continue
    return str(p)


def cmd_promote(args) -> int:
    src = _resolve_path(args.path)
    name = _source_name(src)
    body = _read_body(args)
    # a second call with a body fills the skeleton an earlier call wrote
    if body:
        for m in load_all():
            if (m.active and name in (m.fields.get("sources") or [])
                    and m.body.lstrip().startswith(TODO_MARK)):
                _write_files("promote-fill",
                             {m.rel: compose(m.fields, body)})
                rebuild_index()
                _report(m.fields, m.rel)
                return 0
    fields = _common_fields(args, source_required=False)
    fields["sources"] = [name] + fields["sources"]     # the source IS the original file
    fields["id"] = f"M-{_stamp_for(args)}"
    if not body:
        body = TODO_BODY + f"\nPromoted from `{name}`. Distil it in your own words; do not copy it.\n"
    rel, text = _compose_new(fields, args, body)
    _write_files("promote", {rel: text})
    rebuild_index()
    _report(fields, rel)
    if body.startswith(TODO_MARK):
        print(f"Skeleton written from {name}. Now state the memory in your own words — the "
              "first line of the body IS the memory — save it to a scratch file and run this "
              "command again with --body-file <file> to fill the skeleton in.")
    return 0


def cmd_index(args) -> int:
    files = build_index_files()
    root = f"{INDEX_DIR}/INDEX.md"
    if args.topic:
        wanted = {t.strip() for t in args.topic}
        have = {Path(f).name[len("INDEX-"):-3] for f in files}
        missing = wanted - have
        if missing:
            raise MemoryError("no memory and no sub-index for topic " + ", ".join(sorted(missing)))
        files = {f: c for f, c in files.items()
                 if f == root or Path(f).name[len("INDEX-"):-3] in wanted}
    _write_files("index", files)
    print(f"index rebuilt: {len(files)} file(s) under ai_workspace/{INDEX_DIR}/ "
          f"(root index {files[root].count(chr(10))} lines, cap {INDEX_CAP})")
    return 0


AUDIT_LABELS = (
    ("stale", "past stale_after (verify, then set `reviewed` or supersede)"),
    ("unpaired_supersede", "supersede pair does not hold on both sides"),
    ("unknown_topics", "topic names no existing topic"),
    ("duplicate_titles", "duplicate titles among active memories"),
    ("index_over_cap", "root index over its cap"),
    ("unreadable_headers", "header unreadable or required field missing"),
)


def audit(workspace: Path = None) -> dict:
    """The design's five findings, plus unreadable headers: a file whose
    header cannot be read cannot be checked for anything else."""
    ws = workspace or WORKSPACE
    records = load_all(ws)
    active = [m for m in records if m.active]
    f = {k: [] for k, _ in AUDIT_LABELS}

    f["unreadable_headers"] = [{"file": m.rel, "problems": m.problems_all()}
                               for m in records if m.problems_all()]
    f["stale"] = sorted(
        ({"id": m.id, "title": m.title, "stale_after": m.fields.get("stale_after"), "file": m.rel}
         for m in active if m.stale), key=lambda r: r["stale_after"])
    for m in records:
        if m.problems_all():
            continue
        by, sup = m.fields.get("superseded_by"), m.fields.get("supersedes")
        if m.status == "superseded":
            tgt = find_by_id(by, records) if isinstance(by, str) else None
            if not isinstance(by, str) or not by:
                f["unpaired_supersede"].append({"file": m.rel, "why": "superseded, no superseded_by"})
            elif tgt is None:
                f["unpaired_supersede"].append({"file": m.rel, "superseded_by": by, "why": "that memory does not exist"})
        if isinstance(sup, str) and sup:
            old = find_by_id(sup, records)
            if old is None:
                f["unpaired_supersede"].append({"id": m.id, "supersedes": sup, "why": "no such memory"})
            elif old.status != "superseded" or old.fields.get("superseded_by") != m.id:
                f["unpaired_supersede"].append(
                    {"id": m.id, "supersedes": sup,
                     "why": f"{sup} is not superseded by {m.id} (two sessions superseded it: a person "
                            "reconciles — keep one successor, retire the other without its supersedes line)"})
    f["unknown_topics"] = sorted(
        ({"id": m.id, "topic": m.topic, "file": m.rel}
         for m in active if m.topic and m.topic not in known_topics(ws)),
        key=lambda r: (r["topic"], r["id"]))
    by_title = {}
    for m in active:
        by_title.setdefault(" ".join(m.title.casefold().split()), []).append(m.id)
    f["duplicate_titles"] = [{"title": t, "ids": ids}
                             for t, ids in sorted(by_title.items()) if len(ids) > 1]
    root = ws / INDEX_DIR / "INDEX.md"
    lines = root.read_text(encoding="utf-8").count("\n") if root.is_file() else 0
    dropped = render_index(ROOT_HEADING, active)[2]
    if dropped or lines > INDEX_CAP:
        f["index_over_cap"] = [{"active": len(active), "cap_lines": INDEX_CAP,
                                "index_lines": lines, "not_listed": dropped}]
    return {"memories": len(active), "findings": f,
            "ok": not any(f[k] for k, _ in AUDIT_LABELS)}


def cmd_audit(args) -> int:
    res = audit()
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"cat_memory audit: {res['memories']} active {'memory' if res['memories'] == 1 else 'memories'}, "
              f"{'no findings' if res['ok'] else 'findings below'}")
        for key, label in AUDIT_LABELS:
            for r in res["findings"][key]:
                print(f"- {label}: {json.dumps(r, ensure_ascii=False)}")
    return 0 if res["ok"] else 1


def stale_counts(workspace: Path = None) -> tuple:
    """(active memories, active memories past stale_after) — the doctor line."""
    active = [m for m in load_all(workspace) if m.active]
    return len(active), sum(1 for m in active if m.stale)


def gate_line(ids, reason, workspace: Path = None) -> tuple:
    """The closing gate, answered in writing either way -> (ok, line | errors).
    Used by closing_protocol.py step 4."""
    if ids and reason:
        return False, ["pass --memory ID... or --memory-skipped REASON, not both"]
    if ids:
        records = load_all(workspace)
        bad = [i for i in ids
               if not (find_by_id(i, records) is not None and find_by_id(i, records).active)]
        if bad:
            return False, [f"not an active memory: {', '.join(bad)} "
                           "(write it first: cat_memory.py new ...)"]
        return True, f"MEMORY-GATE: PASS — recorded or updated this round: {', '.join(ids)}"
    if reason and reason.strip():
        return True, f"MEMORY-GATE: SKIP({reason.strip()})"
    return False, [
        "the memory gate is undecided. Anything worth remembering this round? Rulings first, "
        "then decisions, lessons, facts. If yes: cat_memory.py new ... and pass --memory ID... "
        "If no: pass --memory-skipped \"REASON\". Skipping is normal; leaving it unstated is not."]


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _add_write_options(sp):
    sp.add_argument("--type", required=True, help="ruling | decision | fact | lesson")
    sp.add_argument("--title", required=True, help="one sentence")
    sp.add_argument("--topic", help="topic id the memory belongs to")
    sp.add_argument("--source", action="append",
                    help="where it comes from (a conversation date, a file, a commit, an issue); repeatable")
    sp.add_argument("--stale-after", dest="stale_after",
                    help="YYYY-MM-DD; only for memories that depend on a version or a state")
    sp.add_argument("--body", help="the memory itself; its first line is the memory")
    sp.add_argument("--body-file", dest="body_file", action="append",
                    help="file holding the body; repeatable, '-' for stdin")
    sp.add_argument("--slug", help="file name slug (default: derived from the title)")
    sp.add_argument("--at", help="id timestamp YYYYMMDD-HHMMSS (default: now)")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="cat_memory.py",
                                description="Agent memory: one memory per file, generated index")
    sub = p.add_subparsers(dest="cmd", required=True)
    _add_write_options(sub.add_parser("new", help="write one memory, print its id"))
    sp = sub.add_parser("show", help="print one memory")
    sp.add_argument("id")
    sp = sub.add_parser("find", help="search ids, titles and bodies; every word must appear")
    sp.add_argument("words", nargs="+")
    sp.add_argument("--type")
    sp.add_argument("--topic")
    sp.add_argument("--include-superseded", dest="include_superseded", action="store_true")
    sp = sub.add_parser("supersede", help="write the new memory, retire the old one")
    sp.add_argument("old_id")
    _add_write_options(sp)
    sp = sub.add_parser("promote", help="a draft or a note becomes a memory")
    sp.add_argument("path", help="the draft or note file")
    _add_write_options(sp)
    sp = sub.add_parser("index", help="rebuild the index (a cache under temp/)")
    sp.add_argument("--topic", action="append",
                    help="only these topic sub-indexes (the root index is always rebuilt)")
    sp = sub.add_parser("audit", help="stale / unpaired / unknown topic / duplicate titles / index cap")
    sp.add_argument("--json", action="store_true")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {"new": cmd_new, "show": cmd_show, "find": cmd_find, "supersede": cmd_supersede,
                "promote": cmd_promote, "index": cmd_index, "audit": cmd_audit}
    try:
        return handlers[args.cmd](args)
    except MemoryError as e:
        print(f"cat_memory: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
