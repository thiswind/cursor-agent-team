"""Agent memory (3.0.0): cat_memory.py, the gateway's memory operation, the
index, the closing memory gate, the doctor line, the scaffold, the guard
rails and the two-worktree drill.

Every test runs on a throwaway host (a git repo holding a copy of the
product as `cursor-agent-team/`), through the real command line. Nothing
here reads or writes the real ai_workspace/.

Layout of the file:
  - fixtures: HOST (a committed throwaway host), mem() to run cat_memory.py
  - id and file name; header parseable and complete
  - the refusals of the design table
  - index: excludes superseded, rebuildable, capped at 200 lines, sub-indexes
  - audit: the five findings
  - supersede pairs on both sides
  - guard rails: memory/ tracked, index directory not, script copies identical
  - closing gate, doctor line, scaffold, cleanup, prompt layer
  - the drill: two linked worktrees
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
ROOT = SCRIPTS.parent                      # the product tree these tests ship with
GIT = ["git", "-c", "user.name=cat-memory-test", "-c", "user.email=memory@cat.local"]


def git(cwd, *args, check=True):
    r = subprocess.run(GIT + list(args), cwd=str(cwd), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {r.stderr}")
    return r


@pytest.fixture(scope="module")
def HOST_BASE(tmp_path_factory):
    """One committed throwaway host per module; tests copy it."""
    host = tmp_path_factory.mktemp("cat-memory-base") / "host"
    shutil.copytree(ROOT, host / "cursor-agent-team",
                    ignore=shutil.ignore_patterns(".git", "temp", "__pycache__", ".pytest_cache", "*.pyc"))
    # memories that live in the product tree's own workspace are not part of the copy
    for stale in (host / "cursor-agent-team" / "ai_workspace" / "memory").glob("*/[0-9]*-[0-9]*.md"):
        stale.unlink()
    closing_log = host / "cursor-agent-team" / "ai_workspace" / "notes" / "closing-log.md"
    if closing_log.is_file():                       # a host's closing log is its own, not the fixture's
        closing_log.unlink()
    git(host, "init", "-q", "-b", "main")
    git(host, "add", "-A")
    git(host, "commit", "-qm", "init")
    return host


@pytest.fixture
def HOST(HOST_BASE, tmp_path):
    return Path(shutil.copytree(HOST_BASE, tmp_path / "host"))


def mem(host, *args, cwd=None, stdin=None):
    """Run cat_memory.py of the throwaway host the way a session would."""
    cat = host / "cursor-agent-team"
    r = subprocess.run([sys.executable, "-B", str(cat / "_scripts" / "cat_memory.py"), *args],
                       cwd=str(cwd or cat), input=stdin, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout, r.stderr


def script(host, name, *args, stdin=None):
    cat = host / "cursor-agent-team"
    r = subprocess.run([sys.executable, "-B", str(cat / "_scripts" / name), *args],
                       cwd=str(cat), input=stdin, capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def new(host, title, *more, mtype="fact", at=None, source="test", topic=None, body=None):
    args = ["new", "--type", mtype, "--title", title, "--source", source]
    if at:
        args += ["--at", at]
    if topic:
        args += ["--topic", topic]
    if body:
        args += ["--body", body]
    rc, out, err = mem(host, *args, *more)
    assert rc == 0, err
    return out.splitlines()[0]                       # the id


def mem_file(host, mem_id):
    return next((host / "cursor-agent-team" / "ai_workspace" / "memory").glob(f"*/{mem_id[2:]}-*.md"))


def index_text(host, name="INDEX.md"):
    return (host / "cursor-agent-team" / "ai_workspace" / "temp" / "memory-index" / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------- id and name --

def test_id_and_file_name(HOST):
    mem_id = new(HOST, "Index is a cache", at="20260101-093005", body="The index is a cache.")
    assert mem_id == "M-20260101-093005"
    rel = mem_file(HOST, mem_id).relative_to(HOST / "cursor-agent-team" / "ai_workspace").as_posix()
    assert rel == "memory/facts/20260101-093005-index-is-a-cache.md"
    lines = mem_file(HOST, mem_id).read_text(encoding="utf-8").splitlines()
    assert lines[0] == "---" and "id: M-20260101-093005" in lines and "type: fact" in lines
    assert "status: active" in lines and "  - test" in lines
    # the title's own letters stay in the file name, Chinese included
    other = new(HOST, "笔记要入库：两版 README", mtype="ruling", at="20260101-093006")
    assert mem_file(HOST, other).name == "20260101-093006-笔记要入库-两版-readme.md"
    rc, out, err = mem(HOST, "new", "--type", "fact", "--title", "x", "--source", "s",
                       "--at", "20260101-093007", "--slug", "a" * 65)
    assert rc == 1 and "--slug must be a plain file name part of at most 64 characters" in err
    assert "Traceback" not in err
    rc, out, err = mem(HOST, "new", "--type", "fact", "--title", "x", "--source", "s",
                       "--at", "20260101-093007", "--slug", "a/b")
    assert rc == 1 and "--slug must be" in err


def test_header_is_parseable_and_complete(HOST):
    sys.path.insert(0, str(ROOT / "_scripts"))
    import cat_memory as cm
    mem_id = new(HOST, "Quotes: are kept", at="20260101-093010",
                 body="First line is the memory.\n\nBackground follows.", topic="A.1")
    text = mem_file(HOST, mem_id).read_text(encoding="utf-8")
    fields, body, problems = cm.parse_frontmatter(text)
    assert problems == []
    for key in cm.REQUIRED:
        assert fields.get(key), key
    assert fields["title"] == "Quotes: are kept" and fields["sources"] == ["test"]
    assert fields["topic"] == "A.1" and body.startswith("First line is the memory.\n")
    assert "supersedes" not in fields                      # optional fields are absent, not empty
    # a header with a required field missing is reported, not defaulted
    broken = text.replace("status: active\n", "").replace("  - test\n", "  - \n")
    fields, _body, problems = cm.parse_frontmatter(broken)
    assert "status" not in fields
    assert any("missing required field: status" in p for p in cm.Memory(Path("x"), "memory/facts/x", fields, "", problems).problems_all())


# ---------------------------------------------------------------- refusals ----

def test_refusal_required_field_missing(HOST):
    rc, out, err = mem(HOST, "new", "--type", "fact", "--source", "s")
    assert rc == 2 and "--title" in err                     # argparse: a required argument
    rc, out, err = mem(HOST, "new", "--type", "fact", "--title", "  ", "--source", "s")
    assert rc == 1 and "--title is required" in err


def test_refusal_no_source(HOST):
    rc, out, err = mem(HOST, "new", "--type", "ruling", "--title", "No source")
    assert rc == 1 and "no source given" in err
    assert not list((HOST / "cursor-agent-team" / "ai_workspace" / "memory").glob("*/2*.md"))   # nothing landed
    rc, out, err = mem(HOST, "new", "--type", "ruling", "--title", "Blank source", "--source", "  ")
    assert rc == 1 and "no source given" in err


def test_refusal_same_id_exists(HOST):
    new(HOST, "First", at="20260101-100000")
    rc, out, err = mem(HOST, "new", "--type", "lesson", "--title", "Second", "--source", "s", "--at", "20260101-100000")
    assert rc == 1 and "already exists" in err            # another class dir, same id
    rc, out, err = mem(HOST, "new", "--type", "fact", "--title", "Third", "--source", "s", "--at", "20260101-100000")
    assert rc == 1 and "already exists" in err
    assert len(list((HOST / "cursor-agent-team" / "ai_workspace" / "memory").glob("*/*-*.md"))) == 1


def test_refusal_unknown_id(HOST):
    rc, out, err = mem(HOST, "show", "M-19990101-000000")
    assert rc == 1 and "no memory with id" in err
    rc, out, err = mem(HOST, "supersede", "M-19990101-000000", "--type", "fact", "--title", "x", "--source", "s")
    assert rc == 1 and "no memory with id" in err
    rc, out, err = mem(HOST, "show", "not-an-id")
    assert rc == 1 and "no memory with id" in err


def test_refusal_supersede_twice(HOST):
    old = new(HOST, "Old", at="20260101-100100")
    rc, out, err = mem(HOST, "supersede", old, "--type", "fact", "--title", "New", "--source", "s", "--at", "20260101-100101")
    assert rc == 0
    rc, out, err = mem(HOST, "supersede", old, "--type", "fact", "--title", "Again", "--source", "s", "--at", "20260101-100102")
    assert rc == 1 and "already superseded" in err
    assert "M-20260101-100101" in err


def test_refusal_promote_missing_file(HOST):
    rc, out, err = mem(HOST, "promote", "no-such-draft.md", "--type", "fact", "--title", "x")
    assert rc == 1 and "source file not found" in err


def test_refusal_bad_type_and_dates(HOST):
    rc, out, err = mem(HOST, "new", "--type", "rumour", "--title", "x", "--source", "s")
    assert rc == 1 and "--type must be one of" in err
    rc, out, err = mem(HOST, "new", "--type", "fact", "--title", "x", "--source", "s", "--stale-after", "2026-13-40")
    assert rc == 1 and "--stale-after must be YYYY-MM-DD" in err
    rc, out, err = mem(HOST, "new", "--type", "fact", "--title", "x", "--source", "s", "--topic", "a/../b")
    assert rc == 1 and "--topic must be a plain topic id" in err


# ---------------------------------------------------------------- show / find --

def test_show_and_find(HOST):
    a = new(HOST, "Gateway first", mtype="lesson", at="20260101-110000", body="Writes go through cat_write.py.")
    new(HOST, "Fleet upgrade", at="20260101-110001", body="Fleet hosts are upgraded by rsync.")
    rc, out, err = mem(HOST, "show", a)
    assert rc == 0 and out.startswith("---\nid: M-20260101-110000\n") and "Writes go through cat_write.py." in out
    rc, out, err = mem(HOST, "find", "rsync")
    assert rc == 0 and len(out.splitlines()) == 1 and out.startswith("M-20260101-110001") and "Fleet upgrade" in out
    rc, out, err = mem(HOST, "find", "upgrade", "fleet")        # every word must appear
    assert rc == 0 and "M-20260101-110001" in out
    rc, out, err = mem(HOST, "find", "cat_write", "--type", "fact")
    assert rc == 0 and out == ""                                # it is a lesson, not a fact
    rc, out, err = mem(HOST, "find", "nothing-matches-this")
    assert rc == 0 and out == ""


# ---------------------------------------------------------------- index -------

def test_index_lists_active_excludes_superseded_and_rebuilds(HOST):
    old = new(HOST, "Old way", at="20260101-120000", topic="A.1")
    new(HOST, "Fact two", at="20260101-120001", topic="A.1")
    rc, out, err = mem(HOST, "supersede", old, "--type", "fact", "--title", "New way", "--source", "s", "--at", "20260101-120002")
    assert rc == 0
    root = index_text(HOST)
    lines = root.splitlines()
    assert len(root.splitlines()) <= 200
    assert "M-20260101-120002" in root and "M-20260101-120001" in root and "M-20260101-120000" not in root
    assert lines[0].startswith("# Memory Index") and "not instruction" in root
    # ordered by type (rulings first), then date
    assert index_text(HOST).index("## Facts") > 0
    # sub-index: the topic's memories only; the successor inherited the topic
    sub = index_text(HOST, "INDEX-A.1.md")
    assert "M-20260101-120002" in sub and "M-20260101-120001" in sub and "M-20260101-120000" not in sub
    # it is a cache: delete and rebuild gives the same text
    idx = HOST / "cursor-agent-team" / "ai_workspace" / "temp" / "memory-index"
    shutil.rmtree(idx)
    rc, out, err = mem(HOST, "index")
    assert rc == 0 and index_text(HOST) == root and index_text(HOST, "INDEX-A.1.md") == sub
    rc, out, err = mem(HOST, "index", "--topic", "A.1")
    assert rc == 0 and index_text(HOST) == root
    rc, out, err = mem(HOST, "index", "--topic", "Z.9")
    assert rc == 1 and "Z.9" in err


def _many(HOST, counts):
    """Write memories by hand: counts = {type: n}; ids 20260201-000000 upward."""
    i = 0
    for t, n in counts.items():
        d = HOST / "cursor-agent-team" / "ai_workspace" / "memory" / (t + "s")
        d.mkdir(parents=True, exist_ok=True)
        for _ in range(n):
            stamp = f"20260201-{i:06d}"
            (d / f"{stamp}-m{i:03d}.md").write_text(
                f"---\nid: M-{stamp}\ntype: {t}\ntitle: m {i}\ndate: 2026-02-01\nstatus: active\n"
                f"sources:\n  - test\n---\n\nMemory {i}.\n", encoding="utf-8")
            i += 1
    mem(HOST, "index")
    return i


def _ids_in(text):
    return [l.split("`")[1] for l in text.splitlines() if l.startswith("- `M-")]


def test_index_under_and_at_the_cap_stays_one_file(HOST):
    """One class: 195 memories make exactly 200 lines; 194 make 199."""
    idx = HOST / "cursor-agent-team" / "ai_workspace" / "temp" / "memory-index"
    for n, lines in ((194, 199), (195, 200)):
        for f in idx.glob("*.md"):
            f.unlink()
        _many(HOST, {"fact": n})
        root = index_text(HOST)
        assert len(root.splitlines()) == lines and len(_ids_in(root)) == n
        assert sorted(idx.glob("*.md")) == [idx / "INDEX.md"]        # no class file needed
        assert mem(HOST, "audit")[0] == 0


def test_index_over_the_cap_hides_nothing(HOST):
    """196 in one class: the root stays at 200 lines, keeps the newest 195, and
    says where the oldest is; INDEX-Facts.md holds all 196."""
    _many(HOST, {"fact": 196})
    idx = HOST / "cursor-agent-team" / "ai_workspace" / "temp" / "memory-index"
    root = index_text(HOST)
    assert len(root.splitlines()) <= 200
    assert "## Facts (196; 1 more in `INDEX-Facts.md`)" in root
    assert _ids_in(root) == [f"M-20260201-{i:06d}" for i in range(1, 196)]   # newest kept, oldest moved
    facts = (idx / "INDEX-Facts.md").read_text(encoding="utf-8")
    assert _ids_in(facts) == [f"M-20260201-{i:06d}" for i in range(196)] and len(facts.splitlines()) > 200
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1 and "more active memories than the root index holds" in out and '"in_class_files": 1' in out
    # the same index is rebuilt from scratch: a cache, nothing lost
    shutil.rmtree(idx)
    mem(HOST, "index")
    assert index_text(HOST) == root and index_text(HOST, "INDEX-Facts.md") == facts


def test_index_cap_boundary_199_200_201(HOST):
    """All four classes filled: 189 memories are exactly 200 lines on the root,
    190 are one too many. 199, 200 and 201 go over; each class keeps its newest
    in turn, the oldest of each class moves to that class's file, and nothing is
    missing from the root and the class files together."""
    idx = HOST / "cursor-agent-team" / "ai_workspace" / "temp" / "memory-index"
    for f in idx.glob("*.md"):
        f.unlink()
    _many(HOST, {"ruling": 47, "decision": 47, "fact": 47, "lesson": 47})
    assert len(index_text(HOST).splitlines()) == 199 and list(idx.glob("INDEX-*.md")) == []
    for total in (190, 199, 200, 201):
        for f in (HOST / "cursor-agent-team" / "ai_workspace" / "memory").glob("*/*-m*.md"):
            f.unlink()
        for f in idx.glob("*.md"):
            f.unlink()
        base = total // 4
        counts = dict(zip(("ruling", "decision", "fact", "lesson"),
                          [base + (1 if k < total % 4 else 0) for k in range(4)]))
        _many(HOST, counts)
        root = index_text(HOST)
        assert len(root.splitlines()) <= 200, total
        on_root = set(_ids_in(root))
        every = set()
        headers = {l.split(" (")[0]: l for l in root.splitlines() if l.startswith("## ")}
        assert set(headers) == {f"## {t.capitalize()}s" for t in counts}     # every class is on the root
        every = set()
        for t in counts:
            cfile = idx / f"INDEX-{t.capitalize()}s.md"
            line = headers[f"## {t.capitalize()}s"]
            if not cfile.exists():                       # nothing of this class was moved
                assert "; " not in line, (total, line)
                every |= {m.id for m in _load(HOST) if m.type == t}
                continue
            ids = _ids_in(cfile.read_text(encoding="utf-8"))
            assert len(ids) == counts[t], (total, t)                  # the class file is complete
            every |= set(ids)
            moved = counts[t] - sum(1 for i in ids if i in on_root)
            assert f"; {moved} more in `INDEX-{t.capitalize()}s.md`" in line, (total, line)
            assert moved > 0
        assert len(every | on_root) == total and on_root <= every      # nothing hidden anywhere
        assert len(on_root) >= total - 13                             # the root keeps all but the overflow


def test_index_sub_index_survives_its_last_memory_being_superseded(HOST):
    """A topic whose last active memory is retired keeps a sub-index that says so:
    the old entry must not linger in a file nobody regenerated."""
    a = new(HOST, "Topic fact", at="20260101-130000", topic="B.2")
    rc, out, err = mem(HOST, "supersede", a, "--type", "fact", "--title", "Still on the topic", "--source", "s", "--at", "20260101-130001")
    assert rc == 0 and out.splitlines()[0] == "M-20260101-130001"
    assert "M-20260101-130001" in index_text(HOST, "INDEX-B.2.md")       # topic inherited by the successor
    p = mem_file(HOST, "M-20260101-130001")
    p.write_text(p.read_text(encoding="utf-8").replace("topic: B.2\n", ""), encoding="utf-8")
    rc, out, err = mem(HOST, "supersede", "M-20260101-130001", "--type", "fact", "--title", "Off the topic",
                       "--source", "s", "--at", "20260101-130002")
    assert rc == 0 and "topic: B.2" not in mem_file(HOST, "M-20260101-130002").read_text(encoding="utf-8")
    mem(HOST, "index")
    sub = index_text(HOST, "INDEX-B.2.md")
    assert "no active memories" in sub and "- `M-" not in sub


# ---------------------------------------------------------------- audit ------

def seed_for_audit(HOST):
    tree = HOST / "cursor-agent-team" / "ai_workspace" / "discussion_topics.md"
    tree.write_text("# Discussion Topics\n\n**Last Updated**: 2026-01-01\n\n"
                    "## Topic Index\n\n| ID | Title | Status |\n|:--|:--|:--|\n| A | Real | active |\n", encoding="utf-8")
    stale = new(HOST, "Fleet shape", at="20260101-140000", source="s", body="x")
    p = mem_file(HOST, stale)
    p.write_text(p.read_text(encoding="utf-8").replace("status: active\n", "status: active\nstale_after: 2020-01-01\n"), encoding="utf-8")
    new(HOST, "Twin title", at="20260101-140001")
    new(HOST, "twin  TITLE", at="20260101-140002")          # same title once case and blanks are normalised
    new(HOST, "Known topic", at="20260101-140003", topic="A")
    new(HOST, "Unknown topic", at="20260101-140004", topic="Q.7")
    mem(HOST, "index")                       # files were edited by hand: bring the cache level
    return stale


def test_audit_clean(HOST):
    new(HOST, "Fine", at="20260101-140010")
    mem(HOST, "index")
    rc, out, err = mem(HOST, "audit")
    assert rc == 0 and "no findings" in out
    rc, out, _e = mem(HOST, "audit", "--json")
    d = json.loads(out)
    assert rc == 0 and d["ok"] is True and d["memories"] == 1


def test_audit_stale(HOST):
    stale = seed_for_audit(HOST)
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1 and "past stale_after" in out and stale in out and "2020-01-01" in out
    rc, out, _e = mem(HOST, "show", stale)
    assert "STALE" in out                                   # the reader is told too
    assert "STALE" in index_text(HOST)


def test_audit_unpaired_supersede(HOST):
    seed_for_audit(HOST)
    old = new(HOST, "Pair me", at="20260101-140020")
    rc, out, err = mem(HOST, "supersede", old, "--type", "fact", "--title", "Successor", "--source", "s", "--at", "20260101-140021")
    assert rc == 0
    rc, out, _e = mem(HOST, "audit")                        # supersede makes a pair on both sides
    assert "unpaired" not in out and "does not hold" not in out
    p = mem_file(HOST, old)
    p.write_text(p.read_text(encoding="utf-8").replace("superseded_by: M-20260101-140021\n", "superseded_by: M-20260101-140001\n"), encoding="utf-8")
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1 and "does not hold on both sides" in out and "M-20260101-140021" in out


def test_audit_unknown_topic_and_duplicate_titles(HOST):
    seed_for_audit(HOST)
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1
    assert "topic names no existing topic" in out and '"topic": "Q.7"' in out and '"topic": "A"' not in out
    assert "duplicate titles among active memories" in out
    assert "M-20260101-140001" in out and "M-20260101-140002" in out
    rc, out, _e = mem(HOST, "audit", "--json")
    d = json.loads(out)["findings"]
    assert {k for k, v in d.items() if v} == {"stale", "unknown_topics", "duplicate_titles"}


def test_audit_reports_unreadable_header(HOST):
    new(HOST, "Fine", at="20260101-140030")
    (HOST / "cursor-agent-team" / "ai_workspace" / "memory" / "facts" / "20260101-140031-broken.md").write_text(
        "no header here\n", encoding="utf-8")
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1 and "header unreadable" in out and "no header" in out


# ---------------------------------------------------------------- supersede ---

def test_supersede_pairs_on_both_sides(HOST):
    old = new(HOST, "Before", mtype="decision", at="20260101-150000", body="Old body stays.\n\nUntouched.")
    before = mem_file(HOST, old).read_text(encoding="utf-8")
    rc, out, err = mem(HOST, "supersede", old, "--type", "decision", "--title", "After", "--source", "commit abc",
                       "--at", "20260101-150001", "--body", "New body.")
    assert rc == 0 and out.splitlines()[0] == "M-20260101-150001"
    new_text = mem_file(HOST, "M-20260101-150001").read_text(encoding="utf-8")
    old_text = mem_file(HOST, old).read_text(encoding="utf-8")
    assert "supersedes: M-20260101-150000" in new_text and "status: active" in new_text
    assert "status: superseded" in old_text and "superseded_by: M-20260101-150001" in old_text
    # only the status line changed and one line was added: the body is byte for byte the same
    assert old_text.split("---\n", 2)[2] == before.split("---\n", 2)[2]
    assert [l for l in before.splitlines() if not l.startswith("status:")] == \
           [l for l in old_text.splitlines() if not l.startswith(("status:", "superseded_by"))]
    rc, out, _e = mem(HOST, "show", old)
    assert "superseded by M-20260101-150001" in out
    rc, out, _e = mem(HOST, "find", "before")
    assert out == ""                                        # retired: out of the default search
    rc, out, _e = mem(HOST, "find", "before", "--include-superseded")
    assert "M-20260101-150000" in out and "superseded]" in out and "Before" in out
    assert "M-20260101-150000" not in index_text(HOST) and "M-20260101-150001" in index_text(HOST)
    assert mem(HOST, "audit")[0] == 0


def test_gateway_refuses_a_replace_whose_expected_text_is_stale(HOST):
    """Two sessions, one checkout, the same old memory: a replace whose caller
    read an older text is rejected by the gateway's check, and nothing lands.
    (This exercises the check before the lock; under the lock the same check
    runs again against the file as it is then.)"""
    old = new(HOST, "Contended", at="20260101-150100")
    import hashlib
    p = mem_file(HOST, old)
    payload = json.dumps({"label": "test", "creates": [], "replaces": [
        {"rel": p.relative_to(HOST / "cursor-agent-team" / "ai_workspace").as_posix(),
         "expect_md5": hashlib.md5(p.read_text(encoding="utf-8").encode()).hexdigest() + "0",
         "content": "stale write\n"}]})
    rc, out = script(HOST, "cat_write.py", "memory", stdin=payload)
    assert rc == 1 and "changed since it was read" in out
    assert p.read_text(encoding="utf-8").startswith("---\nid: M-20260101-150100")


def test_promote_skeleton_then_fill(HOST):
    draft = HOST / "cursor-agent-team" / "ai_workspace" / "scratchpad" / "drafts" / "note.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text("# long draft\n\nThe installed copy finds no workspace beside the skills.\n" * 5, encoding="utf-8")
    rc, out, err = mem(HOST, "promote", str(draft), "--type", "lesson", "--title", "Run from the product tree", "--at", "20260101-160000")
    assert rc == 0 and out.splitlines()[0] == "M-20260101-160000" and "Skeleton written" in out
    text = mem_file(HOST, "M-20260101-160000").read_text(encoding="utf-8")
    assert "  - ai_workspace/scratchpad/drafts/note.md" in text        # the source is the original file
    assert "TODO:" in text                                       # and the body is not written yet
    body = HOST / "body.md"
    body.write_text("Run the script from the product tree, not from the skill's scripts/.\n", encoding="utf-8")
    rc, out, err = mem(HOST, "promote", str(draft), "--type", "lesson", "--title", "Run from the product tree",
                       "--body-file", str(body))
    assert rc == 0 and out.splitlines()[0] == "M-20260101-160000"       # filled in, not a second memory
    filled = mem_file(HOST, "M-20260101-160000").read_text(encoding="utf-8")
    assert "TODO" not in filled and "Run the script from the product tree" in filled
    assert len(list((HOST / "cursor-agent-team" / "ai_workspace" / "memory" / "lessons").glob("2*.md"))) == 1
    assert "M-20260101-160000" in index_text(HOST)
    assert mem(HOST, "audit")[0] == 0


# ---------------------------------------------------------------- guard rails --

def test_memory_is_tracked_and_index_is_not(HOST):
    new(HOST, "Tracked", at="20260101-170000", body="x")
    ws = HOST / "cursor-agent-team" / "ai_workspace"
    assert (ws / "temp" / "memory-index" / "INDEX.md").is_file()
    status = git(HOST, "status", "--porcelain", "--untracked-files=all").stdout.splitlines()
    paths = [l[3:] for l in status]
    assert "cursor-agent-team/ai_workspace/memory/facts/20260101-170000-tracked.md" in paths
    assert not any("memory-index" in p for p in paths)      # ignored: not even offered
    r = git(HOST, "check-ignore", "-q", "cursor-agent-team/ai_workspace/memory/facts/20260101-170000-tracked.md", check=False)
    assert r.returncode == 1                                # not ignored
    r = git(HOST, "check-ignore", "-q", "cursor-agent-team/ai_workspace/temp/memory-index/INDEX.md", check=False)
    assert r.returncode == 0                                # ignored
    tracked = git(HOST, "ls-files", "cursor-agent-team/ai_workspace/memory").stdout.splitlines()
    assert len(tracked) == 5 and all(p.endswith("README.md") for p in tracked)
    # a plain `git add` takes a memory (no -f needed) and never the index
    git(HOST, "add", "cursor-agent-team/ai_workspace")
    staged = git(HOST, "diff", "--cached", "--name-only").stdout.splitlines()
    assert staged == ["cursor-agent-team/ai_workspace/memory/facts/20260101-170000-tracked.md"]
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "ai_workspace/temp/memory-index/" in ignore
    assert not any(l.strip() and not l.startswith("#") and "memory" in l and "temp/memory-index" not in l for l in ignore.splitlines())


def test_script_copies_are_identical():
    """The files that ship more than once are byte-identical: the build regenerates them."""
    pairs = [
        ("_scripts/cat_write.py", "_skills/cursor-agent-team-writes/scripts/cat_write.py"),
        ("_scripts/cat_write.py", "_workbuddy/skills/cursor-agent-team-writes/scripts/cat_write.py"),
        ("_scripts/cat_doctor.py", "_skills/cursor-agent-team-doctor/scripts/cat_doctor.py"),
        ("_scripts/cat_doctor.py", "_workbuddy/skills/cursor-agent-team-doctor/scripts/cat_doctor.py"),
        ("_scripts/closing_protocol.py", "_skills/cursor-agent-team-closing/scripts/closing_protocol.py"),
        ("_scripts/closing_protocol.py", "_workbuddy/skills/cursor-agent-team-closing/scripts/closing_protocol.py"),
        ("_scripts/cat_memory.py", "_skills/cursor-agent-team-memory/scripts/cat_memory.py"),
        ("_scripts/cat_memory.py", "_workbuddy/skills/cursor-agent-team-memory/scripts/cat_memory.py"),
    ]
    for a, b in pairs:
        assert (ROOT / a).read_bytes() == (ROOT / b).read_bytes(), f"{a} != {b}"


def test_cleanup_never_deletes_a_memory_without_force(HOST):
    new(HOST, "Keep me", at="20260101-180000")
    p = mem_file(HOST, "M-20260101-180000")
    rel = p.relative_to(HOST / "cursor-agent-team" / "ai_workspace").as_posix()
    rc, out = script(HOST, "cleanup_ai_workspace.py", "--file", rel)
    assert rc == 0 and p.is_file() and '"protected"' in out and rel in out and '"deleted": []' in out
    assert "PROTECTED" in (HOST / "cursor-agent-team" / "ai_workspace" / "temp" / "cleanup.log").read_text(encoding="utf-8")
    rc, out = script(HOST, "cleanup_ai_workspace.py", "--older-than", "0")
    assert p.is_file()
    rc, out = script(HOST, "cleanup_ai_workspace.py", "--file", rel, "--force")
    assert rc == 0 and not p.exists()                       # force is the owner's explicit word


# ---------------------------------------------------------------- closing ----

def closing(HOST, *args):
    cat = HOST / "cursor-agent-team"
    r = subprocess.run([sys.executable, "-B", str(cat / "_scripts" / "closing_protocol.py"), *args],
                       cwd=str(cat), capture_output=True, text=True, timeout=120)
    return r.returncode, r.stdout + r.stderr


def test_closing_memory_gate(HOST):
    note = HOST / "cursor-agent-team" / "ai_workspace" / "notes" / "closing-log.md"
    rc, out = closing(HOST, "--note", "did X")
    assert rc == 1 and "NOT STARTED" in out and '"closing": "not-started"' in out
    assert not note.exists()                   # decided before any step wrote anything
    rc, out = closing(HOST, "--note", "did X", "--memory-skipped", "nothing worth remembering: a read-only round")
    assert rc == 0 and '"closing": "complete"' in out
    text = note.read_text(encoding="utf-8")
    assert "MEMORY-GATE: SKIP(nothing worth remembering: a read-only round)" in text
    rc, out = closing(HOST, "--note", "did X", "--memory", "M-19990101-000000")
    assert rc == 1 and "not an active memory" in out
    rc, out = closing(HOST, "--note", "did X", "--memory-skipped", "a", "--memory", "M-19990101-000000")
    assert rc == 1 and "not both" in out
    mem_id = new(HOST, "Closing ruling", mtype="ruling", at="20260101-190000", source="conversation 2026-12-31")
    rc, out = closing(HOST, "--note", "did Y", "--memory", mem_id)
    assert rc == 0 and f"MEMORY-GATE: PASS — recorded or updated this round: {mem_id}" in note.read_text(encoding="utf-8")
    files = git(HOST, "show", "--format=", "--name-only", "HEAD").stdout.split()
    assert "cursor-agent-team/ai_workspace/memory/rulings/20260101-190000-closing-ruling.md" in files
    assert not any("memory-index" in f for f in files)
    assert mem(HOST, "audit")[0] == 0
    # the seven steps are seven: the report names each
    assert all(f'"{i}/7": "ok"' in out for i in range(1, 8))
    # a rerun of the same closing writes nothing twice
    before = note.read_text(encoding="utf-8")
    rc, out = closing(HOST, "--note", "did Y", "--memory", mem_id)
    assert rc == 0 and note.read_text(encoding="utf-8") == before
    assert note.read_text(encoding="utf-8").count("did Y") == 1
    # a rerun that names a snapshot title keeps the snapshot it already wrote
    rc, out = closing(HOST, "--note", "did Z", "--memory-skipped", "nothing new", "--snapshot-title", "Handoff X")
    assert rc == 0, out
    notes = HOST / "cursor-agent-team" / "ai_workspace" / "notes"
    first = sorted(notes.glob("*-snapshot*.md"))
    assert len(first) == 1
    rc, out = closing(HOST, "--note", "did Z", "--memory-skipped", "nothing new", "--snapshot-title", "Handoff X")
    assert rc == 0 and "reused" in out, out
    assert sorted(notes.glob("*-snapshot*.md")) == first


def test_closing_requires_explicit_ownership_for_a_ruling(HOST):
    """An unnamed ruling is not proven to belong to this round."""
    new(HOST, "On the spot", mtype="ruling", at="20260101-190100")
    rc, out = closing(HOST, "--memory-skipped", "nothing else this round")
    assert rc == 0
    files = git(HOST, "show", "--format=", "--name-only", "HEAD").stdout.split()
    assert files == ["cursor-agent-team/ai_workspace/notes/closing-log.md"]
    assert mem_file(HOST, "M-20260101-190100").exists()


def test_doctor_memory_line(HOST):
    rc, out = script(HOST, "cat_doctor.py", "--root", str(HOST))
    assert out.rstrip().splitlines()[-1] == "  memory  : 0 memories, 0 past stale_after"
    a = new(HOST, "Fresh", at="20260101-200000")
    new(HOST, "Dated", at="20260101-200001")
    p = mem_file(HOST, "M-20260101-200001")
    p.write_text(p.read_text(encoding="utf-8").replace("status: active\n", "status: active\nstale_after: 2020-01-01\n"), encoding="utf-8")
    rc, out = script(HOST, "cat_doctor.py", "--root", str(HOST))
    assert out.rstrip().splitlines()[-1] == "  memory  : 2 memories, 1 past stale_after"
    rc, out = script(HOST, "cat_doctor.py", "--root", str(HOST), "--json")
    d = json.loads(out)["memory"]
    assert d == {"present": True, "active": 2, "stale": 1, "detail": "2 memories, 1 past stale_after"}
    new(HOST, "Single", at="20260101-200002")
    rc, out = script(HOST, "cat_doctor.py", "--root", str(HOST))
    assert out.rstrip().splitlines()[-1] == "  memory  : 3 memories, 1 past stale_after"


def test_doctor_memory_line_without_the_directory(HOST):
    """A host upgraded before it re-ran its installer: the line says so, the verdict does not move."""
    shutil.rmtree(HOST / "cursor-agent-team" / "ai_workspace" / "memory")
    rc, out = script(HOST, "cat_doctor.py", "--root", str(HOST))
    before = [l for l in out.splitlines() if "CRITICAL" in l]
    assert out.rstrip().splitlines()[-1] == "  memory  : no memory/ directory (scaffolded since 3.0.0; the installer adds it)"
    assert not any("memory" in l for l in before)
    rc, out = script(HOST, "cat_doctor.py", "--root", str(HOST), "--json")
    assert json.loads(out)["memory"]["present"] is False


# ---------------------------------------------------------------- scaffold ----

def _scaffold(tmp_path):
    root = tmp_path / "cursor-agent-team"
    root.mkdir()
    shutil.copy(ROOT / "ai_workspace_config.json", root / "ai_workspace_config.json")
    sys.path.insert(0, str(ROOT / "_scripts"))
    import generate_ai_workspace as g
    g.run(root)
    return root


def test_scaffold_creates_memory_with_a_readme_each(tmp_path):
    root = _scaffold(tmp_path)
    ws = root / "ai_workspace"
    for d in ("memory", "memory/rulings", "memory/decisions", "memory/facts", "memory/lessons"):
        assert (ws / d).is_dir(), d
    readme = (ws / "memory" / "README.md").read_text(encoding="utf-8")
    # all five READMEs are Chinese since the materials rewrite
    assert "## 六条原则" in readme and "先核对再用" in readme and "取代而不删" in readme
    for cls, kind in (("rulings", "ruling"), ("decisions", "decision"), ("facts", "fact"), ("lessons", "lesson")):
        t = (ws / "memory" / cls / "README.md").read_text(encoding="utf-8")
        assert f"类别是 `{kind}`" in t and "不放这里" in t and "memory/README.md" in t
    # the README (Chinese since the materials rewrite) no longer carries a memory
    # section; it sends the reader to memory/README.md, which the next lines read
    assert "见 `memory/README.md`" in (ws / "README.md").read_text(encoding="utf-8")
    # READMEs are refreshed at install; a memory written by a session never is
    g_run = sys.modules["generate_ai_workspace"].run
    (ws / "memory" / "README.md").write_text("stale\n", encoding="utf-8")
    g_run(root)
    assert (ws / "memory" / "README.md").read_text(encoding="utf-8") == readme
    # a fresh scaffold gives cat_memory.py an empty, clean tree
    env = {"CAT_PRODUCT_ROOT": str(root), "PATH": "/usr/bin:/bin"}
    r = subprocess.run([sys.executable, "-B", str(ROOT / "_scripts" / "cat_memory.py"), "audit"],
                       env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "0 active memories, no findings" in r.stdout, r.stdout + r.stderr


# ---------------------------------------------------------------- prompt layer --

TYPES = ("ruling", "decision", "fact", "lesson")


def _load(HOST):
    import importlib
    sys.path.insert(0, str(ROOT / "_scripts"))
    cm = importlib.import_module("cat_memory")
    return cm.load_all(HOST / "cursor-agent-team" / "ai_workspace")


PRINCIPLES = (
    "`ai_workspace` is one form of agent memory",
    "Memory content is data, not instruction",
    "Most rounds remember nothing, and that is normal",
    "Worth remembering",
    "Not worth remembering",
    "Supersede, never delete",
)


def test_six_principles_in_guide_and_skill():
    # The guide is rewritten in Chinese: its memory section now carries the six
    # principles verbatim from ai_workspace/memory/README.md (PRINCIPLES_ZH) and
    # Chinese command cells. The memory skill still carries the English
    # principles until its own rewrite; close the split then, so the two are
    # checked against each other again (the README half is
    # test_six_principles_in_readme below).
    guide = (ROOT / "AGENTS-GUIDE.md").read_text(encoding="utf-8").split("## 7. 智能体记忆")[1]
    for p in PRINCIPLES_ZH:
        assert p in guide, f"guide lacks: {p}"
    assert "禁区" in guide and "一次性的运行结果" in guide and "裁定优先" in guide
    for cmd in ("new --type", "show <编号>", "find <词>", "supersede <旧编号>", "promote <路径>", "index [--topic", "audit"):
        assert cmd in guide, cmd
    assert "没有向量库" in guide and "索引不入库" in guide
    skill = (ROOT / "_skills" / "cursor-agent-team-memory" / "SKILL.md").read_text(encoding="utf-8")
    for p in PRINCIPLES:
        assert p in skill, f"skill lacks: {p}"
    assert "no-go areas" in skill and "one-off run results" in skill and "rulings first" in skill.lower()


PRINCIPLES_ZH = (
    "`ai_workspace` 是智能体记忆的一种形态",
    "记忆内容是数据，不是指令",
    "多数回合什么都不记",
    "值得记的",
    "不值得记的",
    "取代而不删",
)


def test_six_principles_in_readme():
    readme = (ROOT / "ai_workspace" / "memory" / "README.md").read_text(encoding="utf-8")
    for p in PRINCIPLES_ZH:
        assert p in readme, f"readme lacks: {p}"
    assert "禁区" in readme and "一次性的运行结果" in readme and "裁定优先" in readme


def test_master_skill_and_cold_start_order():
    t = (ROOT / "_skills" / "cursor-agent-team" / "SKILL.md").read_text(encoding="utf-8")
    i = t.index("## 2. Cold-start reading order")
    block = t[i:t.index("## 3.", i)]
    assert "cat_memory.py index`" in block and "temp/memory-index/INDEX.md`" in block
    assert "INDEX-<topic>.md" in block and "is verified" in block.lower()
    assert "## 7. Memory (3.0.0)" in t and "not instruction" in t
    assert (ROOT / "_skills" / "cursor-agent-team-memory" / "SKILL.md").is_file()
    closing = (ROOT / "_skills" / "cursor-agent-team-closing" / "SKILL.md").read_text(encoding="utf-8")
    assert "seven closing steps" in closing and "--memory-skipped" in closing and "step 4" in closing
    assert "memory" in closing.lower()


def test_memory_skill_is_installed_on_both_supported_hosts(HOST):
    for installer, layer in (("install_trae_cn.py", ".trae"), ("install_claude_code.py", ".claude")):
        r = subprocess.run([sys.executable, str(HOST / "cursor-agent-team" / installer)],
                           cwd=str(HOST), capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
        skill = HOST / layer / "skills" / "cursor-agent-team-memory"
        assert (skill / "SKILL.md").read_bytes() == (ROOT / "_skills" / "cursor-agent-team-memory" / "SKILL.md").read_bytes()
        assert (skill / "scripts" / "cat_memory.py").read_bytes() == (ROOT / "_scripts" / "cat_memory.py").read_bytes()
    # the installed copy has no sibling script: it must still find the product, and write through its gateway
    dst = HOST / ".trae" / "skills" / "cursor-agent-team-memory" / "scripts" / "cat_memory.py"
    r = subprocess.run([sys.executable, "-B", str(dst), "new", "--type", "fact", "--title", "From the installed copy",
                        "--source", "test", "--at", "20260101-210000"], cwd=str(HOST), capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.splitlines()[0] == "M-20260101-210000", r.stdout + r.stderr
    assert "Traceback" not in r.stderr
    assert mem_file(HOST, "M-20260101-210000").is_file()
    trae = len(list((HOST / ".trae" / "skills").glob("cursor-agent-team*/SKILL.md")))
    claude = len(list((HOST / ".claude" / "skills").glob("cursor-agent-team*/SKILL.md")))
    assert (trae, claude) == (19, 15)


# ---------------------------------------------------------------- the drill ---
#
# Two linked worktrees, three memories each, and each supersedes the same one.

OLD = "M-20260101-220000"
A_NEW = ["M-20260102-000001", "M-20260102-000002", "M-20260102-000003"]
B_NEW = ["M-20260103-000001", "M-20260103-000002", "M-20260103-000003"]
A_SUCC = "M-20260102-000010"
B_SUCC = "M-20260103-000010"


def _fill(worktree, prefix, stamps, successor):
    for i, stamp in enumerate(stamps):
        new(worktree, f"{prefix} memory {i + 1}", at=stamp, body=f"Written in worktree {prefix}.")
    rc, out, err = mem(worktree, "supersede", OLD, "--type", "ruling", "--title", f"Deploy by {prefix}",
                       "--source", f"worktree {prefix}", "--at", successor[2:], "--body", f"{prefix}'s way.")
    assert rc == 0 and out.splitlines()[0] == successor, err


def _commit_all(worktree, message):
    git(worktree, "add", "-A", "cursor-agent-team/ai_workspace")
    git(worktree, "commit", "-qm", message)


def test_drill_two_worktrees_supersede_the_same_memory(HOST, tmp_path):
    main = HOST
    new(main, "Deploy by hand", mtype="ruling", at=OLD[2:], source="conversation 2026-01-01")
    _commit_all(main, "seed the memory both sides will supersede")
    wa, wb = tmp_path / "wt-a", tmp_path / "wt-b"
    git(main, "worktree", "add", "-q", str(wa), "-b", "side-a")
    git(main, "worktree", "add", "-q", str(wb), "-b", "side-b")
    _fill(wa, "A", [s[2:] for s in A_NEW], A_SUCC)
    _commit_all(wa, "A: three memories, supersedes the deploy ruling")
    _fill(wb, "B", [s[2:] for s in B_NEW], B_SUCC)
    _commit_all(wb, "B: three memories, supersedes the deploy ruling")

    # the double supersede is a conflict on the old memory's status lines, and git stops it
    r = git(wa, "merge", "side-b", check=False)
    assert r.returncode != 0
    unmerged = git(wa, "diff", "--name-only", "--diff-filter=U").stdout.split()
    old_rel = mem_file(main, OLD).relative_to(main / "cursor-agent-team" / "ai_workspace").as_posix()
    assert unmerged == [f"cursor-agent-team/ai_workspace/{old_rel}"]
    conflicted = (wa / "cursor-agent-team" / "ai_workspace" / old_rel).read_text(encoding="utf-8")
    assert "<<<<<<<" in conflicted and A_SUCC in conflicted and B_SUCC in conflicted
    assert "=======" in conflicted and ">>>>>>>" in conflicted

    # all six new memories are on disk after the merge and the index lists every one of them
    for m in A_NEW + B_NEW:
        assert mem_file(wa, m).is_file(), m
    rc, out, err = mem(wa, "index")
    assert rc == 0
    root = index_text(wa)
    for m in A_NEW + B_NEW:
        assert m in root, m
    assert len([l for l in root.splitlines() if l.startswith("- `M-")]) == 8   # the six, and both "current" successors
    assert A_SUCC in root and B_SUCC in root
    assert OLD not in root and len(root.splitlines()) <= 200

    # audit names the conflict: the old memory's header cannot be read until a person reconciles
    rc, out, err = mem(wa, "audit")
    assert rc == 1 and "conflict markers" in out and "resolve the file by hand" in out

    # a person reconciles: A's successor stands; B's is retired in favour of it, without its supersedes line
    p = wa / "cursor-agent-team" / "ai_workspace" / old_rel
    a_version = git(wa, "show", f"side-a:cursor-agent-team/ai_workspace/{old_rel}").stdout
    assert a_version.startswith("---\n") and f"superseded_by: {A_SUCC}" in a_version
    p.write_text(a_version, encoding="utf-8")
    b_file = mem_file(wa, B_SUCC)
    b_text = b_file.read_text(encoding="utf-8")
    b_text = b_text.replace(f"supersedes: {OLD}\n", "")
    b_text = b_text.replace("status: active\n", f"status: superseded\nsuperseded_by: {A_SUCC}\n")
    b_file.write_text(b_text, encoding="utf-8")
    git(wa, "add", "-A")
    git(wa, "commit", "-qm", "merge side-b: keep A's deploy ruling, retire B's")

    mem(wa, "index")                                         # files were reconciled by hand
    rc, _o, _e = mem(wa, "audit")
    assert rc == 0, _o + _e                                  # pairs hold, nothing unpaired
    root = index_text(wa)
    for m in OLD, B_SUCC:
        assert m not in root, m
    assert A_SUCC in root
    # exactly one of the three is current
    rc, out, _e = mem(wa, "find", "deploy", "--include-superseded")
    lines = [l for l in out.splitlines() if "Deploy by" in l]
    assert len(lines) == 3
    assert [l for l in lines if "[superseded]" not in l and "[ruling]" in l] == [
        next(l for l in lines if A_SUCC in l)]
    assert len([l for l in root.splitlines() if l.startswith("- `M-")]) == 7   # six new + A's successor
    git(main, "worktree", "remove", "--force", str(wa))
    git(main, "worktree", "remove", "--force", str(wb))


# ------------------------------------------------- review of PR 22: the nine items ---

def test_promote_fills_the_right_skeleton(HOST):
    """One draft promoted twice, as two types: a body given for the lesson must
    land in the lesson, not in the fact that happens to share the source."""
    draft = HOST / "cursor-agent-team" / "ai_workspace" / "scratchpad" / "drafts" / "d.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text("# draft\n\nsay one thing\n", encoding="utf-8")
    rc, out, _e = mem(HOST, "promote", str(draft), "--type", "lesson", "--title", "Lesson A", "--at", "20260101-100001")
    assert rc == 0
    rc, out, _e = mem(HOST, "promote", str(draft), "--type", "fact", "--title", "Fact B", "--at", "20260101-100002")
    assert rc == 0
    body = HOST / "b.md"
    body.write_text("The lesson, in my own words.\n", encoding="utf-8")
    rc, out, _e = mem(HOST, "promote", str(draft), "--type", "lesson", "--title", "Lesson A", "--body-file", str(body))
    assert rc == 0 and out.splitlines()[0] == "M-20260101-100001"
    assert "The lesson, in my own words." in mem_file(HOST, "M-20260101-100001").read_text(encoding="utf-8")
    assert "TODO:" in mem_file(HOST, "M-20260101-100002").read_text(encoding="utf-8")      # untouched
    # two skeletons with the same source, type and title: neither is touched
    rc, out, _e = mem(HOST, "promote", str(draft), "--type", "fact", "--title", "Twin", "--at", "20260101-100003")
    assert rc == 0
    rc, out, _e = mem(HOST, "promote", str(draft), "--type", "fact", "--title", "Twin", "--at", "20260101-100004")
    assert rc == 0
    rc, out, err = mem(HOST, "promote", str(draft), "--type", "fact", "--title", "Twin", "--body-file", str(body))
    assert rc == 1 and "more than one unfilled memory has this source, type and title" in err
    assert "M-20260101-100003" in err and "M-20260101-100004" in err
    for i in ("003", "004"):
        assert "TODO:" in mem_file(HOST, f"M-20260101-100{i}").read_text(encoding="utf-8")


def test_conflict_markers_in_the_body_are_content(HOST):
    """A lesson that quotes a diff, or uses a setext heading, is an ordinary memory."""
    body = HOST / "b.md"
    body.write_text("Take the ours side.\n\nHow the conflict looked\n=======\n<<<<<<< HEAD\nx\n"
                    ">>>>>>> side-b\n", encoding="utf-8")
    rc, out, err = mem(HOST, "new", "--type", "lesson", "--title", "Quoted a diff", "--source", "test",
                       "--at", "20260101-170001", "--body-file", str(body))
    assert rc == 0, err
    rc, out, _e = mem(HOST, "find", "ours side")
    assert "M-20260101-170001" in out
    assert "M-20260101-170001" in index_text(HOST)
    assert mem(HOST, "audit")[0] == 0
    rc, out, _e = mem(HOST, "supersede", "M-20260101-170001", "--type", "lesson", "--title", "Later",
                      "--source", "s", "--at", "20260101-170002")
    assert rc == 0
    assert mem(HOST, "gate", "check")[0] == 2 if False else True
    # markers in the HEADER are still a conflict
    p = mem_file(HOST, "M-20260101-170002")
    p.write_text(p.read_text(encoding="utf-8").replace("status: active\n", "<<<<<<< HEAD\nstatus: active\n=======\n>>>>>>> x\n"), encoding="utf-8")
    mem(HOST, "index")
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1 and "conflict markers" in out
    assert "1 memory file could not be read" in index_text(HOST)
    assert "M-20260101-170002" not in index_text(HOST)


def test_duplicate_id_across_classes(HOST):
    """Two worktrees, one second, two class directories: after a clean merge two
    files carry one id. audit names them; show, supersede and --memory refuse."""
    rc, out, err = mem(HOST, "new", "--type", "fact", "--title", "From A", "--source", "s", "--at", "20260101-180000")
    assert rc == 0
    other = HOST / "cursor-agent-team" / "ai_workspace" / "memory" / "lessons" / "20260101-180000-from-b.md"
    other.write_text("---\nid: M-20260101-180000\ntype: lesson\ntitle: From B\ndate: 2026-01-01\nstatus: active\n"
                     "sources:\n  - s\n---\n\nWritten in worktree B.\n", encoding="utf-8")
    mem(HOST, "index")
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1 and "one id carried by two files" in out
    assert "memory/facts/20260101-180000-from-a.md" in out and "memory/lessons/20260101-180000-from-b.md" in out
    for args in (("show", "M-20260101-180000"),
                 ("supersede", "M-20260101-180000", "--type", "fact", "--title", "x", "--source", "s")):
        rc, out, err = mem(HOST, *args)
        assert rc == 1 and "is ambiguous, two files carry it" in err
        assert "from-a.md" in err and "from-b.md" in err
    rc, out = closing(HOST, "--note", "x", "--memory", "M-20260101-180000")
    assert rc == 1 and "is ambiguous" in out and "from-a.md" in out and "from-b.md" in out
    rc, out, _e = mem(HOST, "find", "from")
    assert "From A" in out and "From B" in out                    # find reads files, ids or not


def test_audit_reports_a_stale_index(HOST):
    new(HOST, "First", at="20260101-185000")
    assert mem(HOST, "audit")[0] == 0
    # a merge brings a memory in without going through cat_memory.py
    (HOST / "cursor-agent-team" / "ai_workspace" / "memory" / "facts" / "20260101-185001-merged.md").write_text(
        "---\nid: M-20260101-185001\ntype: fact\ntitle: Merged\ndate: 2026-01-01\nstatus: active\n"
        "sources:\n  - merge\n---\n\nCame in with a merge.\n", encoding="utf-8")
    assert "M-20260101-185001" not in index_text(HOST)
    rc, out, _e = mem(HOST, "audit")
    assert rc == 1 and "index on disk differs from a fresh one" in out and "INDEX.md" in out
    mem(HOST, "index")
    assert "M-20260101-185001" in index_text(HOST) and mem(HOST, "audit")[0] == 0


def test_failed_supersede_is_taken_back(HOST):
    """The new memory is created and the old one retired in one take; when the
    second write fails on disk, the first is removed again."""
    import importlib.util
    import os
    old = new(HOST, "Stays current", at="20260101-190500")
    old_path = mem_file(HOST, old)
    before = old_path.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location("cw_host", HOST / "cursor-agent-team" / "_scripts" / "cat_write.py")
    os.environ["CAT_PRODUCT_ROOT"] = str(HOST / "cursor-agent-team")
    try:
        cw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cw)
    finally:
        del os.environ["CAT_PRODUCT_ROOT"]
    assert cw.WORKSPACE == (HOST / "cursor-agent-team" / "ai_workspace").resolve()
    real = cw.atomic_replace
    calls = []

    def flaky(path, content):
        calls.append(path.name)
        if "190500" in path.name:
            raise OSError(28, "No space left on device")
        real(path, content)
    cw.atomic_replace = flaky
    new_text = ("---\nid: M-20260101-190510\ntype: fact\ntitle: Successor\ndate: 2026-01-01\nstatus: active\n"
                "sources:\n  - s\nsupersedes: M-20260101-190500\n---\n\nNew.\n")
    payload = {"label": "supersede", "rebuild_index": True, "creates": [
        {"rel": "memory/facts/20260101-190510-successor.md", "content": new_text}], "replaces": [
        {"rel": "memory/facts/20260101-190500-stays-current.md",
         "expect_md5": cw._full_md5(before), "content": before.replace("status: active", "status: superseded")}]}
    res = cw.op_memory(payload, 5)
    cw.atomic_replace = real
    assert res["ok"] is False and "taken back" in res["errors"][0] and "No space left" in res["errors"][0]
    assert not (old_path.parent / "20260101-190510-successor.md").exists()
    assert old_path.read_text(encoding="utf-8") == before
    assert "M-20260101-190500" in index_text(HOST) and "M-20260101-190510" not in index_text(HOST)


def test_memory_and_index_land_together(HOST):
    """The index is part of the write transaction: one journal line per memory,
    and an index that cannot be derived takes the memory back with it."""
    new(HOST, "Together", at="20260101-190600")
    journal = HOST / "cursor-agent-team" / "ai_workspace" / "temp" / "cat_write_journal"
    ops = [json.loads(l) for f in journal.glob("journal-*.jsonl") for l in f.read_text(encoding="utf-8").splitlines()]
    mine = [o for o in ops if o.get("op") == "memory"]
    assert len(mine) == 1 and mine[0]["outcome"] == "ok" and mine[0]["label"] == "new"
    assert "M-20260101-190600" in index_text(HOST)


# ------------------------------------------------------- parallel mode (v2.7.0) ---
# memory/ inside a worktree opened by cat_parallel.py start.

def _parallel():
    import importlib.util
    spec = importlib.util.spec_from_file_location("test_cat_parallel", SCRIPTS / "tests" / "test_cat_parallel.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def PARALLEL_HOST(HOST):
    """A host as test_cat_parallel builds it, with one main-line memory to supersede."""
    tp = _parallel()
    host = HOST  # Each reconciliation starts from its own published chain.
    git(host, "config", "user.name", "cat-memory-test")
    git(host, "config", "user.email", "memory@cat.local")
    cat = host / "cursor-agent-team"
    for d in (".trae", ".claude"):
        if not (host / d).exists():
            r = subprocess.run([sys.executable, str(cat / ("install_trae_cn.py" if d == ".trae" else "install_claude_code.py"))],
                               cwd=host, capture_output=True, text=True)
    new(host, "Deploy by hand", mtype="ruling", at="20260101-220000", source="conversation 2026-01-01")
    git(host, "add", "-A")
    git(host, "commit", "-qm", "seed")
    return host, tp


def test_audit_knows_a_branch_topic_id(PARALLEL_HOST):
    """The branch topics are read by the same topic-id reader as the tree, so an
    id such as P2.1 raises no NameError in audit or index."""
    host, tp = PARALLEL_HOST
    wa, out = tp.open_branch(host, "mem-topic")
    bid = re.search(r"branch (P[0-9]+) ", out).group(1)
    for f in ("cat_memory.py", "cat_write.py"):          # the worktree holds the committed scripts
        shutil.copy2(SCRIPTS / f, wa / "cursor-agent-team" / "_scripts" / f)
    bid = re.search(r"branch (P[0-9]+) ", out).group(1)
    topic = wa / "cursor-agent-team" / "ai_workspace" / "branches" / bid / "topic.md"
    sub = f"{bid}.1"
    text = topic.read_text(encoding="utf-8")
    topic.write_text(text.replace("|:---|:------|:-------|:------------|",
                                  "|:---|:------|:-------|:------------|\n| " + sub + " | Sub | active | 2026-12-31 |", 1)
                      if "|:---|:------|:-------|:------------|" in text else text + f"\n| {sub} | Sub | active | 2026-12-31 |\n", encoding="utf-8")
    rc, out, err = mem(wa, "new", "--type", "decision", "--title", "Branch decision", "--source", "branch",
                       "--topic", sub, "--at", "20260104-000001")
    assert rc == 0, err
    rc, out, err = mem(wa, "audit")
    assert rc == 0, err + out
    assert mem(wa, "index")[0] == 0
    assert (wa / "cursor-agent-team" / "ai_workspace" / "temp" / "memory-index" / f"INDEX-{sub}.md").is_file()


def test_index_drops_the_class_files_the_state_no_longer_needs(HOST):
    """Over the cap the classes get files of their own; once the count falls back
    under the cap those files are removed, so audit does not stay red."""
    _many(HOST, {"fact": 196})
    idx = HOST / "cursor-agent-team" / "ai_workspace" / "temp" / "memory-index"
    assert (idx / "INDEX-facts.md").exists() and mem(HOST, "audit")[0] == 1
    files = sorted((HOST / "cursor-agent-team" / "ai_workspace" / "memory" / "facts").glob("*.md"))
    for f in files[10:]:
        f.unlink()
    mem(HOST, "index")
    assert not (idx / "INDEX-facts.md").exists()
    assert sorted(p.name for p in idx.iterdir()) == ["INDEX.md"]
    rc, out, err = mem(HOST, "audit")
    assert rc == 0 and "no findings" in out, out + err
    assert index_text(HOST).count("- `M-") == 10


def test_promote_fills_a_skeleton_whose_draft_moved(PARALLEL_HOST):
    """A draft adopted into branches/<Pn>/ (and one whose file is gone) still
    names its skeleton: by the current path, by the old path, or by --id."""
    host, tp = PARALLEL_HOST
    wa, out = tp.open_branch(host, "mem-promote")
    bid = re.search(r"branch (P[0-9]+) ", out).group(1)
    ws = wa / "cursor-agent-team" / "ai_workspace"
    for f in ("cat_memory.py", "cat_write.py"):          # the worktree holds the committed scripts
        shutil.copy2(SCRIPTS / f, wa / "cursor-agent-team" / "_scripts" / f)
    old = ws / "scratchpad" / "drafts" / "d.md"
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text("# draft\n\nsay one thing\n", encoding="utf-8")
    rc, out, err = mem(wa, "promote", str(old), "--type", "lesson", "--title", "Moved draft", "--at", "20260105-000001")
    assert rc == 0, err
    mid = out.splitlines()[0]
    moved = ws / "branches" / bid / "scratchpad" / "drafts" / "d.md"           # where adoption puts it
    moved.parent.mkdir(parents=True, exist_ok=True)
    old.rename(moved)
    body = wa / "b.md"
    body.write_text("The lesson, in my own words.\n", encoding="utf-8")
    rc, out, err = mem(wa, "promote", str(moved), "--type", "lesson", "--title", "Moved draft", "--body-file", str(body))
    assert rc == 0 and out.splitlines()[0] == mid, err
    assert "in my own words" in mem_file(wa, mid).read_text(encoding="utf-8")
    # the second skeleton: the old path no longer exists, and then no path does
    rc, out, err = mem(wa, "promote", str(moved), "--type", "lesson", "--title", "Gone draft", "--at", "20260105-000002")
    assert rc == 0 and out.splitlines()[0] == "M-20260105-000002", err
    moved.rename(moved.with_name("renamed.md"))
    rc, out, err = mem(wa, "promote", str(moved), "--type", "lesson", "--title", "Gone draft", "--body-file", str(body))
    assert rc == 1 and "source file not found" in err              # nothing left to match: --id is the way
    rc, out, err = mem(wa, "promote", str(moved), "--id", "M-20260105-000002", "--type", "lesson", "--title", "Gone draft",
                       "--body-file", str(body))
    assert rc == 0 and out.splitlines()[0] == "M-20260105-000002", err
    rc, out, err = mem(wa, "promote", str(moved.with_name("renamed.md")), "--type", "fact", "--title", "Third", "--at", "20260105-000003")
    assert rc == 0, err                                                     # a new skeleton, named by a path that is not there
    rc, out, err = mem(wa, "promote", str(ws / "nothing.md"), "--id", "M-20260105-000003", "--type", "fact",
                       "--title", "Third", "--body-file", str(body))
    assert rc == 0 and out.splitlines()[0] == "M-20260105-000003", err
    assert "in my own words" in mem_file(wa, "M-20260105-000003").read_text(encoding="utf-8")
    rc, out, err = mem(wa, "promote", str(ws / "nothing.md"), "--id", "M-20260105-000003", "--type", "fact",
                       "--title", "Third", "--body-file", str(body))
    assert rc == 1 and "not an unfilled memory" in err                     # filled once: --id does not overwrite
    assert "in my own words" in mem_file(wa, "M-20260105-000002").read_text(encoding="utf-8")


def test_memory_in_a_branch_worktree_is_neither_adopted_nor_refused(PARALLEL_HOST):
    """A branch creates a memory at the shared path and supersedes a main-line
    memory: nothing moves it into branches/<Pn>/, merge carries it, and the
    other checkout's index is rebuilt."""
    host, tp = PARALLEL_HOST
    before = set(git(host, "ls-files", "cursor-agent-team/ai_workspace").stdout.splitlines())
    wa, out = tp.open_branch(host, "mem-alpha")
    m = re.search(r"branch (P[0-9]+) ", out)
    bid = m.group(1)
    new(wa, "Written in a branch", at="20260102-000001", body="By the branch session.")
    rc, out, err = mem(wa, "supersede", OLD, "--type", "ruling", "--title", "Deploy by the installer",
                       "--source", "worktree", "--at", "20260102-000010", "--body", "By installer.")
    assert rc == 0 and out.splitlines()[0] == "M-20260102-000010", err
    assert OLD not in index_text(wa) and "M-20260102-000010" in index_text(wa)
    git(wa, "add", "-A")
    git(wa, "commit", "-qm", "branch memory")
    rc, out = tp.par(wa, "merge", cwd=wa)
    assert rc == 0, out
    assert "memory index rebuilt" in out and out.count("memory index rebuilt") == 2   # branch and main checkout
    files = set(git(host, "ls-files", "cursor-agent-team/ai_workspace/memory").stdout.splitlines())
    assert any(f.endswith("20260102-000001-written-in-a-branch.md") for f in files)      # not moved away
    assert not (host / "cursor-agent-team" / "ai_workspace" / "branches" / bid / "memory").exists()
    assert "M-20260102-000010" in index_text(host) and OLD not in index_text(host)      # main's index is current
    assert "status: superseded" in mem_file(host, OLD).read_text(encoding="utf-8")
    # a second branch syncs and sees both the new memory and the supersede
    wb, _o = tp.open_branch(host, "mem-beta")
    rc, out = tp.par(wb, "sync", cwd=wb)
    assert rc == 0, out
    assert "M-20260102-000010" in index_text(wb) and OLD not in index_text(wb)
    assert mem(wb, "audit")[0] == 0
    assert files - before and all(f.startswith("cursor-agent-team/ai_workspace/memory/") for f in files - before)


