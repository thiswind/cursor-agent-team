"""cat_parallel.py — parallel sessions for CAT (v2.7.0).

Three layers, in the order they are built:

  unit    the pieces: branch-number allocation, board file names, the
          validator's prefix rule (R7)
  guard   every refusal the design lists must hold, and the branch
          redirect must put a session's memory under branches/<Pn>/
  drill   a real repository: a main checkout and two linked worktrees,
          three sessions go through start, topic round, board post, merge,
          sync, reply and close

The drill asserts the four things the design names:
  1. the two branch topic files grow without seeing each other
  2. board messages travel in both directions
  3. the main topic tree was changed by the main session only
  4. after close no worktree is left
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
PRODUCT = SCRIPTS.parent
PAR = SCRIPTS / "cat_parallel.py"
CAT = "cursor-agent-team"
GIT_ID = ["-c", "user.name=cat-test", "-c", "user.email=cat@test.invalid",
          "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"]


def run(script, *args, cwd, stdin=None):
    r = subprocess.run([sys.executable, "-B", str(script), *args], cwd=str(cwd),
                       input=stdin, capture_output=True, text=True, timeout=300)
    return r.returncode, r.stdout + r.stderr


def par(root, *args, cwd=None):
    return run(root / CAT / "_scripts" / "cat_parallel.py", *args, cwd=cwd or root)


def gw(root, *args, cwd=None):
    rc, out = run(root / CAT / "_scripts" / "cat_write.py", *args, cwd=cwd or root)
    starts = [i for i, l in enumerate(out.splitlines()) if l.startswith("{")]
    for i in reversed(starts):
        try:
            return rc, json.loads("\n".join(out.splitlines()[i:]))
        except json.JSONDecodeError:
            continue
    return rc, {"ok": False, "raw": out}


def git(root, *args):
    r = subprocess.run(["git", "-c", "core.quotepath=false", *GIT_ID, *args], cwd=str(root),
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout.strip()


def commit(root, msg):
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", msg)


def ws(root):
    return root / CAT / "ai_workspace"


# ---------------------------------------------------------------- fixtures --

@pytest.fixture(scope="module")
def template(tmp_path_factory):
    """One copy of the product tree per module; each host is a cheap copy."""
    tpl = tmp_path_factory.mktemp("tpl") / CAT
    shutil.copytree(PRODUCT, tpl, ignore=shutil.ignore_patterns(
        ".git", "ai_workspace", "__pycache__", "*.pyc", ".pytest_cache", ".venv"))
    return tpl


def make_host(tmp: Path, tpl: Path, install=True) -> Path:
    """A real host in the plain-directory form: <host>/ is a git repo on
    `main`, <host>/cursor-agent-team/ the product, installed the way a
    host is (the Trae CN installer builds ai_workspace/ and the layer)."""
    host = tmp / "host"
    shutil.copytree(tpl, host / CAT)
    (host / "README.md").write_text("# host\n", encoding="utf-8")
    git(host, "init", "-q", "-b", "main")
    git(host, "config", "user.name", "cat-test")
    git(host, "config", "user.email", "cat@test.invalid")
    if install:
        rc, out = run(host / CAT / "install_trae_cn.py", cwd=host)
        assert rc == 0, out[-800:]
        (host / ".gitignore").write_text(".trae/\n", encoding="utf-8")
    commit(host, "init")
    return host


def open_branch(host, name):
    """`start` from the main checkout: (worktree path, output)."""
    rc, out = par(host, "start", "--name", name, cwd=host)
    assert rc == 0, out
    m = re.search(r"branch (P[0-9]+) \((.*)\) opened", out)
    assert m, out
    return host / ".cat" / "worktrees" / f"{m.group(1)}-{name}", out


def branch_round(root, bid, extra_topic=None, note=None):
    """One topic round in a branch, the way a session does it: the new
    file is composed in a scratch file, then lands through the gateway."""
    topic = ws(root) / "branches" / bid / "topic.md"
    base = hashlib.sha256(topic.read_bytes()).hexdigest()
    text = topic.read_text(encoding="utf-8")
    today = text.rsplit("Last Updated**: ", 1)[1].strip()
    if extra_topic:
        text = text.replace(
            "## Topic Index\n",
            f"### [{bid}.1] {extra_topic}\n\n- **Status**: in_progress\n- Timeline:\n"
            f"  - round_01 ({today}): opened in branch {bid}.\n\n## Topic Index\n")
        text = text.replace(
            f"| [{bid}] |",
            f"| [{bid}.1] | {extra_topic} | in_progress | {today} |\n| [{bid}] |")
    if note:
        marker = "**Last Updated**"
        text = text.replace(marker, f"- round_02 ({today}): {note}\n\n{marker}", 1)
    src = ws(root) / "temp" / f"round_{bid}.md"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text(text, encoding="utf-8")
    rc, res = gw(root, "branch-topic", str(src), "--branch", bid, "--base", base, cwd=root)
    assert rc == 0 and res.get("success"), res


def post(root, to, subject, body):
    src = ws(root) / "temp" / "body.md"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text(body, encoding="utf-8")
    rc, out = par(root, "board", "post", "--to", to, "--subject", subject,
                  "--body-file", str(src), cwd=root)
    assert rc == 0, out
    m = re.search(r"\(id (\d{8}-\d{6}-(?:main|P\d+)-\d{3})\)", out)
    assert m, out
    return m.group(1)


# -------------------------------------------------------------------- unit --

def test_branch_numbers_are_allocated_serially(tmp_path, template):
    host = make_host(tmp_path, template)
    rc, out = par(host, "start", "--name", "one", cwd=host)
    assert rc == 0, out
    assert "| P2 | one | cat/P2-one | main | active |" in (ws(host) / "branches/INDEX.md").read_text()
    rc, out = par(host, "start", "--name", "two", cwd=host)
    assert rc == 0, out
    reg = (ws(host) / "branches/INDEX.md").read_text()
    assert "| P3 | two | cat/P3-two | main | active |" in reg
    # a stale number that only survives as a branch ref is not reused
    git(host, "branch", "cat/P4-leftover")
    rc, out = par(host, "start", "--name", "three", cwd=host)
    assert rc == 0, out
    assert "| P5 | three |" in (ws(host) / "branches/INDEX.md").read_text()


def test_three_posts_in_one_second_get_three_file_names(tmp_path, template):
    host = make_host(tmp_path, template)
    ids = [post(host, "all", "same second", f"body {i}") for i in range(3)]
    assert len(set(ids)) == 3 and all(re.fullmatch(r"\d{8}-\d{6}-main-\d{3}", i) for i in ids)
    files = sorted(p.name for p in (ws(host) / "board").glob("*.md") if p.name != "README.md")
    assert files == [f"{i}-same-second.md" for i in ids]   # three posts inside one second
    for f in files:
        head = (ws(host) / "board" / f).read_text(encoding="utf-8").splitlines()
        mid = next(i for i in ids if f.startswith(i))
        assert head[0] == "id: " + mid and head[5] == "refs: "


@pytest.mark.parametrize("content, ok, foreign", [
    ("### [P2] root\n| [P2] | r |\n| [P2.1] | a |\n### [P2.1.3] deep\n", True, []),
    ("### [P2] root\n### [P3.1] other branch\n", False, ["P3.1"]),
    ("### [P2] root\n| [A] | main line |\n", False, ["A"]),
    ("### [P2] root\n| [P23] | look-alike |\n", False, ["P23"]),
])
def test_validator_prefix_rule(content, ok, foreign):
    sys.path.insert(0, str(SCRIPTS))
    import validate_topic_tree as vtt
    errors = vtt.check_r7_branch_prefix(content, "P2")
    assert (not errors) is ok, errors
    if foreign:
        assert all(f in errors[0] for f in foreign), errors
    # a bad branch number is refused rather than matched loosely
    assert vtt.check_r7_branch_prefix("", "2")[0].startswith("R7 violation")


def test_main_tree_id_extraction_is_unchanged():
    """The branch prefix (letter + number) is invisible to the main tree's
    patterns: a session that mentions [P2.1] in discussion_topics.md does
    not create a topic there, exactly as before v2.7.0."""
    sys.path.insert(0, str(SCRIPTS))
    import validate_topic_tree as vtt
    assert vtt.extract_topic_ids("| A | x |\n### [A.1] y\nsee [P2.1]\n") == {"A", "A.1"}
    assert vtt.extract_topic_ids("### [P2.1]\n| P2 |\n", "P2") == {"P2.1", "P2"}


def test_r1_reads_branch_ids(tmp_path):
    """Lost-update guard for a branch file: a round that drops a topic the
    base already had is refused, because R1 now sees P-prefixed ids."""
    sys.path.insert(0, str(SCRIPTS))
    import validate_topic_tree as vtt
    old = "### [P2] root\n### [P2.1] child\n**Last Updated**: 2026-12-31\n"
    new = "### [P2] root\n**Last Updated**: 2026-12-31\n"
    res = vtt.validate_content(old, new, branch="P2")
    assert not res["valid"] and "P2.1" in res["errors"][0], res
    assert vtt.validate_content(old, old + "\n", branch="P2")["valid"]


# ------------------------------------------------------------------- guard --

def test_start_refuses_the_submodule_form(tmp_path, template):
    host = make_host(tmp_path, template)
    # turn the product dir into a registered gitlink
    shutil.rmtree(host / ".git")
    git(host / CAT, "init", "-q")
    git(host / CAT, "add", "-A")
    git(host / CAT, "commit", "-q", "-m", "upstream")
    git(host, "init", "-q")
    git(host, "add", "-A")
    git(host, "commit", "-q", "-m", "gitlink")
    rc, out = par(host, "start", "--name", "nope", cwd=host)
    assert rc == 1
    assert "submodule" in out and "plain directory" in out
    assert not (host / ".cat").exists()
    assert not (host / CAT / "ai_workspace/branches/INDEX.md").exists()


def test_start_refuses_a_duplicate_name(tmp_path, template):
    host = make_host(tmp_path, template)
    assert par(host, "start", "--name", "same", cwd=host)[0] == 0
    rc, out = par(host, "start", "--name", "same", cwd=host)
    assert rc == 1 and "already exists" in out
    assert "P3" not in (ws(host) / "branches/INDEX.md").read_text()


def test_start_refuses_a_dirty_registry_and_a_bad_name(tmp_path, template):
    host = make_host(tmp_path, template)
    assert par(host, "start", "--name", "first", cwd=host)[0] == 0
    reg = ws(host) / "branches/INDEX.md"
    reg.write_text(reg.read_text(encoding="utf-8") + "edited by hand\n", encoding="utf-8")
    rc, out = par(host, "start", "--name", "second", cwd=host)
    assert rc == 1 and "uncommitted changes" in out
    git(host, "checkout", "--", f"{CAT}/ai_workspace/branches/INDEX.md")
    for bad in ("../escape", "a b", "P7", "x" * 41):
        rc, out = par(host, "start", "--name", bad, cwd=host)
        assert rc == 1, bad
    assert not (host / ".cat" / "worktrees" / "P3-second").exists()


def test_start_ignores_dot_cat_locally_not_in_the_host_gitignore(tmp_path, template):
    host = make_host(tmp_path, template)
    assert par(host, "start", "--name", "one", cwd=host)[0] == 0
    assert git(host, "status", "--porcelain") == ""
    assert ".cat" in (host / ".git" / "info" / "exclude").read_text()
    assert "cat" not in (host / ".gitignore").read_text()


def test_shared_memory_paths_are_adopted_into_the_branch_directory(tmp_path, template):
    """A session follows the path a skill names (ai_workspace/notes/,
    scratchpad/needs/). The main line's files there stay readable; the
    branch's own new files are carried into branches/<Pn>/ by the next
    cat_parallel command. No link, no repository setting is involved."""
    host = make_host(tmp_path, template)
    (ws(host) / "scratchpad" / "needs").mkdir(parents=True, exist_ok=True)
    (ws(host) / "notes" / "main-note.md").write_text("from main\n", encoding="utf-8")
    (ws(host) / "scratchpad" / "needs" / "main-ledger.md").write_text("main ledger\n", encoding="utf-8")
    commit(host, "main memory")
    before_ext = (host / ".git/config").read_text()
    wt, _ = open_branch(host, "alpha")
    W = ws(wt)
    assert (W / "notes" / "main-note.md").read_text() == "from main\n"      # readable
    config = (host / ".git/config").read_text()
    assert "worktreeConfig" not in config and "extensions" not in config
    assert (host / ".git/config").read_text() == before_ext
    # a skill names the literal path; the session writes there
    (W / "scratchpad/needs").mkdir(parents=True, exist_ok=True)
    (W / "scratchpad/needs/issue-20261231.md").write_text("branch ledger\n", encoding="utf-8")
    (W / "notes/closing-log.md").write_text("branch note\n", encoding="utf-8")
    (W / "scratchpad/drafts").mkdir(parents=True, exist_ok=True)
    (W / "scratchpad/drafts/d.md").write_text("draft\n", encoding="utf-8")
    rc, out = par(wt, "status", cwd=wt)
    assert rc == 0 and "adopted 3" in out, out
    B = W / "branches/P2"
    assert (B / "scratchpad/needs/issue-20261231.md").read_text() == "branch ledger\n"
    assert (B / "notes/closing-log.md").read_text() == "branch note\n"
    assert (B / "scratchpad/drafts/d.md").read_text() == "draft\n"
    assert not (W / "notes/closing-log.md").exists()
    # git is a plain worktree here: add by path works, nothing is hidden
    git(wt, "add", f"{CAT}/ai_workspace/branches/P2/notes/closing-log.md")
    (W / "scratchpad/drafts").mkdir(exist_ok=True)
    (W / "scratchpad/drafts/second.md").write_text("second\n", encoding="utf-8")
    (W / "scratchpad/invented").mkdir()
    (W / "scratchpad/invented/x.md").write_text("x\n", encoding="utf-8")
    git(wt, "add", "-A")                                    # committed at the shared paths by mistake
    git(wt, "commit", "-q", "-m", "memory at shared paths")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 0 and "moved 2 file(s) this branch added" in out, out   # merge carries additions home
    assert not (W / "scratchpad/invented/x.md").exists()
    base_files = set(git(host, "ls-files", "--", f"{CAT}/ai_workspace").splitlines())
    assert f"{CAT}/ai_workspace/branches/P2/scratchpad/needs/issue-20261231.md" in base_files
    assert f"{CAT}/ai_workspace/branches/P2/notes/closing-log.md" in base_files
    assert f"{CAT}/ai_workspace/branches/P2/scratchpad/invented/x.md" in base_files
    assert git(host, "status", "--porcelain") == ""
    assert not any(f"{CAT}/ai_workspace/scratchpad/invented/" in f or f"{CAT}/ai_workspace/scratchpad/drafts/second" in f
                   for f in base_files)
    assert (ws(host) / "notes" / "main-note.md").read_text() == "from main\n"
    assert not (ws(host) / "notes" / "closing-log.md").exists()
    assert (ws(host) / "scratchpad/needs/main-ledger.md").read_text() == "main ledger\n"


def test_adoption_preserves_staged_deletions_at_both_ends(tmp_path, template):
    host = make_host(tmp_path, template)
    note = "notes/主线 旧笔记.md"
    (ws(host) / note).write_text("main\n", encoding="utf-8")
    commit(host, "main note")
    wt, _ = open_branch(host, "preserve")
    src, branch = ws(wt) / note, ws(wt) / "branches/P2"
    dst = branch / "notes/已暂存删除.md"
    dst.parent.mkdir(exist_ok=True)
    dst.write_text("branch\n", encoding="utf-8")
    commit(wt, "branch note")
    git(wt, "rm", "--cached", "--", src.relative_to(wt).as_posix())
    git(wt, "rm", "--", dst.relative_to(wt).as_posix())
    src.write_text("user edits\n", encoding="utf-8")
    fresh = ws(wt) / "notes" / dst.name
    fresh.write_text("new\n", encoding="utf-8")
    head = git(wt, "rev-parse", "HEAD")
    staged = git(wt, "diff", "--cached", "--binary")
    for cmd, expected in (("status", 0), ("adopt", 0), ("sync", 1), ("merge", 1)):
        rc, out = par(wt, cmd)
        assert rc == expected, out
        assert src.read_bytes() == b"user edits\n" and not (branch / note).exists()
        assert fresh.read_bytes() == b"new\n" and not dst.exists()
        assert git(wt, "rev-parse", "HEAD") == head
        assert git(wt, "diff", "--cached", "--binary") == staged


def test_changing_a_main_line_memory_file_is_refused_with_the_reason(tmp_path, template):
    host = make_host(tmp_path, template)
    (ws(host) / "notes").mkdir(parents=True, exist_ok=True)
    (ws(host) / "notes/main-note.md").write_text("from main\n", encoding="utf-8")
    commit(host, "main memory")
    wt, _ = open_branch(host, "alpha")
    (ws(wt) / "notes/main-note.md").write_text("edited by the branch\n", encoding="utf-8")
    commit(wt, "edit")
    before = git(host, "rev-parse", "HEAD")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 1 and "shared memory zone" in out and "另存为新文件" in out, out
    assert git(host, "rev-parse", "HEAD") == before


def test_merge_refuses_changes_at_shared_paths_with_non_ascii_names(tmp_path, template):
    """git quotes a path with non-ASCII characters unless core.quotepath is
    off; with the default on, every startswith() used to miss (review)."""
    host = make_host(tmp_path, template)
    env_quote = dict(os.environ, GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.quotepath",
                     GIT_CONFIG_VALUE_0="true")                      # git's default; the machine may differ
    (ws(host) / "notes").mkdir(parents=True, exist_ok=True)
    (ws(host) / "notes/中文笔记-草稿.md").write_text("from main\n", encoding="utf-8")
    commit(host, "main memory")
    wt, _ = open_branch(host, "alpha")
    (ws(wt) / "notes/中文笔记-草稿.md").write_text("changed by the branch\n", encoding="utf-8")
    (ws(wt) / "crew/sessions").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "crew/sessions/会话").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "crew/sessions/会话/h.md").write_text("x\n", encoding="utf-8")
    (ws(wt) / "branches/P3").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "branches/P3/偷改.md").write_text("x\n", encoding="utf-8")
    (ws(wt) / "branches/P2/okay.md").write_text("x\n", encoding="utf-8")     # the branch's own: fine
    (wt / "space file 中文.txt").write_text("x\n", encoding="utf-8")          # outside ai_workspace: fine
    git(wt, "add", "-A")
    git(wt, "commit", "-q", "-m", "violations")
    before = git(host, "rev-parse", "HEAD")
    r = subprocess.run([sys.executable, "-B", str(wt / CAT / "_scripts" / "cat_parallel.py"), "merge"],
                       cwd=wt, capture_output=True, text=True, env=env_quote)
    assert r.returncode == 1, r.stdout + r.stderr
    out = r.stdout
    assert "notes/中文笔记-草稿.md" in out and "shared memory zone" in out
    assert "crew/sessions/会话/h.md" in out
    assert "branches/P3/偷改.md" in out and "another branch" in out
    assert "branches/P2/okay.md" not in out and "space file" not in out
    assert git(host, "rev-parse", "HEAD") == before


def test_merge_refuses_uncommitted_changes(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    before = git(host, "rev-parse", "HEAD")
    (ws(wt) / "branches/P2/scratchpad/drafts").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "branches/P2/scratchpad/drafts/wip.md").write_text("wip\n", encoding="utf-8")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 1 and "uncommitted" in out
    assert git(host, "rev-parse", "HEAD") == before


def test_merge_leaves_the_base_alone_when_validation_fails(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    branch_round(wt, "P2", "child")
    # bypass the gateway and put a foreign id into the branch file
    topic = ws(wt) / "branches/P2/topic.md"
    topic.write_text(topic.read_text(encoding="utf-8").replace("[P2.1]", "[P3.1]"), encoding="utf-8")
    commit(wt, "foreign id")
    before = git(host, "rev-parse", "HEAD")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 1 and "R7 violation" in out and "validation failed" in out
    assert git(host, "rev-parse", "HEAD") == before


def test_merge_refuses_a_branch_that_touched_the_main_topic_tree(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    tree = ws(wt) / "discussion_topics.md"
    tree.write_text(tree.read_text(encoding="utf-8") + "\nhand edit from a branch\n", encoding="utf-8")
    (ws(wt) / "scratchpad" / "README.md").write_text("edited\n", encoding="utf-8")
    commit(wt, "overreach")
    before = git(host, "rev-parse", "HEAD")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 1
    assert "main session only" in out and "discussion_topics.md" in out
    assert "shared memory zone" in out and "scratchpad/README.md" in out
    assert git(host, "rev-parse", "HEAD") == before


def test_merge_refuses_a_malformed_board_message(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    (ws(wt) / "board").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "board/20261231-100000-P2-001-bad.md").write_text("id: nope\nfrom: P3\nto: all\n", encoding="utf-8")
    commit(wt, "bad board")
    before = git(host, "rev-parse", "HEAD")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 1 and "board message" in out
    assert git(host, "rev-parse", "HEAD") == before


def test_sync_stops_on_a_conflict_and_leaves_it_to_the_session(tmp_path, template):
    host = make_host(tmp_path, template)
    (host / "shared.txt").write_text("one line\n", encoding="utf-8")
    commit(host, "shared file")
    a, _ = open_branch(host, "alpha")
    b, _ = open_branch(host, "beta")
    (a / "shared.txt").write_text("alpha line\n", encoding="utf-8")
    commit(a, "alpha")
    assert par(a, "merge", cwd=a)[0] == 0
    (b / "shared.txt").write_text("beta line\n", encoding="utf-8")
    commit(b, "beta")
    before = git(host, "rev-parse", "HEAD")
    rc, out = par(b, "sync", cwd=b)
    assert rc == 1 and "<<<<<<<" in (b / "shared.txt").read_text()
    assert "stopped on a conflict" in out and "基分支没有被动" in out and "shared.txt" in out
    # merge refuses with the conflict in place, and the base does not move
    rc, out = par(b, "merge", cwd=b)
    assert rc == 1 and "conflicted: shared.txt" in out
    assert git(host, "rev-parse", "HEAD") == before
    # the session resolves it in its own worktree; then both commands pass
    (b / "shared.txt").write_text("alpha line\nbeta line\n", encoding="utf-8")
    git(b, "add", "shared.txt")
    git(b, "commit", "-q", "--no-edit")
    assert par(b, "merge", cwd=b)[0] == 0
    assert "beta line" in (host / "shared.txt").read_text()
    assert git(host, "status", "--porcelain") == ""


def test_board_refusals(tmp_path, template):
    host = make_host(tmp_path, template)
    body = ws(host) / "temp" / "b.md"
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text("hello\n", encoding="utf-8")
    rc, res = gw(host, "board-post", "--to", "everybody", "--subject", "s", "--body-file", str(body))
    assert rc == 1 and "branch number" in res["errors"][0]
    rc, res = gw(host, "board-post", "--to", "all", "--subject", "s")
    assert rc == 1 and "body is empty" in res["errors"][0]
    rc, out = par(host, "board", "reply", "20261231-000000-P9-001", "--body-file", str(body), cwd=host)
    assert rc == 1 and "not found" in out
    assert [p.name for p in (ws(host) / "board").glob("*.md")] == ["README.md"]   # nothing landed


def _ready_to_close(wt):
    """Bring a branch to the state where close may remove it."""
    (ws(wt) / "branches/P2/summary.md").write_text("# P2 — summary\n\ndone.\n", encoding="utf-8")
    git(wt, "add", "-A")
    git(wt, "commit", "-q", "-m", "summary")


def test_close_refuses_until_the_branch_is_clean_and_then_closes(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    (ws(wt) / "branches/P2/scratchpad/drafts").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "branches/P2/scratchpad/drafts/wip.md").write_text("wip\n", encoding="utf-8")
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 1 and "untracked" in out and "summary.md" in out and "wip.md" in out, out
    assert wt.is_dir() and "| active |" in (ws(host) / "branches/INDEX.md").read_text()
    commit(wt, "wip")
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 1 and "unmerged commits" in out and wt.is_dir()
    assert par(wt, "merge", cwd=wt)[0] == 0
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 1 and "summary.md" in out and wt.is_dir()
    _ready_to_close(wt)
    assert par(wt, "merge", cwd=wt)[0] == 0
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 0, out
    assert not wt.exists() and "| closed |" in (ws(host) / "branches/INDEX.md").read_text()


@pytest.mark.parametrize("kind", ["ignored", "untracked", "edited-copy", "uncommitted"])
def test_close_never_discards_what_is_not_committed_and_merged(tmp_path, template, kind):
    """Review must-fix 1: close used to run `git worktree remove` on a
    worktree that still held ignored files. Uncommitted, untracked and
    ignored files all stop it; --force is the only way past and it lists
    what goes."""
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    _ready_to_close(wt)
    assert par(wt, "merge", cwd=wt)[0] == 0
    stray = ws(wt) / "scratchpad/自建目录"
    stray.mkdir(parents=True)
    target = stray / "x.md"
    if kind == "ignored":
        (host / ".git/info/exclude").write_text(f"{CAT}/ai_workspace/scratchpad/自建目录/\n", encoding="utf-8")
        target.write_text("a note nobody committed\n", encoding="utf-8")
    elif kind == "untracked":
        target.write_text("a note nobody committed\n", encoding="utf-8")
    elif kind == "edited-copy":
        target = wt / ".claude/settings.local.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('{"permissions": [{"host": "127.0.0.1:9000", "allow": true}]}\n', encoding="utf-8")
    else:
        target = ws(wt) / "branches/P2/summary.md"
        target.write_text("# P2\n\nchanged after the merge\n", encoding="utf-8")
    before = target.read_text()
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 1, out
    assert "cannot close yet" in out and target.name in out, out
    assert wt.is_dir() and target.read_text() == before        # nothing was touched
    rc, out = par(wt, "close", "--force", cwd=wt)
    assert rc == 0 and "will be discarded" in out and target.name in out, out
    assert not wt.exists()
    assert not target.exists()


def test_close_passes_over_runtime_files_and_untouched_copies(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    _ready_to_close(wt)
    assert par(wt, "merge", cwd=wt)[0] == 0
    for rel in ("cursor-agent-team/ai_workspace/temp/cat_write.lock",
                "cursor-agent-team/ai_workspace/temp/cat_write_journal/journal-2026-12.jsonl",
                "cursor-agent-team/_scripts/__pycache__/x.cpython-312.pyc", ".DS_Store"):
        p = wt / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("runtime\n", encoding="utf-8")
    assert (wt / ".trae/commands/crew.md").is_file()           # copied by start, unchanged
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 0, out
    assert not wt.exists()


def test_two_sessions_starting_at_once_get_different_numbers(tmp_path, template):
    """Review must-fix 2: two starts at once used to take the same number
    and one rollback emptied the registry."""
    host = make_host(tmp_path, template)
    script = host / CAT / "_scripts" / "cat_parallel.py"
    procs = [subprocess.Popen([sys.executable, "-B", str(script), "start", "--name", n], cwd=host,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
             for n in ("alpha", "beta", "gamma")]
    outs = [p.communicate(timeout=300)[0] for p in procs]
    codes = [p.returncode for p in procs]
    assert codes == [0, 0, 0], list(zip(codes, outs))
    reg = (ws(host) / "branches/INDEX.md").read_text(encoding="utf-8")
    rows = sorted(re.findall(r"^\| (P\d+) \| (\w+) \| (cat/\S+) \| main \| active \|", reg, re.M))
    # order is the order the lock was taken; the numbers are what must not collide
    assert [r[0] for r in rows] == ["P2", "P3", "P4"] and len({r[1] for r in rows}) == 3, reg
    assert all(r[2] == f"cat/{r[0]}-{r[1]}" for r in rows), reg
    names = {r[0]: r[1] for r in rows}
    for bid, name in names.items():
        assert (host / ".cat/worktrees" / f"{bid}-{name}").is_dir()
    assert git(host, "log", "--format=%s").count("cat: start branch") == 3
    assert git(host, "status", "--porcelain") == ""
    assert not (host / ".git/cat-parallel.lock").exists()
    rc, out = par(host, "status", cwd=host)
    assert rc == 0 and all(f"| {n} |" in out or n in out for n in ("alpha", "beta", "gamma")), out
    for bid, name in names.items():
        w = host / ".cat/worktrees" / f"{bid}-{name}"
        assert par(w, "close", "--force", cwd=w)[0] == 0, name


def test_a_name_git_refuses_takes_no_branch_number(tmp_path, template):
    host = make_host(tmp_path, template)
    for bad in ("a..b", "a b", "a/b", "a.lock", "-x", "P7", "x" * 41, "a//b", "a~b"):
        rc, out = run(host / CAT / "_scripts" / "cat_parallel.py", "start", f"--name={bad}", cwd=host)
        assert rc == 1 and "unusable branch name" in out, (bad, out)
    assert not (ws(host) / "branches/INDEX.md").exists()
    assert not (host / ".cat").exists()
    assert git(host, "status", "--porcelain") == ""
    rc, out = par(host, "start", "--name", "fine", cwd=host)
    assert rc == 0 and "branch P2 (fine) opened" in out, out


def test_spaces_and_chinese_end_to_end(tmp_path, template):
    """A host path with a space and Chinese characters, a Chinese branch
    name, Chinese file names, through every command."""
    base = tmp_path / "项目 with space"
    base.mkdir()
    host = make_host(base, template)
    rc, out = par(host, "start", "--name", "登录 改造".replace(" ", "_"), cwd=host)
    assert rc == 0, out
    wt = host / ".cat/worktrees/P2-登录_改造"
    assert wt.is_dir()
    branch_round(wt, "P2", "子任务", "第二轮")
    (ws(wt) / "scratchpad/needs").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "scratchpad/needs/需求-20261231.md").write_text("中文台账\n", encoding="utf-8")
    (ws(wt) / "notes/中文 笔记.md").write_text("中文笔记\n", encoding="utf-8")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 1 and "uncommitted" in out, out                    # adopted, now uncommitted
    assert (ws(wt) / "branches/P2/scratchpad/needs/需求-20261231.md").read_text() == "中文台账\n"
    assert (ws(wt) / "branches/P2/notes/中文 笔记.md").is_file()
    post(wt, "all", "中文留言", "正文\n")
    commit(wt, "中文: 第一步")
    rc, out = par(wt, "merge", cwd=wt)
    assert rc == 0, out
    assert "基分支 main 已推进到分叉 P2" in out
    files = git(host, "ls-files", "--", f"{CAT}/ai_workspace/branches").splitlines()
    assert f"{CAT}/ai_workspace/branches/P2/notes/中文 笔记.md" in files
    assert f"{CAT}/ai_workspace/branches/P2/scratchpad/needs/需求-20261231.md" in files
    assert "[P2.1] 子任务" in (ws(host) / "branches/P2/topic.md").read_text(encoding="utf-8")
    rc, out = par(wt, "sync", cwd=wt)
    assert rc == 0 and "已是最新" in out
    rc, out = run(wt / CAT / "_scripts" / "cat_doctor.py", cwd=wt)
    assert rc == 0 and "branch worktree of P2 (登录_改造)" in out, out
    (ws(wt) / "branches/P2/summary.md").write_text("# 小结\n\n完成。\n", encoding="utf-8")
    commit(wt, "中文: 小结")
    assert par(wt, "merge", cwd=wt)[0] == 0
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 0, out
    assert not wt.exists() and git(host, "status", "--porcelain") == ""
    assert "| P2 | 登录_改造 | cat/P2-登录_改造 | main | closed |" in (ws(host) / "branches/INDEX.md").read_text()


# ------------------------------------------------------------------- drill --

def test_drill_three_sessions_in_a_real_repository(tmp_path, template):
    """The real drill of design section 7. CAT_PARALLEL_DRILL_VERBOSE=1
    prints the real outputs of each step."""
    _drill(make_host(tmp_path, template))


VERBOSE = os.environ.get("CAT_PARALLEL_DRILL_VERBOSE") == "1"


def say(*parts):
    """Progress lines of the drill; shown with CAT_PARALLEL_DRILL_VERBOSE=1."""
    if VERBOSE:
        print(*parts)


def _ids(text):
    return re.findall(r"\[(P\d+(?:\.\d+)*)\]", text)


def _drill(host):
    W = ws(host)
    say("=== drill: three sessions — main, P2 alpha, P3 beta ===")

    # --- session main: a topic round on the main tree, then two branches
    main_tree = W / "discussion_topics.md"
    tree_log_before = git(host, "log", "--format=%s", "--", f"{CAT}/ai_workspace/discussion_topics.md")
    text = main_tree.read_text(encoding="utf-8")
    today = text.rsplit("Last Updated**: ", 1)[1].strip()
    main_tree_new = W / "temp" / "main_round.md"
    main_tree_new.parent.mkdir(parents=True, exist_ok=True)
    main_tree_new.write_text(text.replace("**Last Updated**", f"- round_02 ({today}): main session before the split.\n\n**Last Updated**", 1), encoding="utf-8")
    rc, res = gw(host, "topic-round", str(main_tree_new), "--base", hashlib.sha256(text.encode()).hexdigest())
    assert rc == 0 and res.get("success"), res
    commit(host, "main: topic round before the split")

    a, out_a = open_branch(host, "alpha")
    assert "P2" in out_a and "handoff" in out_a and str(a) in out_a
    b, out_b = open_branch(host, "beta")
    assert "P3" in out_b
    say("start:", [l for l in (out_a + out_b).splitlines() if "已开" in l])

    # --- session P2: topic round, memory, a board message, merge
    branch_round(a, "P2", "alpha child", "alpha round two")
    needs = ws(a) / "scratchpad" / "needs"
    needs.mkdir(parents=True, exist_ok=True)
    (needs / "alpha-20261231.md").write_text("alpha ledger\n", encoding="utf-8")
    post(a, "all", "alpha: interface draft", "alpha proposes the interface.\n")
    commit(a, "alpha: step 1")
    rc, out = par(a, "merge", cwd=a)
    assert rc == 0, out
    say("merge P2:", [l for l in out.splitlines() if "已推进" in l or "UNREAD" in l])

    # --- session P3: sync first, then its own round; it never sees P2's topic
    rc, out = par(b, "sync", cwd=b)
    assert rc == 0, out
    assert "UNREAD BOARD MESSAGES (1)" in out and "alpha: interface draft" in out
    assert "P2.1" not in (W / "branches/P3/topic.md").read_text(encoding="utf-8")
    branch_round(b, "P3", "beta child", "beta round two")
    beta = post(b, "P2", "beta: question for alpha", "beta asks alpha about the interface.\n")
    post(b, "main", "beta: request on the main line", "beta asks main to open a main-line topic.\n")
    commit(b, "beta: step 1")
    rc, out = par(b, "merge", cwd=b)
    assert rc == 0, out
    lagging = [l for l in out.splitlines() if "落后基分支" in l]
    say("merge P3:", lagging)

    # --- session P2: behind now; sync brings beta's messages
    rc, out = par(a, "sync", cwd=a)
    assert rc == 0, out
    assert "beta: question for alpha" in out and "UNREAD BOARD MESSAGES" in out
    assert "P3.1" not in (ws(a) / "branches/P2/topic.md").read_text(encoding="utf-8")
    src = ws(a) / "temp" / "reply.md"
    src.write_text("alpha answers beta.\n", encoding="utf-8")
    rc, out = par(a, "board", "reply", beta, "--body-file", str(src), cwd=a)
    assert rc == 0, out
    (ws(a) / "branches/P2/summary.md").write_text("# P2 alpha — summary\n\nalpha is done: interface agreed with beta.\n", encoding="utf-8")
    commit(a, "alpha: reply and summary")
    rc, out = par(a, "merge", cwd=a)
    assert rc == 0, out

    # --- session main: one more main round; it sees everything
    text = main_tree.read_text(encoding="utf-8")
    main_tree_new.write_text(text.replace("**Last Updated**", f"- round_03 ({today}): main session after both branches merged.\n\n**Last Updated**", 1), encoding="utf-8")
    rc, res = gw(host, "topic-round", str(main_tree_new), "--base", hashlib.sha256(text.encode()).hexdigest())
    assert rc == 0 and res.get("success"), res
    commit(host, "main: topic round after the merges")

    # --- session P3: gets the reply, closes; P2 closes
    rc, out = par(b, "sync", cwd=b)
    assert rc == 0, out
    assert "Re: beta: question for alpha" in out and "alpha answers beta" in out
    (ws(b) / "branches/P3/summary.md").write_text("# P3 beta — summary\n\nbeta is done; main was asked for a main-line topic.\n", encoding="utf-8")
    commit(b, "beta: summary")
    assert par(b, "merge", cwd=b)[0] == 0
    rc, out = par(b, "close", cwd=b)
    assert rc == 0, out
    say("close P3:", [l for l in out.splitlines() if "已收尾" in l or "已移除" in l or "已删除" in l])
    rc, out = par(a, "close", cwd=a)
    assert rc == 0, out
    say("close P2:", [l for l in out.splitlines() if "已收尾" in l or "已移除" in l or "已删除" in l])

    # === assertion 1: the two branch topics grew without seeing each other
    t2 = (W / "branches/P2/topic.md").read_text(encoding="utf-8")
    t3 = (W / "branches/P3/topic.md").read_text(encoding="utf-8")
    assert "[P2.1] alpha child" in t2 and "alpha round two" in t2
    assert "[P3.1] beta child" in t3 and "beta round two" in t3
    assert "P3" not in t2 and "P2" not in t3
    assert "alpha" not in t3 and "beta" not in t2
    say("assert 1 topic files — P2 ids:", sorted(_ids(t2)), "| P3 ids:", sorted(_ids(t3)))

    # === assertion 2: board messages travelled both ways
    files = sorted(p.name for p in (W / "board").glob("*.md") if p.name != "README.md")
    subjects = {p.name: p.read_text(encoding="utf-8").splitlines()[4].removeprefix("subject: ")
                for p in (W / "board").glob("*.md") if p.name != "README.md"}
    assert any("alpha: interface draft" in s for s in subjects.values())
    assert any("beta: question for alpha" in s for s in subjects.values())
    assert any("request on the main line" in s for s in subjects.values())
    reply = [f for f, s in subjects.items() if s.startswith("Re: beta")]
    assert len(reply) == 1 and "-P2-" in reply[0]
    head = (W / "board" / reply[0]).read_text(encoding="utf-8").splitlines()[:6]
    rid = re.match(r"\d{8}-\d{6}-P\d+-\d{3}", reply[0]).group(0)
    assert head[0] == f"id: {rid}" and head[1] == "from: P2" and head[2] == "to: P3"
    assert head[5] == f"refs: {beta}"
    assert "alpha answers beta" in "\n".join((W / "board" / reply[0]).read_text(encoding="utf-8").splitlines()[6:])
    say("assert 2 board —", len(files), "files:", files)
    say("           reply header:", head)

    # === assertion 3: the main topic tree was changed by the main session only
    tree_log = git(host, "log", "--format=%s", "--", f"{CAT}/ai_workspace/discussion_topics.md")
    new_rounds = [l for l in tree_log.splitlines() if l not in tree_log_before.splitlines()]
    assert new_rounds and all(l.startswith("main:") for l in new_rounds), new_rounds
    assert "main session after both branches merged" in main_tree.read_text(encoding="utf-8")
    assert "alpha" not in main_tree.read_text(encoding="utf-8")
    say("assert 3 main tree commits since the split:", new_rounds)

    # === assertion 4: after close no worktree is left
    listing = git(host, "worktree", "list", "--porcelain")
    assert listing.count("worktree ") == 1 and str(host) in listing
    assert not (host / ".cat" / "worktrees" / "P2-alpha").exists()
    assert not (host / ".cat" / "worktrees" / "P3-beta").exists()
    assert git(host, "branch", "--list", "cat/*") == ""
    reg = (W / "branches/INDEX.md").read_text(encoding="utf-8")
    assert "| P2 | alpha | cat/P2-alpha | main | closed |" in reg and "| P3 | beta | cat/P3-beta | main | closed |" in reg
    say("assert 4 worktrees:", listing.splitlines(), "| branches:", git(host, "branch", "--list") or "(none)")

    # the branch directories stay in history and nothing is left uncommitted
    assert (W / "branches/P2/summary.md").is_file() and (W / "branches/P3/summary.md").is_file()
    assert (W / "branches/P2/scratchpad/needs/alpha-20261231.md").read_text() == "alpha ledger\n"
    assert git(host, "status", "--porcelain") == ""
    rc, out = par(host, "status", cwd=host)
    assert rc == 0, out
    say("status at the end:", [l for l in out.splitlines() if l.startswith("  P")])
    say("=== drill passed ===")



# ------------------------------------------------- agent memory is tracked --

MEMORY = ("notes/note_x_20261231.md", "plans/PLAN-X-001.md",
           "scratchpad/needs/issue-20261231.md", "scratchpad/drafts/d.md")
RUNTIME = ("temp/cat_write.lock", "temp/cat_write_journal/journal-2026-12.jsonl",
           "notes/old.bak", "inspiration_capital/cards/c1.md",
           "scratchpad/temp/session.response_last.md")


def test_fresh_install_tracks_agent_memory_and_ignores_runtime(tmp_path, template):
    """v2.7.0: ai_workspace is agent memory. A fresh install tracks a note,
    a plan, a habit ledger and a draft; temp/, the write journal, *.bak and
    a scatter card stay ignored."""
    host = make_host(tmp_path, template)
    for rel in MEMORY + RUNTIME:
        p = ws(host) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n", encoding="utf-8")
    def ignored_by_git(rel):
        return subprocess.run(["git", "check-ignore", "-q", f"{CAT}/ai_workspace/{rel}"],
                               cwd=host).returncode == 0
    for rel in MEMORY:
        assert not ignored_by_git(rel), f"{rel} is ignored"
    for rel in RUNTIME:
        assert ignored_by_git(rel), f"{rel} is not ignored"
    commit(host, "memory")
    tracked = set(git(host, "ls-files", "--", f"{CAT}/ai_workspace").splitlines())
    assert {f"{CAT}/ai_workspace/{r}" for r in MEMORY} <= tracked
    assert not [t for t in tracked if any(t.endswith("/" + r) for r in RUNTIME)], tracked


def test_nested_gitignore_documents_the_switch_and_the_runtime_zones():
    text = (PRODUCT / ".gitignore").read_text(encoding="utf-8")
    assert "agent memory, tracked" in text
    active = [l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    for rule in ("ai_workspace/notes/", "ai_workspace/scratchpad/*"):
        assert rule not in active and f"# {rule}" in text, rule     # commented: how to switch back
    for zone in ("ai_workspace/temp/", "ai_workspace/sessions/", "ai_workspace/scratchpad/temp/",
                 "ai_workspace/branches/*/scratchpad/temp/", "ai_workspace/inspiration_capital/cards/**",
                 "ai_workspace/**/*.bak", "ai_workspace/**/*.log"):
        assert zone in active, zone


@pytest.mark.parametrize("edited", [False, True])
def test_installer_brings_a_pristine_old_gitignore_up_and_keeps_an_edited_one(tmp_path, template, edited):
    """The nested .gitignore predates this version on every existing host. An
    unedited v2.6.0 file is brought up to the v2.7.0 policy in place; a file
    with local edits is left alone and the installer names the lines."""
    host = make_host(tmp_path, template, install=False)
    old = (SCRIPTS / "tests" / "fixtures" / "nested-gitignore-v2.6.0.txt").read_text(encoding="utf-8")
    if edited:
        old = old.replace("ai_workspace/temp/\n", "ai_workspace/temp/\n# my own rule\nprivate-stuff/\n")
    (host / CAT / ".gitignore").write_text(old, encoding="utf-8")
    rc, out = run(host / CAT / "install_claude_code.py", cwd=host)
    assert rc == 0, out[-600:]
    now = (host / CAT / ".gitignore").read_text(encoding="utf-8")
    if edited:
        assert now == old                                   # never overwritten
        assert "still excludes agent memory" in out and "# my own rule" not in out
        assert "ai_workspace/scratchpad/*" in out.split("comment out these lines")[1]
        assert "local edits" in out
    else:
        assert now != old and "agent memory is tracked" in now
        assert "# ai_workspace/notes/" in now and "# ai_workspace/scratchpad/*" in now
        assert "ai_workspace/scratchpad/temp/" in now and "ai_workspace/branches/*/scratchpad/temp/" in now
        for kept in ("ai_workspace/temp/", "ai_workspace/sessions/", "ai_workspace/inspiration_capital/cards/**"):
            assert kept in now
        assert "brought up to the v2.7.0 policy" in out
        rc, dout = run(host / CAT / "_scripts" / "cat_doctor.py", cwd=host)
        assert "policy=memory-v2.7" in dout and "[WARN" not in dout, dout
        rc, out2 = run(host / CAT / "install_claude_code.py", cwd=host)     # second run says the same
        assert "v2.7.0 policy (agent memory tracked)" in out2
    # the memory count is printed either way, and nothing was committed
    assert "note/scratchpad file(s) on disk are not tracked yet" in out
    assert git(host, "log", "--format=%s") == "init"


def test_installer_counts_memory_that_is_not_tracked_yet(tmp_path, template):
    host = make_host(tmp_path, template)
    for rel in ("notes/old-note.md", "scratchpad/needs/old-ledger.md", "temp/scratch.log"):
        p = ws(host) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n", encoding="utf-8")
    rc, out = run(host / CAT / "install_trae_cn.py", cwd=host)
    assert rc == 0, out[-400:]
    line = [l for l in out.splitlines() if "file(s) on disk are not tracked yet" in l][0]
    line = re.sub(r"\x1b\[[0-9;]*m", "", line)
    assert re.search(r"\b2 note/scratchpad", line), line     # the log under temp/ is runtime
    rc, out = run(host / CAT / "_scripts" / "cat_doctor.py", cwd=host)
    assert rc == 0, out
    assert "policy=memory-v2.7" in out and "2 file(s) on disk are not tracked yet" in out
    assert "nothing is committed by itself" in out and "main checkout; 0 branch worktree(s)" in out
    assert "[WARN" not in out


def test_doctor_warns_when_the_nested_gitignore_predates_v2_7(tmp_path, template):
    host = make_host(tmp_path, template)
    old = (SCRIPTS / "tests" / "fixtures" / "nested-gitignore-v2.6.0.txt").read_text(encoding="utf-8")
    (host / CAT / ".gitignore").write_text(old, encoding="utf-8")
    rc, out = run(host / CAT / "_scripts" / "cat_doctor.py", cwd=host)
    assert rc == 0, out
    assert "policy=whitelist-v0.24" in out and "predates v2.7.0" in out
    assert "ignored by the nested .gitignore" in out
    # a host that un-comments a zone on purpose has made a decision: no warning
    (host / CAT / ".gitignore").write_text(
        old.replace("ai_workspace/notes/", "# ai_workspace/notes/"), encoding="utf-8")
    rc, out = run(host / CAT / "_scripts" / "cat_doctor.py", cwd=host)
    assert rc == 0 and "[WARN" not in out, out


def test_doctor_names_a_branch_worktree(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    rc, out = run(wt / CAT / "_scripts" / "cat_doctor.py", cwd=wt)
    assert rc == 0, out
    assert "form    : plain-dir" in out
    assert "parallel: branch worktree of P2 (alpha)" in out and "memory goes under" in out
    res = json.loads(run(wt / CAT / "_scripts" / "cat_doctor.py", "--json", cwd=wt)[1])
    assert res["ok"] and res["parallel"] == {"linked": True, "branch": "P2", "open_worktrees": 0,
                                             "detail": res["parallel"]["detail"]}
    rc, out = run(host / CAT / "_scripts" / "cat_doctor.py", cwd=host)
    assert rc == 0 and "main checkout; 1 branch worktree(s) open (P2-alpha)" in out


def test_closing_commits_the_handoff_snapshot_with_the_round(tmp_path, template):
    """Notes are memory now: the snapshot step 4 writes, the closing note and the
    closing log with its memory-gate line (3.0.0) are committed by step 6."""
    host = make_host(tmp_path, template)
    rc, out = run(host / CAT / "_scripts" / "closing_protocol.py", "--note", "wrapped up",
                  "--memory-skipped", "nothing to remember", "--snapshot-title", "wrap-up",
                  "--commit-msg", "close", cwd=host)
    assert rc == 0, out
    files = git(host, "show", "--name-only", "--format=", "HEAD").splitlines()
    snapshots = [f for f in files if "-snapshot-01.md" in f]
    assert len(snapshots) == 1 and snapshots[0].startswith(f"{CAT}/ai_workspace/notes/"), files
    assert f"{CAT}/ai_workspace/notes/closing-log.md" in files, files
    log = (ws(host) / "notes" / "closing-log.md").read_text(encoding="utf-8")
    assert "wrapped up" in log and "MEMORY-GATE: SKIP(nothing to remember)" in log
    assert len(files) == 2, files
    assert git(host, "status", "--porcelain", "--", f"{CAT}/ai_workspace/notes") == ""


def test_script_copies_are_byte_identical():
    """cat_parallel.py and cat_write.py ship in the product tree, the skill
    directory and the WorkBuddy tree: one content everywhere."""
    for name, copies in {
        "cat_parallel.py": ["_scripts/cat_parallel.py",
                            "_skills/cursor-agent-team-parallel/scripts/cat_parallel.py",
                            "_workbuddy/skills/cursor-agent-team-parallel/scripts/cat_parallel.py"],
        "cat_write.py": ["_scripts/cat_write.py",
                         "_skills/cursor-agent-team-writes/scripts/cat_write.py",
                         "_workbuddy/skills/cursor-agent-team-writes/scripts/cat_write.py"],
        "cat_doctor.py": ["_scripts/cat_doctor.py",
                          "_skills/cursor-agent-team-doctor/scripts/cat_doctor.py",
                          "_workbuddy/skills/cursor-agent-team-doctor/scripts/cat_doctor.py"],
    }.items():
        first = (PRODUCT / copies[0]).read_bytes()
        for c in copies[1:]:
            assert (PRODUCT / c).read_bytes() == first, f"{c} differs from {copies[0]}"


def test_the_installed_parallel_copy_runs_from_the_host_layer(tmp_path, template):
    """The copy an installer puts under .trae/skills/ finds the product by
    the caller's directory, not by its own (the #14 defect class)."""
    host = make_host(tmp_path, template)
    copy = host / ".trae/skills/cursor-agent-team-parallel/scripts/cat_parallel.py"
    assert copy.is_file()
    rc, out = run(copy, "start", "--name", "from-layer", cwd=host)
    assert rc == 0, out
    assert (host / ".cat/worktrees/P2-from-layer").is_dir()
    wt = host / ".cat/worktrees/P2-from-layer"
    rc, out = run(copy, "status", cwd=wt)                 # the MAIN checkout's copy, cwd in the worktree
    assert rc == 0 and "you are here" in out, out


