#!/usr/bin/env python3
"""Cat Parallel - parallel sessions for CAT: one git worktree per session (v2.7.0).

Parallel work is an OPTIONAL mode. A single session keeps working in the
main checkout and nothing changes for it. When work is to be split, the
main session opens one worktree per parallel session:

    python3 cat_parallel.py start --name <name> [--base <branch>]

Each branch gets a number (P2, P3 ...) and three things of its own under
cursor-agent-team/ai_workspace/:

    branches/<Pn>/topic.md      its own topic tree (same format and
                                validator as the main tree; every ID
                                carries the branch prefix: P2, P2.1)
    branches/<Pn>/notes/        its notes, drafts and ledgers
    branches/<Pn>/scratchpad/   (tracked; they travel by merge)
    board/<id>-<slug>.md        the shared message board: one file per
                                message; a reply is a file that refs another

The worktree lives at <host>/.cat/worktrees/<Pn>-<name>/ on branch
cat/<Pn>-<name>; `.cat/` is ignored locally (.git/info/exclude).

Inside the worktree the paths every skill already uses resolve to the
branch directory, so no skill has to remember another path: notes/ and
scratchpad/<habit>/ there are links into branches/<Pn>/. Git is told to
keep the shared copies out of that worktree (sparse-checkout), so two
branches never write the same path.

Commands (run the copy inside the checkout you mean):

    start --name <name> [--base <branch>]   main checkout only
    status                                  branches, ahead/behind, unread
    merge [--message MSG]                   validate, then move the base
    sync                                    merge the base into this branch
    board post --to <Pn|main|all> --subject S [--body-file F]
    board reply <id> [--body-file F]
    board unread [--all]
    close [--keep] [--force]

Writes to the board and to a branch topic file go through cat_write.py.

Exit codes: 0 ok, 1 refused or failed (the base is not moved), 2 usage.
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
CAT_DIR = "cursor-agent-team"
WORKTREE_ROOT = ".cat/worktrees"
BRANCH_PREFIX = "cat/"
REGISTRY = "ai_workspace/branches/INDEX.md"
INCLUDE_FILE = "ai_workspace/parallel/include.txt"
STATE_DIR = "temp/cat_parallel"          # untracked: cursors and redirect state
MAIN = "main"
ACTIVE = "active"
CLOSED = "closed"
FAILED = "failed"

BRANCH_RE = re.compile(r"^P[1-9][0-9]*$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
TOPIC_BRANCH_RE = re.compile(r"^cat/(P[1-9][0-9]*)-(.+)$")

# Memory zones (relative to ai_workspace/). In the main checkout they are
# ordinary tracked directories. In a branch worktree each is replaced by a
# link to branches/<Pn>/<zone>, so a session that follows the path a skill
# names lands in its own directory.
FIXED_ZONES = ("notes", "crew/sessions", "prompt_engineer/sessions", "spec_translator/sessions")
SCRATCHPAD = "scratchpad"
# directories the scaffold and the six habits use; any other directory an
# agent creates under scratchpad/ is adopted the same way on the next run
KNOWN_SCRATCH = ("notes", "analysis", "scripts", "temp", "drafts", "figures", "research",
                 "needs", "reads", "searches", "thinks", "writes", "verify")
HABIT_SCRATCH = ("needs", "reads", "searches", "thinks", "writes", "verify")
# install layers a host usually ignores; a new worktree would have no CAT
INSTALL_LAYERS = (".claude", ".trae", ".cursor", ".workbuddy")


# ---------------------------------------------------------------------------
# Output: Chinese line, English line under it
# ---------------------------------------------------------------------------

def say(zh: str, en: str = "") -> None:
    print(zh)
    if en:
        print(f"  {en}")


def die(zh: str, en: str = "") -> None:
    say(f"拒绝：{zh}", f"REFUSED: {en or zh}")
    sys.exit(1)


# ---------------------------------------------------------------------------
# git and location helpers
# ---------------------------------------------------------------------------

def git(cwd: Path, *args, text=True, input=None):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=text, input=input)


def git_ok(cwd: Path, *args):
    r = git(cwd, *args)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r


def gout(cwd: Path, *args) -> str:
    r = git(cwd, *args)
    return r.stdout.strip() if r.returncode == 0 else ""


def tail(r) -> str:
    return (r.stderr or r.stdout or "").strip()[-300:]


def locate(start: Path):
    """(host root, product dir) of the checkout `start` belongs to: the
    nearest ancestor holding cursor-agent-team/. The worktree the caller
    stands in wins over the one this script was copied from."""
    cands = []
    env = os.environ.get("CAT_HOST_ROOT")
    if env:
        cands.append(Path(env).expanduser())
    if start is not None:
        cands += [start, *start.parents]
    cands += [SCRIPT_DIR, *SCRIPT_DIR.parents]
    for anc in cands:
        if (anc / CAT_DIR / "_scripts" / "cat_write.py").is_file():
            host = anc.resolve()
            return host, host / CAT_DIR
    raise LookupError(f"{start or SCRIPT_DIR} 及其上级目录里没有 {CAT_DIR}/"
                      f"（应能找到 {CAT_DIR}/_scripts/cat_write.py）")


def is_linked(host: Path) -> bool:
    return (host / ".git").is_file()


def main_checkout(host: Path) -> Path:
    """The main worktree: the first one `git worktree list` names."""
    for line in gout(host, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            return Path(line[len("worktree "):]).resolve()
    return host


def current_branch(root: Path) -> str:
    return gout(root, "rev-parse", "--abbrev-ref", "HEAD")


def dirty(root: Path) -> list:
    """`git status --porcelain` lines: modified, staged and untracked files."""
    return [l for l in git(root, "status", "--porcelain").stdout.splitlines() if l.strip()]


def unmerged(root: Path) -> list:
    return [l for l in git(root, "ls-files", "-u").stdout.splitlines() if l.strip()]


def ahead_behind(root: Path, base: str, ref: str):
    """(ahead, behind) of `ref` relative to `base`."""
    m = re.match(r"(\d+)\s+(\d+)", gout(root, "rev-list", "--left-right", "--count", f"{base}...{ref}"))
    return (int(m.group(2)), int(m.group(1))) if m else (0, 0)


def branch_exists(root: Path, branch: str) -> bool:
    return git(root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}").returncode == 0


def gateway(cat: Path, *args) -> dict:
    """Run the write gateway (cat_write.py); its JSON result."""
    r = subprocess.run([sys.executable, "-B", str(cat / "_scripts" / "cat_write.py"), *args],
                       capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "errors": [(r.stdout or r.stderr)[-400:] or "the gateway produced no output"]}


def product_module(cat: Path, name: str):
    """Import a module from this checkout's _scripts/ (never another tree's)."""
    scripts = str(cat / "_scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    return __import__(name)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# Context: where am I, which branch is this
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, host: Path, cat: Path):
        self.host = host
        self.cat = cat
        self.ws = cat / "ai_workspace"
        self.main = not is_linked(host)
        self.bid = self.name = self.branch = None
        if self.main:
            self.base = current_branch(host)
            return
        m = TOPIC_BRANCH_RE.match(current_branch(host))
        if not m:
            self.base = None
            return
        self.bid, self.name = m.group(1), m.group(2)
        self.branch = current_branch(host)
        row = next((r for r in read_registry(self.ws) if r["id"] == self.bid), None)
        self.base = row["base"] if row else None


def context() -> Ctx:
    try:
        host, cat = locate(Path.cwd())
    except LookupError as e:
        die(str(e), "no CAT checkout found here")
    return Ctx(host, cat)


def in_branch(ctx: Ctx) -> None:
    if ctx.main:
        die("这一步要在分叉工作树里运行（.cat/worktrees/<Pn>-<名>/），不是在主检出",
            "run this inside the branch worktree, not in the main checkout")
    if ctx.bid is None:
        die(f"当前分支 {current_branch(ctx.host)} 不是分叉分支（应形如 cat/P2-<名>）",
            "this worktree is not on a cat/<Pn>-<name> branch")
    if ctx.base is None or not branch_exists(ctx.host, ctx.base):
        die(f"找不到分叉 {ctx.bid} 的基分支（登记表 {REGISTRY}）",
            f"the base branch of {ctx.bid} is missing (see {REGISTRY})")


# ---------------------------------------------------------------------------
# Registry: ai_workspace/branches/INDEX.md
# ---------------------------------------------------------------------------

REG_HEADER = ("# Branch Registry\n\n"
              "> Maintained by `cat_parallel.py` (`start` / `close`). Do not edit by hand.\n"
              "> Status: `active` (worktree open), `closed`, `failed`.\n\n"
              "| ID | Name | Branch | Base | Status | Started | Closed |\n"
              "|:--|:--|:--|:--|:--|:--|:--|\n")
REG_ROW = re.compile(r"^\|\s*(P[1-9][0-9]*)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
REG_KEYS = ("id", "name", "branch", "base", "status", "started", "closed")


def read_registry(ws: Path) -> list:
    path = ws / "branches" / "INDEX.md"
    rows = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            m = REG_ROW.match(line)
            if m:
                rows.append(dict(zip(REG_KEYS, (c.strip() for c in m.groups()))))
    return rows


def write_registry(ws: Path, rows: list) -> None:
    lines = [REG_HEADER]
    for r in rows:
        cells = [(r.get(k) or "-").replace("|", "/") for k in REG_KEYS]
        lines.append("| " + " | ".join(cells) + " |\n")
    path = ws / "branches" / "INDEX.md"      # REGISTRY is relative to the product dir
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(lines), encoding="utf-8")


def commit_paths(root: Path, rel_paths, message: str) -> None:
    """Commit exactly these paths on the branch checked out at `root`."""
    git_ok(root, "add", "--", *rel_paths)
    git_ok(root, "commit", "-q", "-m", message, "--", *rel_paths)


def local_ignore(host: Path, pattern: str) -> None:
    """Add `pattern` to .git/info/exclude of the main checkout (local to
    this clone, shared by its worktrees, never committed)."""
    common = Path(gout(host, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    excl = common / "info" / "exclude"
    lines = excl.read_text(encoding="utf-8").splitlines() if excl.is_file() else []
    if pattern not in [l.strip() for l in lines]:
        excl.parent.mkdir(parents=True, exist_ok=True)
        excl.write_text("".join(l + "\n" for l in lines) + pattern + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Branch redirect: the literal paths of a worktree point into branches/<Pn>/
# ---------------------------------------------------------------------------

def _scratch_dirs(ctx: Ctx) -> set:
    """Every directory that is to exist under scratchpad/ in this worktree."""
    names = set(KNOWN_SCRATCH)
    sp = ctx.ws / SCRATCHPAD
    if sp.is_dir():
        names |= {p.name for p in sp.iterdir() if p.is_dir() and not p.is_file()}
    # directories of the branch's own tree too: a habit dir another session
    # added to the base arrives by sync and must be linked before it is used
    sp_rel = f"{ctx.cat.name}/ai_workspace/{SCRATCHPAD}"
    tree = gout(ctx.host, "ls-tree", "-d", "--name-only", "HEAD", "--", sp_rel)
    names |= {line.rsplit("/", 1)[-1] for line in tree.splitlines()
              if line.strip().startswith(sp_rel + "/")}
    return names


def _link_zone(ctx: Ctx, rel: str) -> bool:
    """Replace ws/<rel> by a link to branches/<Pn>/<rel>. Files already in
    the directory (the worktree's own untracked leftovers) move along."""
    src, tgt = ctx.ws / rel, ctx.ws / "branches" / ctx.bid / rel
    if src.is_symlink():
        return src.resolve() == tgt.resolve()
    if src.exists() and not src.is_dir():
        return False                                   # a file sits where the link goes
    tgt.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        for f in sorted(src.rglob("*")):
            if f.is_symlink() or not f.is_file():
                continue
            dest = tgt / f.relative_to(src)
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest))
        try:
            for d in sorted(src.rglob("*"), reverse=True):
                if d.is_dir() and not d.is_symlink():
                    d.rmdir()
            src.rmdir()
        except OSError:
            return False                               # not empty: a name collides
    try:
        src.symlink_to(os.path.relpath(tgt, src.parent), target_is_directory=True)
    except (OSError, NotImplementedError, AttributeError):
        return False
    return True