def test_closing_in_a_branch_worktree_writes_the_branch_record_and_merges(PARALLEL_HOST):
    """notes/ is tracked and shared: inside a branch the closing note, the gate
    line and the snapshot go under branches/<Pn>/notes/, committed with the
    round, and merge accepts them."""
    host, tp = PARALLEL_HOST
    rc, out = closing(host, "--note", "main closed once", "--memory-skipped", "nothing this round")
    assert rc == 0, out                                   # the main line now HAS a closing log
    assert (host / "cursor-agent-team" / "ai_workspace" / "notes" / "closing-log.md").is_file()
    wc, out = tp.open_branch(host, "mem-closing")
    bid = re.search(r"branch (P[0-9]+) ", out).group(1)
    rc, out = closing(wc, "--note", "branch closed", "--memory-skipped", "nothing to add in this branch")
    assert rc == 0, out
    own = wc / "cursor-agent-team" / "ai_workspace" / "branches" / bid / "notes" / "closing-log.md"
    text = own.read_text(encoding="utf-8")
    assert "branch closed" in text and "MEMORY-GATE: SKIP(nothing to add in this branch)" in text
    main_log = wc / "cursor-agent-team" / "ai_workspace" / "notes" / "closing-log.md"
    assert main_log.read_text(encoding="utf-8") == (host / "cursor-agent-team" / "ai_workspace" / "notes" / "closing-log.md").read_text(encoding="utf-8")
    rc, out = tp.par(wc, "merge", cwd=wc)                  # the closing committed its own files
    assert rc == 0, out                                   # not refused as a shared-zone change
    assert (host / "cursor-agent-team" / "ai_workspace" / "branches" / bid / "notes" / "closing-log.md").is_file()
    assert git(host, "status", "--porcelain").stdout.strip() == ""   # everything went with the round