def test_close_passes_over_scratchpad_temp_in_the_branch_directory(tmp_path, template):
    """Re-review N1: the skills write response temp files to scratchpad/temp/
    (18 places name it), so a branch has branches/<Pn>/scratchpad/temp/ and
    an ordinary session must be able to close without --force. A file
    anywhere else in the branch directory still stops close."""
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    _ready_to_close(wt)
    assert par(wt, "merge", cwd=wt)[0] == 0
    for rel in ("branches/P2/scratchpad/temp/session.response_last.md",
                "scratchpad/temp/scratch.md"):
        p = ws(wt) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("runtime\n", encoding="utf-8")
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 0, out
    assert not wt.exists()


def test_close_still_stops_on_a_file_outside_the_runtime_list(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    _ready_to_close(wt)
    assert par(wt, "merge", cwd=wt)[0] == 0
    for rel in ("branches/P2/scratchpad/temp/ok.md", "branches/P2/notes/未提交 笔记.md",
                "branches/P2/scratchpad/temperature/kept.md"):     # "temp" only as a whole segment
        p = ws(wt) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x\n", encoding="utf-8")
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 1 and "cannot close yet" in out, out
    assert "未提交 笔记.md" in out and "temperature/kept.md" in out and "temp/ok.md" not in out, out
    assert wt.is_dir()


def test_adoption_commit_takes_only_the_moved_files(tmp_path, template):
    """Re-review N2: the move commit used to be made without a pathspec and
    swept in whatever the session had staged."""
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    (ws(wt) / "notes").mkdir(parents=True, exist_ok=True)
    (ws(wt) / "notes/misplaced.md").write_text("mine\n", encoding="utf-8")
    git(wt, "add", f"{CAT}/ai_workspace/notes/misplaced.md")
    git(wt, "commit", "-q", "-m", "at the shared path")
    head = git(wt, "rev-parse", "HEAD")
    (wt / "other.txt").write_text("unrelated, staged by the session\n", encoding="utf-8")
    (wt / "also-untracked.txt").write_text("unrelated, not even added\n", encoding="utf-8")
    git(wt, "add", "other.txt")
    staged_before = set(git(wt, "diff", "--cached", "--name-only").splitlines())
    assert staged_before == {"other.txt"}
    rc, out = par(wt, "adopt", cwd=wt)
    assert rc == 0 and "moved 1 file(s)" in out, out
    commit = git(wt, "log", "-1", "--format=%s")
    assert commit == "cat: move new memory of P2 into its branch directory", commit
    files = git(wt, "show", "--name-status", "--no-renames", "--format=", "HEAD").splitlines()
    assert files == [f"A\t{CAT}/ai_workspace/branches/P2/notes/misplaced.md",
                     f"D\t{CAT}/ai_workspace/notes/misplaced.md"], files       # the move, and nothing else
    # the session's staged file is exactly as it was: staged, not committed
    assert set(git(wt, "diff", "--cached", "--name-only").splitlines()) == {"other.txt"}
    assert (wt / "other.txt").read_text() == "unrelated, staged by the session\n"
    assert (wt / "also-untracked.txt").exists()
    assert git(wt, "ls-tree", "HEAD", "--", "other.txt") == ""
    assert git(wt, "ls-tree", "HEAD", f"{CAT}/ai_workspace/notes/misplaced.md") == ""
    assert "mine\n" == git(wt, "show", f"HEAD:{CAT}/ai_workspace/branches/P2/notes/misplaced.md") + "\n"


def test_an_edited_copy_is_told_from_the_original_by_content(tmp_path, template):
    """Same size and mtime as the copy start made, different content: close
    must see it as the user's file."""
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "alpha")
    _ready_to_close(wt)
    assert par(wt, "merge", cwd=wt)[0] == 0
    target = wt / ".trae/commands/crew.md"
    st = target.stat()
    text = target.read_text(encoding="utf-8")
    edited = text.replace("Phase", "Phaze")                  # same length
    assert len(edited) == len(text)
    target.write_text(edited, encoding="utf-8")
    os.utime(target, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert target.stat().st_size == st.st_size and int(target.stat().st_mtime) == int(st.st_mtime)
    rc, out = par(wt, "close", cwd=wt)
    assert rc == 1 and "copied then edited" in out and "crew.md" in out, out
    assert wt.is_dir()


def test_host_code_and_protected_rename_endpoints(tmp_path, template):
    host = make_host(tmp_path, template)
    odd = "中文 [1]\t换行\n文档"
    (host / odd).write_text("code", encoding="utf-8")
    (host / "old.py").write_text("old", encoding="utf-8")
    commit(host, "seed business files")
    wt, _ = open_branch(host, "开发")
    (wt / odd).rename(wt / "新 名.py")
    (wt / "old.py").unlink()
    commit(wt, "business renames and deletions")
    reviewed = git(wt, "rev-parse", "HEAD")
    rc, out = par(wt, "merge", "--reviewed", reviewed)
    assert rc == 0, out
    assert (host / "新 名.py").read_text() == "code" and not (host / "old.py").exists()

    (wt / CAT / "VERSION").rename(wt / odd)
    (wt / CAT / "_scripts/cat_doctor.py").write_text("# changed program")
    (wt / "新 名.py").rename(ws(wt) / "plans" / odd)
    (wt / "AGENTS.md").unlink()
    (ws(wt) / "branches/INDEX.md").write_text("forged registry\n")
    (ws(wt) / "branches/P20").mkdir()
    (ws(wt) / "branches/P20/外部.md").write_text("foreign")
    (wt / "ok.py").write_text("business")
    for layer in (".cursor", ".claude", ".trae", ".workbuddy"):
        rule = wt / layer / "rules/中文.md"
        rule.parent.mkdir(parents=True, exist_ok=True)
        rule.write_text("change")
        git(wt, "add", "-f", "--", str(rule))
    commit(wt, "mixed")
    rc, out = par(wt, "merge")
    assert rc == 1 and "ok.py" not in out, out
    for path in ["VERSION", "_scripts/cat_doctor.py", "plans/" + odd, "AGENTS.md", "branches/INDEX.md", "P20/外部.md",
                 ".cursor/", ".claude/", ".trae/", ".workbuddy/"]:
        assert path in out, out
    assert git(host, "rev-parse", "HEAD") == reviewed and not (host / "ok.py").exists()
    assert git(host, "status", "--porcelain") == ""


def test_reviewed_merge_rejects_dirty_main_and_stale_review(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "review")
    (wt / "app.py").write_text("approved")
    commit(wt, "candidate")
    sha = git(wt, "rev-parse", "HEAD")
    (host / "unrelated").write_text("mine")
    git(host, "add", "unrelated")
    old = git(host, "rev-parse", "HEAD")
    assert par(wt, "merge", "--reviewed", sha)[0] == 1
    assert git(host, "rev-parse", "HEAD") == old
    assert git(host, "diff", "--cached", "--name-only") == "unrelated"
    commit(host, "base advanced")
    new = git(host, "rev-parse", "HEAD")
    assert par(wt, "merge", "--reviewed", sha)[0] == 1
    assert git(wt, "rev-parse", "HEAD") == sha
    assert par(wt, "sync")[0] == 0
    assert par(wt, "merge", "--reviewed", sha)[0] == 1
    assert git(host, "rev-parse", "HEAD") == new
    latest = git(wt, "rev-parse", "HEAD")
    assert par(wt, "merge", "--reviewed", latest)[0] == 0
    assert git(host, "rev-parse", "HEAD") == latest


def test_board_is_append_only_and_checks_candidate_references(tmp_path, template):
    host = make_host(tmp_path, template)
    mid = post(host, "all", "main", "hello")
    commit(host, "message")
    wt, _ = open_branch(host, "board")
    original = next((ws(wt) / "board").glob(mid + "*.md"))
    original.rename(ws(wt) / "branches/P2/stolen.md")
    new = post(wt, "main", "answer", "world")
    message = next((ws(wt) / "board").glob(new + "*.md"))
    message.write_text(message.read_text().replace("refs: ", "refs: " + mid))
    commit(wt, "move and dangling reply")
    before = git(host, "rev-parse", "HEAD")
    rc, out = par(wt, "merge")
    assert rc == 1 and mid in out and "invalid board reference" in out, out
    assert git(host, "rev-parse", "HEAD") == before
    assert (ws(host) / "board" / original.name).is_file()


def test_integrated_memory_collision_and_bad_header(tmp_path, template):
    host = make_host(tmp_path, template)
    a, _ = open_branch(host, "a")
    b, _ = open_branch(host, "b")
    for root, kind in [(a, "fact"), (b, "lesson")]:
        rc, out = run(root / CAT / "_scripts/cat_memory.py", "new", "--type", kind,
                      "--title", kind, "--source", "review", "--at", "20270101-101010", cwd=root)
        assert rc == 0, out
        commit(root, kind)
    assert par(a, "merge")[0] == 0
    before = git(host, "rev-parse", "HEAD")
    (ws(b) / "memory/lessons/20270101-120000-错误.md").write_text("broken")
    commit(b, "bad header")
    rc, out = par(b, "merge")
    assert rc == 1 and "duplicate memory id" in out and "错误.md" in out, out
    assert git(host, "rev-parse", "HEAD") == before
    assert git(host, "status", "--porcelain") == ""


def test_handoff_rejects_preview_of_unmerged_summary(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "pending")
    (ws(wt) / "branches/P2/summary.md").write_text("未合入小结\n", encoding="utf-8")
    commit(wt, "pending summary")
    tip = git(wt, "rev-parse", "HEAD")
    git(host, "checkout", "-b", "preview", tip)
    for ids in ((), ("P2",)):
        rc, out = par(host, "handoff", *ids)
        assert rc == 1 and "registered base branch" in out and "未合入小结" not in out, out
    open_branch(host, "on-preview")
    rc, out = par(host, "handoff")
    assert rc == 0 and "P3/summary.md" in out and "未合入小结" not in out, out
    rc, out = par(host, "handoff", "P3", "P2")
    assert rc == 1 and "P3/summary.md" not in out and "未合入小结" not in out, out
    git(host, "checkout", "--detach", tip)
    rc, out = par(host, "handoff", "P2")
    assert rc == 1 and "未合入小结" not in out, out
    git(host, "checkout", "main")
    rc, out = par(host, "handoff")
    assert rc == 0 and "尚无合入的小结" in out and "未合入小结" not in out, out


def test_branch_closing_and_handoff_use_only_owned_files(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "收尾")
    branch = ws(wt) / "branches/P2"
    main_tree = (ws(host) / "discussion_topics.md").read_bytes()
    assert gw(wt, "notes", "--append", "bad", "x.md", "--branch", "P3")[0] == 1
    assert gw(wt, "notes", "--append", "own", "中文.md")[0] == 0
    assert (branch / "notes/中文.md").is_file() and not (ws(wt) / "notes/中文.md").exists()
    assert gw(wt, "index-rebuild")[0] == 1
    assert gw(wt, "topic-read", str(ws(wt) / "temp/main.md"))[0] == 1
    assert gw(host, "notes", "--append", "wrong checkout", "x.md", cwd=wt)[0] == 1
    assert not (ws(host) / "notes/x.md").exists()
    commit(wt, "notes")
    draft = ws(wt) / "temp/draft.md"
    rc, res = gw(wt, "topic-read", str(draft), "--branch", "P2")
    assert rc == 0, res
    draft.write_text(draft.read_text().replace("## Topic Index", "- round_02: change\n\n## Topic Index"))
    close = wt / CAT / "_scripts/closing_protocol.py"
    args = ("--tree-file", str(draft), "--note", "done", "--summary", "交给下一席",
            "--memory-skipped", "short term", "--snapshot-title", "progress")
    old = git(wt, "rev-parse", "HEAD")
    assert run(close, *args, "--tree-base", "missing", cwd=wt)[0] == 1
    assert git(wt, "rev-parse", "HEAD") == old and not (branch / "summary.md").exists()
    (wt / "unrelated").write_text("staged")
    git(wt, "add", "unrelated")
    rc, out = run(close, *args, "--tree-base", res["base"], cwd=wt)
    assert rc == 0, out
    files = git(wt, "show", "--format=", "--name-only", "HEAD").splitlines()
    assert len(files) == 4 and all(f.startswith(f"{CAT}/ai_workspace/branches/P2/") for f in files)
    assert git(wt, "diff", "--cached", "--name-only") == "unrelated"
    assert "round_02" in (branch / "topic.md").read_text()
    assert "done" in (branch / "notes/closing-log.md").read_text()
    assert "交给下一席" not in par(host, "handoff", "P2")[1]
    commit(wt, "separate business file")
    assert par(wt, "close")[0] == 1
    assert par(wt, "merge", "--reviewed", git(wt, "rev-parse", "HEAD"))[0] == 0
    assert par(wt, "close")[0] == 0
    rc, out = par(host, "handoff", "P2")
    assert rc == 0 and "交给下一席" in out and "P2/summary.md" in out
    assert (ws(host) / "discussion_topics.md").read_bytes() == main_tree
    assert git(host, "status", "--porcelain") == ""


def test_two_reviewed_sessions_must_resync_between_fast_forwards(tmp_path, template):
    host = make_host(tmp_path, template)
    a, _ = open_branch(host, "a")
    b, _ = open_branch(host, "b")
    assert par(a, "sync")[0] == 0
    processes = []
    for root, name in ((a, "a.py"), (b, "b.py")):
        (root / name).write_text(name)
        commit(root, name)
    for root in (a, b):
        processes.append(subprocess.Popen(
            [sys.executable, "-B", str(root / CAT / "_scripts/cat_parallel.py"),
             "merge", "--reviewed", git(root, "rev-parse", "HEAD")], cwd=root,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True))
    outputs = [p.communicate(timeout=120)[0] for p in processes]
    codes = [p.returncode for p in processes]
    assert sorted(codes) == [0, 1], outputs
    loser = (a, b)[codes.index(1)]
    assert par(loser, "sync")[0] == 0
    assert par(loser, "merge", "--reviewed", git(loser, "rev-parse", "HEAD"))[0] == 0
    assert all((host / name).read_text() == name for name in ("a.py", "b.py"))
    assert git(host, "status", "--porcelain") == ""


def test_history_loss_and_unpaired_successor_block_integration(tmp_path, template):
    host = make_host(tmp_path, template)
    wt, _ = open_branch(host, "history")
    before = git(host, "rev-parse", "HEAD")
    topic = ws(wt) / "branches/P2/topic.md"
    topic.write_text(topic.read_text().replace("keep this entry", "changed the entry"))
    rc, out = run(wt / CAT / "_scripts/cat_memory.py", "new", "--type", "fact",
                  "--title", "bad", "--source", "review", "--at", "20270101-101010", cwd=wt)
    assert rc == 0, out
    record = next((ws(wt) / "memory/facts").glob("20270101-101010-*.md"))
    record.write_text(record.read_text().replace("status: active",
                      "status: active\nsupersedes: M-19990101-000000"))
    commit(wt, "invalid records")
    rc, out = par(wt, "merge")
    assert rc == 1 and "missing historical rounds" in out and "unpaired supersedes" in out, out
    assert git(host, "rev-parse", "HEAD") == before
    assert git(host, "status", "--porcelain") == ""


def test_context_branch_reads_only_own_notes(tmp_path, template):
    host = make_host(tmp_path, template)
    branch, _ = open_branch(host, "scope")
    (ws(branch) / "notes/closing-log.md").write_text("下一步：主线私有\n")
    folder = ws(branch) / "branches/P2/notes"
    folder.mkdir(exist_ok=True)
    (folder / "closing-log.md").write_text("下一步：本分叉接力\n")
    rc, out = run(branch / CAT / "_scripts/cat_context.py", cwd=branch)
    assert rc == 0 and "本分叉接力" in out and "主线私有" not in out
    rc, out = run(host / CAT / "_scripts/cat_context.py", cwd=branch)
    assert rc and "主线私有" not in out


def test_stale_host_override_cannot_publish_main_file(tmp_path, template, monkeypatch):
    host = make_host(tmp_path, template)
    branch, _ = open_branch(host, "override")
    for checkout in (host, branch):
        (checkout / "same.md").write_text(checkout.name)
    before = git(host, "rev-parse", "HEAD")
    monkeypatch.setenv("CAT_HOST_ROOT", str(host))
    for script_root in (branch, host):
        rc, out = run(script_root / CAT / "_scripts/commit_workspace.py", "same.md", cwd=branch)
        assert rc and "wrong checkout" in out
        assert git(host, "rev-parse", "HEAD") == before


def test_preflight_and_memory_visibility_follow_branch(tmp_path, template):
    host = make_host(tmp_path, template)
    branch, _ = open_branch(host, "visible")
    folder = ws(branch) / "branches/P2"
    (folder / "notes").mkdir(exist_ok=True)
    (folder / "notes/one.md").write_text("one")
    (ws(branch) / "discussion_topics.md").rename(ws(branch) / "old.md")
    rc, out = run(branch / CAT / "_scripts/preflight_check.py", cwd=branch)
    count = len(list((folder / "notes").glob("*.md")))
    assert rc == 0 and "topics[OK]" in out and f"notes[{count}] scope[P2]" in out
    def write_memory(stamp, slug, title, topic, status="active"):
        path = ws(branch) / f"memory/decisions/{stamp}-{slug}.md"
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(f"---\nid: M-{stamp}\ntitle: {title}\ntopic: {topic}\ntype: decision\n"
                        f"date: 2020-01-01\nsources: [note]\nstatus: {status}\n---\nbody\n")
    write_memory("20200101-000001", "mine", "本轮决定", "P2")
    write_memory("20200101-000002", "secret", "本轮决定", "P3.1")
    write_memory("20200101-000003", "secret-bad", "外部错误", "P3", "invalid")
    write_memory("20200101-000004", "secret-collision", "外部编号", "P3")
    write_memory("20200101-000004", "collision", "冲突决定", "P2")
    rc, out = run(branch / CAT / "_scripts/cat_context.py", cwd=branch)
    assert rc == 0 and "本轮决定" in out and "跨域记忆编号冲突" in out
    assert "secret" not in out and "外部" not in out and "冲突决定" not in out