def ensure_redirect(ctx: Ctx) -> dict:
    """Idempotent. Tells git to keep the shared memory zones out of this
    worktree (sparse-checkout), then links each zone path into the branch
    directory. When git cannot do the sparse step the redirect is off and
    the session writes under branches/<Pn>/ by path; merge still guards
    the shared zones."""
    state = {"ok": False, "links": [], "missing": [], "reason": ""}
    if ctx.bid is None:
        state["reason"] = "not a branch worktree"
        return state
    catrel = ctx.cat.name
    zones = list(FIXED_ZONES) + [f"{SCRATCHPAD}/{n}" for n in sorted(_scratch_dirs(ctx))]
    # `/*/` keeps scratchpad/README.md: directories only, not the files beside them
    patterns = ["/*", f"!/{catrel}/ai_workspace/{SCRATCHPAD}/*/"]
    patterns += [f"!/{catrel}/ai_workspace/{z}" for z in FIXED_ZONES]
    r = git(ctx.host, "sparse-checkout", "set", "--no-cone", *patterns)
    if r.returncode != 0:
        state["reason"] = tail(r) or "git sparse-checkout failed"
        write_json(ctx.ws / STATE_DIR / "redirect.json", state)
        return state
    for z in zones:
        (state["links"] if _link_zone(ctx, z) else state["missing"]).append(z)
    # hide the links from git status / git add -A in this worktree only
    git_dir = Path(gout(ctx.host, "rev-parse", "--path-format=absolute", "--git-dir"))
    if git_dir.is_dir():
        excl = git_dir / "cat-branch-exclude"
        excl.write_text("".join(f"{catrel}/ai_workspace/{p}\n" for p in
                                ("notes", f"{SCRATCHPAD}/*", *FIXED_ZONES)), encoding="utf-8")
        git(ctx.host, "config", "--worktree", "core.excludesFile", str(excl))
    state["ok"] = not state["missing"]
    write_json(ctx.ws / STATE_DIR / "redirect.json", state)
    return state