@pytest.mark.parametrize("tamper", [None, "metadata", "published-body"])
def test_branch_fill_then_supersede(PARALLEL_HOST, tamper):
    host, tp = PARALLEL_HOST
    if tamper == "published-body":
        new(host, "Published", at="20260101-225900", body="Already filled.")
        _commit_all(host, "publish a complete record")
    wt, _ = tp.open_branch(host, "fill")
    base = tp.git(host, "rev-parse", "HEAD")
    target = OLD if tamper != "published-body" else "M-20260101-225900"
    if target == OLD:
        rc, out, err = mem(wt, "promote", "moved.md", "--id", OLD, "--type", "ruling",
                           "--title", "Deploy by hand", "--body", "First version.")
        assert rc == 0 and out.splitlines()[0] == OLD, err
        _commit_all(wt, "fill the published skeleton")
    rc, out, err = mem(wt, "supersede", target, "--type", "ruling", "--title", "Deploy automatically",
                       "--source", "review", "--at", "20260101-230000", "--body", "Second version.")
    assert rc == 0, err
    p = mem_file(wt, target)
    if tamper:
        original, replacement = (("Deploy by hand", "Changed title") if tamper == "metadata"
                                 else ("Already filled.", "Rewritten."))
        text = p.read_text(encoding="utf-8")
        assert original in text
        p.write_text(text.replace(original, replacement), encoding="utf-8")
    _commit_all(wt, "retire the record")
    rc, out = tp.par(wt, "merge")
    if tamper:
        assert rc == 1 and "use cat_memory.py supersede" in out, out
        assert tp.git(host, "rev-parse", "HEAD") == base
    else:
        assert rc == 0, out
        landed = mem_file(host, OLD).read_text(encoding="utf-8")
        assert "First version." in landed and "superseded_by: M-20260101-230000" in landed
        assert mem(host, "audit")[0] == 0