def refresh_base_snapshot(ctx: Ctx) -> list:
    """Untracked, read-only copy of the base branch's memory zones under
    temp/base-memory/. In a worktree the shared zones are not on disk, so
    this is where a branch session reads the main line's notes and ledgers."""
    catrel = ctx.cat.name
    zones = ["notes", *[f"{SCRATCHPAD}/{n}" for n in ("notes", "drafts", *HABIT_SCRATCH)], *FIXED_ZONES[1:]]
    prefix = f"{catrel}/ai_workspace/"
    listed = gout(ctx.host, "ls-tree", "-r", "--name-only", ctx.base, "--", prefix).splitlines()
    paths = [prefix + z for z in zones if any(f.startswith(prefix + z + "/") for f in listed)]
    if not paths:
        return []
    r = git(ctx.host, "archive", "--format=tar", ctx.base, "--", *paths, text=False)
    if r.returncode != 0:
        return []
    dest = ctx.ws / "temp" / "base-memory"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
        try:
            tf.extractall(dest, filter="data")
        except TypeError:                              # Python < 3.12 without the backport
            tf.extractall(dest)
    return paths


# ---------------------------------------------------------------------------
# Board: unread messages (cursor in this checkout's temp/)
# ---------------------------------------------------------------------------

def read_set(ws: Path) -> set:
    path = ws / STATE_DIR / "board-read.txt"
    return set(path.read_text(encoding="utf-8").split()) if path.is_file() else set()


def mark_read(ws: Path, ids) -> None:
    path = ws / STATE_DIR / "board-read.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(sorted(read_set(ws) | set(ids))) + "\n", encoding="utf-8")


def unread_in(cat: Path, me: str) -> list:
    """Messages `me` has not read: everything after its cursor that it did
    not write itself. `cat` is the product dir of the checkout to ask."""
    cw = product_module(cat, "cat_write")
    ws = cat / "ai_workspace"
    read = read_set(ws)
    return [m for m in cw.list_board(ws) if m["id"] not in read and m["from"] != me and not m["errors"]]


def print_messages(msgs, title_zh: str, title_en: str) -> None:
    say(f"{title_zh}（{len(msgs)} 条）", f"{title_en} ({len(msgs)})")
    for m in msgs:
        print(f"  [{m['id']}] {m['from']} → {m['to']}  {m['subject']}")
        lines = m["body"].splitlines()
        for line in lines[:40]:
            print(f"      {line}")
        if len(lines) > 40:
            print("      (正文余下部分见文件 / rest of the body is in the file)")


def show_unread(ctx: Ctx, mark=True) -> list:
    msgs = unread_in(ctx.cat, ctx.bid or MAIN)
    if msgs:
        print_messages(msgs, "未读留言", "UNREAD BOARD MESSAGES")
        if mark:
            mark_read(ctx.ws, [m["id"] for m in msgs])
    return msgs