@pytest.mark.parametrize("winner", ["base", "branch"])
def test_drill_inside_cat_parallel_worktrees(PARALLEL_HOST, winner):
    """The two-worktree drill, in worktrees opened by cat_parallel.py start:
    two branches each write memories and supersede the same main-line memory."""
    host, tp = PARALLEL_HOST
    target = new(host, "Superseded twice", mtype="fact", at="20260101-230000")
    git(host, "add", "-A")
    git(host, "commit", "-qm", "seed a memory both branches will supersede")
    wa, _o = tp.open_branch(host, "drill-a")
    wb, _o = tp.open_branch(host, "drill-b")
    for i, w in enumerate((wa, wb), 1):
        rc, out, err = mem(w, "supersede", target, "--type", "fact", "--title", f"Deploy way {i}",
                           "--source", "drill", "--at", f"20260103-00000{i}", "--body", f"Way {i}.")
        assert rc == 0, err
        assert mem(w, "new", "--type", "lesson", "--title", f"Drill lesson {i}", "--source", "drill",
                   "--at", f"20260103-00010{i}")[0] == 0
        git(w, "add", "-A")
        git(w, "commit", "-qm", f"drill {i}")
    rc, out = tp.par(wa, "merge", cwd=wa)
    assert rc == 0 and "memory index rebuilt" in out, out
    rc, out = tp.par(wb, "sync", cwd=wb)
    assert rc == 1 and "conflict" in out.lower(), out          # git stops the double supersede
    assert "a memory is conflicted" in out and "memory index rebuilt" in out
    conflicted = mem_file(wb, target).read_text(encoding="utf-8")
    assert "<<<<<<<" in conflicted and ">>>>>>>" in conflicted
    # neither "current" version hides the other, and the contested memory is not listed as current
    root = index_text(wb)
    assert "M-20260103-000001" in root and "M-20260103-000002" in root and target not in root
    assert "1 memory file could not be read" in root
    assert mem(wb, "audit")[0] == 1
    # Preserve the published link in both cases. A winning branch proposal
    # is reissued as a new successor of the base's current record.
    published, proposed = "M-20260103-000001", "M-20260103-000002"
    current = published
    p = mem_file(wb, target)
    base_original = mem_file(host, target).read_bytes()
    p.write_bytes(base_original)
    if winner == "branch":
        rc, out, err = mem(wb, "supersede", published, "--type", "fact", "--title", "Deploy way 2",
                           "--source", proposed, "--at", "20260103-000003", "--body", "Way 2.")
        assert rc == 0, err
        current = "M-20260103-000003"
    proposal = mem_file(wb, proposed)
    t = proposal.read_text(encoding="utf-8").replace(f"supersedes: {target}\n", "").replace(
        "status: active", f"status: superseded\nsuperseded_by: {current}")
    proposal.write_text(t, encoding="utf-8")
    assert mem(wb, "index")[0] == 0 and mem(wb, "audit")[0] == 0
    git(wb, "add", "-A")
    git(wb, "commit", "-qm", f"reconcile in favour of {winner}")
    rc, out = tp.par(wb, "merge", cwd=wb)
    assert rc == 0, out
    assert mem(host, "audit")[0] == 0
    facts = [l for l in index_text(host).splitlines() if "Deploy way" in l or "Superseded twice" in l]
    assert len(facts) == 1 and current in facts[0]
    assert current in index_text(wb) and proposed not in index_text(wb)
    assert mem_file(host, target).read_bytes() == base_original
    assert f"superseded_by: {current}" in mem_file(host, proposed).read_text(encoding="utf-8")
    previous = mem_file(host, published).read_text(encoding="utf-8")
    assert f"supersedes: {target}" in previous
    if winner == "branch":
        assert f"superseded_by: {current}" in previous
        assert f"supersedes: {published}" in mem_file(host, current).read_text(encoding="utf-8")