def malformed_board(cat: Path) -> list:
    cw = product_module(cat, "cat_write")
    return [m for m in cw.list_board(cat / "ai_workspace") if m["errors"]]


# ---------------------------------------------------------------------------
# Validation before a merge: a branch changes only what is its own
# ---------------------------------------------------------------------------

def _shared_zone(path: str, catrel: str) -> bool:
    """A path in a memory zone at its SHARED location (the main line's
    notes/, scratchpad/, session dirs) — not under branches/."""
    ws = f"{catrel}/ai_workspace/"
    if not path.startswith(ws) or path.startswith(ws + "branches/"):
        return False
    rel = path[len(ws):]
    return (rel == "notes" or rel.startswith("notes/")
            or rel == SCRATCHPAD or rel.startswith(SCRATCHPAD + "/")
            or any(rel == z or rel.startswith(z + "/") for z in FIXED_ZONES[1:]))


def validate_branch(ctx: Ctx) -> list:
    """Errors that stop a merge. Checks the tree the base would receive."""
    cw = product_module(ctx.cat, "cat_write")
    vtt = product_module(ctx.cat, "validate_topic_tree")
    catrel = ctx.cat.name
    ws = f"{catrel}/ai_workspace/"
    errors = []
    changed = [l.split("\t") for l in
               git(ctx.host, "diff", "--name-status", "--no-renames", f"{ctx.base}...HEAD").stdout.splitlines()
               if l.strip()]
    board_ids = {m["id"] for m in cw.list_board(ctx.ws) if not m["errors"]}
    for status, path in changed:
        if path == ws + "discussion_topics.md":
            errors.append(f"{path}：主话题树只由主会话写。要改主线，到留言板给 main 发请求"
                          " / the main topic tree is written by the main session only; ask on the board")
        elif path == f"{catrel}/{REGISTRY}":
            errors.append(f"{path}：分叉登记表只由 cat_parallel.py 写 / written by cat_parallel.py only")
        elif _shared_zone(path, catrel):
            errors.append(f"{path}：写在了各分叉共用的位置，请放到 {ws}branches/{ctx.bid}/ 下"
                          f" / shared memory zone; move it under {ws}branches/{ctx.bid}/")
        elif path.startswith(ws + "branches/"):
            owner = path[len(ws + "branches/"):].split("/", 1)[0]
            if owner != ctx.bid:
                errors.append(f"{path}：这是分叉 {owner} 的目录，不是 {ctx.bid} 的 / another branch's directory")
        elif path.startswith(ws + "board/") and status != "D":
            fname = path.rsplit("/", 1)[-1]
            shown = git(ctx.host, "show", f"HEAD:{path}")
            if shown.returncode != 0:
                errors.append(f"{path}: cannot be read from HEAD")
                continue
            errs = cw.validate_board_message(shown.stdout, fname)
            header = cw.parse_board_message(shown.stdout)["header"]
            if header.get("from") != ctx.bid:
                errs.append(f"board message {fname}: from must be {ctx.bid} — a session speaks only as its own branch")
            for ref in header.get("refs", "").split(","):
                if ref.strip() and ref.strip() not in board_ids:
                    errs.append(f"board message {fname}: refs {ref.strip()} — no such message")
            errors.extend(f"{path}: {e}" for e in errs)
    topic = f"{ws}branches/{ctx.bid}/topic.md"
    head = git(ctx.host, "show", f"HEAD:{topic}")
    if head.returncode != 0:
        errors.append(f"{topic}：分叉话题文件不存在 / branch topic file missing")
    else:
        base = git(ctx.host, "show", f"{ctx.base}:{topic}")
        res = vtt.validate_content(base.stdout if base.returncode == 0 else "", head.stdout, branch=ctx.bid)
        errors.extend(f"{topic}: {e}" for e in res["errors"])
    return errors


# ---------------------------------------------------------------------------
# start
# ---------------------------------------------------------------------------

def topic_skeleton(bid: str, name: str, base: str) -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    return f"""# Discussion Topics Tree — Branch {bid}: {name}

> Branch topic tree for parallel session `{bid}`. Same format and validator as the main tree
> (`discussion_topics.md`). Every topic ID here carries the branch prefix: `{bid}`, `{bid}.1`,
> `{bid}.1.2`. Written only via the gateway: `cat_write.py branch-topic FILE --branch {bid}`.

## Active Topic

### [{bid}] {name}: <one-line goal>

- **Status**: in_progress
- **Fork of**: (main-line topic this branch extends, written without brackets, e.g. A.3)
- Timeline:
  - round_01 ({today}): branch {bid} opened from `{base}` — replace the goal line with the real one; keep this entry as history.

## Topic Index

| ID | Title | Status | Last Active |
|:---|:------|:-------|:------------|
| [{bid}] | {name} | in_progress | {today} |

**Last Updated**: {today}
"""