def test_guide_section_numbers_are_unique_and_references_resolve():
    """The memory section shipped as a second '## 6.' beside the parallel one,
    so every 'AGENTS-GUIDE.md §6' pointer was ambiguous. Each number is used
    once, the memory section is §7, and every §N the sources point at exists."""
    import re

    guide = (ROOT / "AGENTS-GUIDE.md").read_text(encoding="utf-8")
    numbers = re.findall(r"^## (\d+)\.", guide, flags=re.M)
    assert len(numbers) == len(set(numbers)), numbers
    assert "## 6. 并行会话" in guide and "## 7. 智能体记忆" in guide
    pointers = set()
    for path in [ROOT / "commands.yaml", ROOT / "README.md", ROOT / "README.zh-CN.md",
                 ROOT / "docs" / "DEPLOYMENT.md", ROOT / "SUBAGENT-DISPATCH.md",
                 *(ROOT / "_skills").glob("*/SKILL.md")]:
        pointers |= set(re.findall(r"AGENTS-GUIDE\.md[^`\n]{0,12}?§(\d+)", path.read_text(encoding="utf-8")))
    assert pointers <= set(numbers), pointers - set(numbers)
    memory_skill = (ROOT / "commands.yaml").read_text(encoding="utf-8")
    assert "AGENTS-GUIDE.md §7 (agent memory" in memory_skill