def copy_ignored_layers(src: Path, dst: Path) -> list:
    """Install layers the host ignores (.claude/, .trae/ ...) are absent
    from a new worktree; copy them so CAT is usable there."""
    copied = []
    for layer in INSTALL_LAYERS:
        s = src / layer
        if not s.is_dir() or gout(src, "ls-files", "--", layer):
            continue
        shutil.copytree(s, dst / layer, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        copied.append(layer)
    return copied


def copy_includes(src: Path, dst: Path, cat: Path) -> list:
    """Paths named in ai_workspace/parallel/include.txt (one per line,
    relative to the host root): ignored but required in a new worktree."""
    inc = cat / INCLUDE_FILE
    if not inc.is_file():
        return []
    copied = []
    for line in inc.read_text(encoding="utf-8").splitlines():
        rel = line.split("#", 1)[0].strip()
        s = src / rel
        if not rel:
            continue
        if not s.exists():
            say(f"  include.txt：{rel} 在主检出里不存在", f"include.txt: {rel} is not in the main checkout")
            continue
        (dst / rel).parent.mkdir(parents=True, exist_ok=True)
        if s.is_dir():
            shutil.copytree(s, dst / rel, dirs_exist_ok=True)
        else:
            shutil.copy2(s, dst / rel)
        copied.append(rel)
    return copied


def cmd_start(args) -> int:
    try:
        host, cat = locate(Path.cwd())
    except LookupError as e:
        die(str(e), "no CAT checkout found here")
    ctx = Ctx(host, cat)
    ws = ctx.ws
    if not ctx.main:
        die("start 要在主检出里运行；分叉里不能再开分叉", "run start from the main checkout")
    if gout(host, "rev-parse", "--is-inside-work-tree") != "true":
        die(f"{host} 不是 git 仓库", f"{host} is not a git repository")
    form, detail = product_module(cat, "cat_doctor").detect_form(host)
    if form != "plain-dir":
        die(f"子模块形态不支持并行（当前形态 {form}：{detail}）。把 {CAT_DIR}/ 改成普通跟踪目录后再用",
            "the submodule form does not support parallel sessions; plain directory only")
    if unmerged(host):
        die("主检出里有未解决的合并冲突，先解决", "the main checkout has unresolved merge conflicts")
    here = current_branch(host)
    if here in ("", "HEAD"):
        die("主检出处于 detached HEAD：先切到一个分支，或用 --base 指定", "detached HEAD: check out a branch first")
    if args.base and args.base != here:
        die(f"--base 必须是主检出当前的分支（现在是 {here}）；换基分支请先在主检出切过去",
            "--base must be the branch checked out in the main checkout; switch first")
    base = args.base or here
    name = args.name.strip()
    if not NAME_RE.match(name) or BRANCH_RE.match(name):
        die("名字只能用字母、数字、点、下划线和连字符，最长 40，且不能本身是分叉号",
            "name: letters, digits, dot, underscore, hyphen (max 40); not a bare branch number")
    rows = read_registry(ws)
    if any(r["name"] == name for r in rows):
        die(f"同名分叉已存在：{name}", f"a branch named {name} already exists")
    if git(host, "status", "--porcelain", "--", f"{cat.name}/{REGISTRY}").stdout.strip():
        die("分叉登记表有未提交的改动，先提交或还原", "the registry has uncommitted changes; commit or restore it first")
    if git(host, "var", "GIT_AUTHOR_IDENT").returncode != 0:
        die("这个仓库没有配置 git 提交身份（user.name / user.email）", "git author identity is not configured")
    # allocate the number: serial, on the main checkout, committed at once
    used = {int(r["id"][1:]) for r in rows}
    used |= {int(p.name[1:]) for p in (ws / "branches").glob("P*") if BRANCH_RE.match(p.name)}
    for line in gout(host, "for-each-ref", "--format=%(refname:short)", "refs/heads/cat").splitlines():
        m = re.match(r"^cat/(P[1-9][0-9]*)-", line)
        if m:
            used.add(int(m.group(1)[1:]))
    bid = f"P{max(used | {1}) + 1}"          # the main line is P1 by convention
    branch = f"{BRANCH_PREFIX}{bid}-{name}"
    wt = host / WORKTREE_ROOT / f"{bid}-{name}"
    if wt.exists():
        die(f"工作树目录已存在：{wt}", f"the worktree directory already exists: {wt}")
    rel_reg = f"{cat.name}/{REGISTRY}"
    rel_topic = f"{cat.name}/ai_workspace/branches/{bid}/topic.md"
    bdir = ws / "branches" / bid
    bdir.mkdir(parents=True, exist_ok=True)
    skel = ws / "temp" / "cat_parallel" / "topic_skeleton.md"
    skel.parent.mkdir(parents=True, exist_ok=True)
    skel.write_text(topic_skeleton(bid, name, base), encoding="utf-8")
    res = gateway(cat, "branch-topic", str(skel), "--branch", bid)
    if not res.get("success"):
        shutil.rmtree(bdir, ignore_errors=True)
        die(f"分叉话题文件没有写成：{res.get('errors')}", f"the branch topic file was not written: {res.get('errors')}")
    for d in ("board", "parallel"):
        (ws / d).mkdir(parents=True, exist_ok=True)
    row = {"id": bid, "name": name, "branch": branch, "base": base, "status": ACTIVE,
           "started": datetime.now().strftime("%Y-%m-%d %H:%M"), "closed": ""}
    write_registry(ws, rows + [row])
    try:
        commit_paths(host, [rel_reg, rel_topic], f"cat: start branch {bid} ({name})")
    except Exception as e:
        shutil.rmtree(bdir, ignore_errors=True)
        write_registry(ws, rows)
        die(f"登记提交失败，已还原：{e}", "the registry commit failed; nothing was opened")

    r = git(host, "worktree", "add", "-q", "-b", branch, str(wt))
    if r.returncode != 0:
        row["status"] = FAILED
        write_registry(ws, [x for x in read_registry(ws) if x["id"] != bid] + [row])
        try:
            commit_paths(host, [rel_reg], f"cat: branch {bid} ({name}) failed to open")
        except Exception:
            pass
        die(f"建工作树失败：{tail(r)}", "git worktree add failed")
    local_ignore(host, "/.cat/")
    copied = copy_ignored_layers(host, wt) + copy_includes(host, wt, cat)
    wctx = Ctx(wt, wt / CAT_DIR)
    red = ensure_redirect(wctx)
    refresh_base_snapshot(wctx)
    say(f"分叉 {bid}（{name}）已开", f"branch {bid} ({name}) opened")
    say(f"  工作树 worktree: {wt}")
    say(f"  分支 branch: {branch}   基分支 base: {base}")
    say(f"  分叉目录: {CAT_DIR}/ai_workspace/branches/{bid}/   （留言板 {CAT_DIR}/ai_workspace/board/）",
        "branch directory and the shared board")
    if red["ok"]:
        say("  工作树里的 notes/ 与 scratchpad/ 各目录已指向分叉目录，技能里写的路径照用",
            "notes/ and scratchpad/<x>/ in this worktree resolve to the branch directory")
    else:
        say(f"  这个环境建不了路径重定向（{red['reason']}）：笔记和草稿请直接写到 "
            f"{CAT_DIR}/ai_workspace/branches/{bid}/ 下，merge 会拦下写到共用位置的文件",
            "path redirect unavailable here: write memory under the branch directory by path")
    if red["ok"] is False and red["missing"]:
        say(f"  没有重定向的目录：{', '.join(red['missing'])}", "zones without a redirect")
    say("  主线笔记与台账的只读副本在 ai_workspace/temp/base-memory/（sync 时刷新）",
        "read-only copy of the base's memory: ai_workspace/temp/base-memory/ (refreshed by sync)")
    if copied:
        say(f"  已拷入被忽略的文件：{', '.join(copied)}", "ignored files copied into the worktree")
    if (host / ".gitmodules").is_file():
        say("  注意：这个仓库带子模块，新工作树里子模块目录是空的",
            "this repository has submodules; they are empty in the new worktree")
    say("交接语（发给接手这个分叉的会话） / handoff for the session that takes this branch:")
    for line in (
        f"你现在是并行会话 {bid}（{name}），工作目录是 {wt}。",
        f"1. 冷启动照常，另读 {CAT_DIR}/ai_workspace/branches/INDEX.md，并运行 cat_parallel.py board unread。",
        f"2. 话题写在自己的分叉 {CAT_DIR}/ai_workspace/branches/{bid}/topic.md：编号一律以 {bid}. 开头，"
        "经 cat_write.py branch-topic 写入。",
        "3. 主话题树 discussion_topics.md 只由主会话写；要动主线，到留言板给 main 发请求。",
        "4. 每完成一步：git commit，然后 cat_parallel.py merge。开始下一步前：cat_parallel.py sync。",
        "5. 结束前把要留给别人的结论写进分叉目录的 summary.md，然后 cat_parallel.py close。",
    ):
        print(f"    {line}")
    return 0


# ---------------------------------------------------------------------------
# status
# ---------------------------------------------------------------------------

def worktree_of(ctx: Ctx, row: dict):
    """Path of the worktree that has this branch checked out (None if none)."""
    for block in gout(ctx.host, "worktree", "list", "--porcelain").split("\n\n"):
        lines = block.splitlines()
        if lines and f"branch refs/heads/{row['branch']}" in lines:
            return Path(lines[0][len("worktree "):])
    return None


def cmd_status(args) -> int:
    ctx = context()
    if not ctx.main and ctx.bid:
        ensure_redirect(ctx)          # adopt a memory directory created since the last run
    rows = [r for r in read_registry(ctx.ws) if r["status"] != CLOSED]
    say(f"{'主检出' if ctx.main else '分叉工作树'}：{ctx.host}   基分支：{ctx.base}",
        f"{'main checkout' if ctx.main else 'branch worktree'}: {ctx.host}   base: {ctx.base}")
    if not rows:
        say("还没有分叉。开一个：cat_parallel.py start --name <名>", "no branches; open one: cat_parallel.py start --name <name>")
    print(f"  {'ID':<4} {'名称':<16} {'领先':>4} {'落后':>4} {'未提交':>6} {'未读':>4}  状态      工作树")
    for row in rows:
        wt = worktree_of(ctx, row)
        if wt is None or not wt.is_dir():
            print(f"  {row['id']:<4} {row['name']:<16} {'-':>4} {'-':>4} {'-':>6} {'-':>4}  {row['status']:<8} （没有工作树 / no worktree）")
            continue
        ahead, behind = ahead_behind(ctx.host, row["base"], row["branch"])
        try:
            unread = len(unread_in(wt / CAT_DIR, row["id"]))
        except Exception:
            unread = 0
        here = "  ← 当前 / you are here" if wt.resolve() == ctx.host else ""
        print(f"  {row['id']:<4} {row['name']:<16} {ahead:>4} {behind:>4} "
              f"{len(dirty(wt)):>6} {unread:>4}  {row['status']:<8} {wt}{here}")
    bad = malformed_board(ctx.cat)
    if bad:
        say(f"留言板有 {len(bad)} 个格式不对的文件（merge 会拒绝）：", f"{len(bad)} malformed board file(s); merge will refuse them")
        for m in bad:
            print(f"  {m['file']}: {m['errors'][0]}")
    show_unread(ctx)
    return 0


# ---------------------------------------------------------------------------
# merge / sync
# ---------------------------------------------------------------------------

def merge_base_into_branch(ctx: Ctx, message: str = None) -> str:
    """Merge the base into the branch inside its own worktree. Returns
    'clean' (nothing to merge), 'merged' or 'conflict'. On a conflict the
    merge is left in progress for the session to resolve; the base is
    never touched."""
    if ahead_behind(ctx.host, ctx.base, "HEAD")[1] == 0:
        return "clean"
    argv = ["merge", "--no-edit"] + (["-m", message] if message else []) + [ctx.base]
    return "merged" if git(ctx.host, *argv).returncode == 0 else "conflict"


def report_conflict(ctx: Ctx, what_zh: str) -> None:
    files = [l for l in git(ctx.host, "diff", "--name-only", "--diff-filter=U").stdout.splitlines() if l.strip()]
    say(f"{what_zh}有冲突，已停下：基分支没有被动，冲突留在这个工作树里",
        "stopped on a conflict: the base is untouched, the conflict is left in this worktree")
    for f in files:
        print(f"  冲突 conflicted: {f}")
    say("  解决后 git add <文件> 并 git commit，再运行一次；放弃则 git merge --abort",
        "resolve, git add + git commit, run again; to give up: git merge --abort")


def report_validation(ctx: Ctx) -> bool:
    errors = validate_branch(ctx)
    if errors:
        say("校验没过，基分支没动：", "validation failed; the base was not moved:")
        for e in errors:
            print(f"  - {e}")
    return not errors


def print_summary_changes(ctx: Ctx, before: str) -> None:
    """Branch summaries (branches/<Pn>/summary.md) that this sync brought in."""
    changed = [l.rsplit("/", 2)[-2] for l in
               git(ctx.host, "diff", "--name-only", before, "HEAD", "--",
                   f"{ctx.cat.name}/ai_workspace/branches").stdout.splitlines()
               if l.strip().endswith("/summary.md")]
    if changed:
        say("别的分叉的小结有变化：", "branch summaries changed:")
        for c in sorted(changed):
            print(f"  {c}/summary.md")


def cmd_merge(args) -> int:
    ctx = context()
    in_branch(ctx)
    ensure_redirect(ctx)
    if unmerged(ctx.host):
        report_conflict(ctx, "合并")
        return 1
    if dirty(ctx.host):
        die("工作树里有未提交的改动：先 git commit，再 merge", "uncommitted changes in the worktree: commit first")
    state = merge_base_into_branch(ctx, args.message)
    if state == "conflict":
        report_conflict(ctx, "同步基分支")
        return 1
    if not report_validation(ctx):
        return 1
    main = main_checkout(ctx.host)
    if current_branch(main) != ctx.base:
        die(f"主检出现在在 {current_branch(main)} 上，不是基分支 {ctx.base}：切回 {ctx.base} 后重试",
            "the main checkout is not on the base branch; switch it back and retry")
    r = git(main, "merge", "--ff-only", ctx.branch)
    if r.returncode != 0:
        die(f"基分支没能推进（{tail(r)}）。分叉保留，下一步再试",
            "the base could not be fast-forwarded; the branch is kept, retry on your next step")
    say(f"基分支 {ctx.base} 已推进到分叉 {ctx.bid} 的提交"
        + ("（先合入了基分支的新提交）" if state == "merged" else "（快进）"),
        f"base {ctx.base} now points at {ctx.bid}" + (" (base merged in first)" if state == "merged" else " (fast-forward)"))
    lagging = []
    for row in read_registry(ctx.ws):
        if row["status"] == ACTIVE and row["id"] != ctx.bid and branch_exists(ctx.host, row["branch"]):
            behind = ahead_behind(ctx.host, ctx.base, row["branch"])[1]
            if behind:
                lagging.append(f"  {row['id']}（{row['name']}）落后基分支 {behind} 个提交 — 下一步前先 sync")
    if lagging:
        say("落后的分叉：", "branches behind the base:")
        for line in lagging:
            print(line)
    show_unread(ctx)
    return 0


def cmd_sync(args) -> int:
    ctx = context()
    in_branch(ctx)
    if unmerged(ctx.host):
        report_conflict(ctx, "同步")
        return 1
    if dirty(ctx.host):
        die("工作树里有未提交的改动：先 git commit，再 sync", "uncommitted changes in the worktree: commit first")
    before = gout(ctx.host, "rev-parse", "HEAD")
    state = merge_base_into_branch(ctx)
    if state == "conflict":
        report_conflict(ctx, "同步")
        return 1
    say("已是最新，基分支没有新提交" if state == "clean" else f"已把基分支 {ctx.base} 合入 {ctx.bid}",
        "already up to date" if state == "clean" else f"base {ctx.base} merged into {ctx.bid}")
    ensure_redirect(ctx)
    refresh_base_snapshot(ctx)
    if state == "merged":
        print_summary_changes(ctx, before)
    show_unread(ctx)
    return 0


# ---------------------------------------------------------------------------
# board
# ---------------------------------------------------------------------------

def cmd_board(args) -> int:
    ctx = context()
    cw = product_module(ctx.cat, "cat_write")
    if args.action == "unread":
        if args.all:
            msgs = cw.list_board(ctx.ws)
            print_messages(msgs, "留言板全部留言", "ALL BOARD MESSAGES")
        else:
            show_unread(ctx, mark=not args.keep)
        bad = malformed_board(ctx.cat)
        for m in bad:
            print(f"  格式不对 malformed: {m['file']}: {m['errors'][0]}")
        return 0
    if args.action == "post":
        argv = ["board-post", "--to", args.to, "--subject", args.subject]
    else:
        if cw.find_board_message(args.id, ctx.ws) is None:
            die(f"原留言不存在：{args.id}", f"board message not found: {args.id}")
        argv = ["board-reply", args.id]
        if args.to:
            argv += ["--to", args.to]
        if args.subject:
            argv += ["--subject", args.subject]
    body = ["--body-file", args.body_file] if args.body_file else []
    res = gateway(ctx.cat, *argv, *body)
    if not res.get("ok"):
        say("留言没写成：", "the message was not written:")
        for e in res.get("errors", []):
            print(f"  - {e}")
        return 1
    say(f"已写入 {CAT_DIR}/ai_workspace/{res['file']}（留言号 {res['id']}）", f"posted {res['file']} (id {res['id']})")
    say("留言要等 merge 之后、对方 sync 才到", "it reaches the others after your merge and their sync")
    return 0


# ---------------------------------------------------------------------------
# close
# ---------------------------------------------------------------------------

def cmd_close(args) -> int:
    ctx = context()
    in_branch(ctx)
    problems = []
    files = dirty(ctx.host)
    if unmerged(ctx.host):
        problems.append("有未解决的合并冲突 / unresolved merge conflicts")
    elif files:
        problems.append(f"有 {len(files)} 个未提交的文件 / uncommitted files")
    ahead, _ = ahead_behind(ctx.host, ctx.base, "HEAD")
    if ahead:
        problems.append(f"有 {ahead} 个提交还没合入基分支 / unmerged commits")
    summary = ctx.ws / "branches" / ctx.bid / "summary.md"
    text = summary.read_text(encoding="utf-8") if summary.is_file() else ""
    if not [l for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]:
        problems.append("还没写分叉小结 summary.md（留给别的会话的几句结论）/ branch summary.md not written")
    if problems:
        say("不能收尾，什么都没动：", "cannot close yet; nothing was changed:")
        for p in problems:
            print(f"  - {p}")
        if not args.force:
            say("  处理后重试；确要丢掉这些再收尾，加 --force（未合并的提交留在分支上，不删）",
                "fix them and retry; --force discards them (unmerged commits stay on the branch)")
            return 1
        say("  --force：未提交的文件将被丢弃", "--force: the uncommitted files will be discarded")
    main = main_checkout(ctx.host)
    reg_rel = f"{ctx.cat.name}/{REGISTRY}"
    if current_branch(main) != ctx.base:
        die(f"主检出现在在 {current_branch(main)} 上，不是基分支 {ctx.base}：切回后重试", "the main checkout is not on the base branch")
    if git(main, "status", "--porcelain", "--", reg_rel).stdout.strip():
        die("主检出里的分叉登记表有未提交的改动，先提交或还原", "the registry in the main checkout has uncommitted changes")
    # the registry lives on the base branch: read and write the main checkout's
    # copy, never this worktree's (it is as old as the day the branch was opened)
    main_ws = main / CAT_DIR / "ai_workspace"
    rows = read_registry(main_ws)
    row = next((r for r in rows if r["id"] == ctx.bid), None)
    if row is None:
        die(f"登记表里没有分叉 {ctx.bid}", f"{ctx.bid} is not in the registry")
    row["status"], row["closed"] = CLOSED, datetime.now().strftime("%Y-%m-%d %H:%M")
    write_registry(main_ws, rows)
    try:
        commit_paths(main, [reg_rel], f"cat: close branch {ctx.bid} ({ctx.name})")
    except Exception as e:
        die(f"登记表提交失败，工作树保留：{e}", "the registry commit failed; the worktree is kept")
    say(f"分叉 {ctx.bid}（{ctx.name}）已收尾，登记表已提交；分叉目录留在历史里",
        f"branch {ctx.bid} ({ctx.name}) closed; its directory stays in history")
    if args.keep:
        say("--keep：工作树和分支都保留", "--keep: worktree and branch are kept")
        return 0
    argv = ["worktree", "remove"] + (["--force"] if args.force else []) + [str(ctx.host)]
    r = git(main, *argv)
    if r.returncode != 0:
        say(f"工作树没有移除：{tail(r)}", "the worktree was not removed")
        say("  需要丢弃未提交文件时：git worktree remove --force <路径>", "to discard them: git worktree remove --force <path>")
        return 1
    say(f"工作树已移除：{ctx.host}", "worktree removed")
    if ahead:
        say(f"分支 {ctx.branch} 保留：上面还有 {ahead} 个未合并的提交", f"branch {ctx.branch} is kept: {ahead} unmerged commit(s)")
    else:
        r = git(main, "branch", "-d", ctx.branch)
        say(f"分支已删除：{ctx.branch}" if r.returncode == 0 else f"分支 {ctx.branch} 没有删除：{tail(r)}",
            f"branch deleted: {ctx.branch}" if r.returncode == 0 else f"branch not deleted: {ctx.branch}")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    p = argparse.ArgumentParser(
        description="Parallel sessions for CAT: one git worktree per session",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("start", help="open a branch: number, topic file, branch and worktree")
    sp.add_argument("--name", required=True, help="branch name (letters, digits, dot, underscore, hyphen)")
    sp.add_argument("--base", help="base branch (default: the one checked out in the main checkout)")

    sub.add_parser("status", help="list branches: ahead/behind, uncommitted files, unread messages")

    sp = sub.add_parser("merge", help="validate this branch and move the base to it")
    sp.add_argument("--message", help="commit message for the merge commit, when the base moved first")

    sub.add_parser("sync", help="merge the base into this branch; print new board messages")

    sp = sub.add_parser("board", help="the shared message board")
    bsp = sp.add_subparsers(dest="action", required=True)
    bp = bsp.add_parser("post", help="post a message (via the write gateway)")
    bp.add_argument("--to", required=True, help="Pn, main or all")
    bp.add_argument("--subject", required=True)
    bp.add_argument("--body-file", help="file holding the body (`-` for stdin)")
    bp = bsp.add_parser("reply", help="reply to a message (via the write gateway)")
    bp.add_argument("id", help="id of the message replied to")
    bp.add_argument("--to", help="default: the writer of the message replied to")
    bp.add_argument("--subject", help="default: Re: <original subject>")
    bp.add_argument("--body-file", help="file holding the body (`-` for stdin)")
    bu = bsp.add_parser("unread", help="print messages after the cursor and advance it")
    bu.add_argument("--all", action="store_true", help="print every message, cursor unchanged")
    bu.add_argument("--keep", action="store_true", help="print the unread ones but leave the cursor")

    sp = sub.add_parser("close", help="check, mark the branch closed, remove the worktree")
    sp.add_argument("--keep", action="store_true", help="close in the registry but keep worktree and branch")
    sp.add_argument("--force", action="store_true", help="discard uncommitted files (unmerged commits stay on the branch)")

    args = p.parse_args()
    return {"start": cmd_start, "status": cmd_status, "merge": cmd_merge, "sync": cmd_sync,
            "board": cmd_board, "close": cmd_close}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
