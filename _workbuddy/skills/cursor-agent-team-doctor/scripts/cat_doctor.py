#!/usr/bin/env python3
"""Cat Doctor - Cold-start & deployment health check for CAT (G9).

One command, six checks (AGENTS-GUIDE sec.5.2 table, machine-run), plus one
informational line for the parallel mode (v2.7.0):

  form      : which of the two deployment shapes is this host (plain dir /
              submodule); unknown when the directory is neither, with the
              concrete mismatch stated (critical)
  version   : installed VERSION vs git tag/HEAD info + staleness hint
  ignore    : is the state layer tracked by git? (policy check against the
              v2.7.0 default: agent memory — notes, scratchpad, plans —
              TRACKED, runtime artefacts excluded) and how many memory
              files on disk are not tracked yet
  layout    : do the nested .git, the host index gitlink and the .gitmodules
              entry agree with each other
  install   : is the installed layer (skills/rules/commands) the one the
              product tree ships now? (v2.5.1, issue #12; needs an install
              record — n/a on hosts without one)
  roundclose: does the host root AGENTS.md carry the round-close rule's
              managed CAT:ROUND-CLOSE section, byte-current with the product
              text? (expected — and critical when missing — on the hosts
              whose always-on channel is AGENTS.md, i.e. a .trae or
              .workbuddy install record; n/a on the rules-directory hosts,
              where the same text ships as a rule file)

  --fleet HOST_ROOTS   run against a list of host repo roots, read-only,
                       tabular summary (for the workshop fleet audit)
  --json               machine-readable

  Under the six checks the output ends with one memory line (3.0.0): how
  many memories are active and how many of them are past their stale_after.
  It is a count, not a check — it never changes the verdict. The findings
  themselves are cat_memory.py audit's.

  The six checks answer "is CAT installed correctly here?". Whether the
  core paths still work on this version is cat_smoke.py's question; run
  both after an upgrade.

Usage:
  python cat_doctor.py                    # check this host (workshop/product)
  python cat_doctor.py --root /path/to/host
  python cat_doctor.py --fleet /path/a /path/b ...
  python cat_doctor.py --json

Exit codes: 0 all critical ok (warnings allowed), 1 any critical issue.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def _locate_product(script_dir: Path) -> Path:
    """The cursor-agent-team/ this script was installed FROM — from any install
    location (canonical _scripts/, _skills copy, or <host>/.trae/skills/<op>/
    scripts/ where parent/ is the skill dir, not the product). Used only as the
    default --root and the fallback cat dir; CAT_PRODUCT_ROOT overrides. Never
    raises — the doctor must run even when it cannot find itself."""
    env_root = os.environ.get("CAT_PRODUCT_ROOT")
    if env_root:
        return Path(env_root).expanduser().resolve()
    for anc in script_dir.parents:
        if anc.name == "cursor-agent-team" and (anc / "_scripts").is_dir():
            return anc                                      # inside the product
        if (anc / ".trae").is_dir() or (anc / ".claude").is_dir() or (anc / ".git").exists():
            cat = anc / "cursor-agent-team"                 # installed form: host root
            if (cat / "_scripts").is_dir():
                return cat
    return script_dir.parent


PRODUCT = _locate_product(SCRIPT_DIR)


def run_git(cwd, *args):
    try:
        r = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                           text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def detect_form(host_root: Path, cat_dir_name="cursor-agent-team"):
    """Return (form, detail) for the CAT installation shape.

    form is one of the two shapes CAT ships in — plain-dir or submodule —
    or unknown when the directory is neither; the detail then names the
    concrete mismatch, and doctor() reports it as a critical item."""
    cat = host_root / cat_dir_name
    if not cat.is_dir():
        return ("absent", f"no {cat_dir_name}/ directory")
    nested_git = cat / ".git"
    gitmodules = host_root / ".gitmodules"
    has_gitmodules_entry = False
    if gitmodules.is_file():
        gm_text = gitmodules.read_text(encoding="utf-8", errors="replace")
        # match a path entry for this dir, not a mere substring mention
        # (e.g. a "release" submodule pointing at the same product repo
        # mentions cursor-agent-team only in its URL)
        for line in gm_text.splitlines():
            s = line.strip()
            if s.startswith("path") and "=" in s:
                if s.split("=", 1)[1].strip().strip('"') == cat_dir_name:
                    has_gitmodules_entry = True
    host_git = host_root / ".git"

    def has_gitlink():
        if not (host_git.is_dir() or host_git.is_file()):
            return False
        link = run_git(host_root, "ls-files", "-s", "--", cat_dir_name)
        return any(row.startswith("160000 ") and row.partition("\t")[2] == cat_dir_name
                   for row in (link or "").splitlines())

    if nested_git.is_file() and not has_gitlink():
        return ("unknown", "nested .git file but no gitlink in host index")
    if nested_git.exists():
        if has_gitlink():
            return ("submodule", "gitlink 160000 present (submodule registered)")
        return ("unknown",
                "nested .git directory but no gitlink in the host index — "
                "neither a plain directory nor a submodule")
    if has_gitlink():
        return ("unknown",
                "gitlink registered but no nested .git — submodule not "
                "checked out (run git submodule update)")
    if has_gitmodules_entry:
        return ("unknown",
                ".gitmodules entry but neither gitlink nor nested .git — "
                "neither a plain directory nor a submodule")
    return ("plain-dir", "plain directory (default), state belongs to the host")


def check_version(cat_root: Path):
    vfile = cat_root / "VERSION"
    version = vfile.read_text(encoding="utf-8").strip() if vfile.is_file() else "unknown"
    has_git = (cat_root / ".git").exists()
    # Since v2.5.0 one commit can carry several tags (v1.0.0 = v0.22.0,
    # v2.0.0 = v0.33.0: retroactive names for the product's generations).
    # `git describe` returns only one of them, so collect every tag on the
    # nearest tagged commit and accept a match with any.
    tags = []
    if has_git:
        nearest = run_git(cat_root, "describe", "--tags", "--abbrev=0")
        if nearest:
            # peel the annotated tag to its commit, then take every name on it
            commit = run_git(cat_root, "rev-list", "-n1", nearest)
            if commit:
                out = run_git(cat_root, "tag", "--points-at", commit)
                tags = out.split() if out else []
    tag = tags[0] if tags else None
    dirty = False
    if has_git:
        st = run_git(cat_root, "status", "--porcelain")
        dirty = bool(st)
    tag_show = "/".join(tags) if tags else None
    pin = cat_root / ".cat-revision"
    revision = pin.read_text().strip() if pin.is_file() and not pin.is_symlink() else None
    detail = f"VERSION={version}" + (f", source={revision}" if revision else "") + (f", last-tag={tag_show}" if tag_show else "") + \
             (", working-tree dirty" if dirty else "")
    warn = None
    if tags and not any(version in t for t in tags):
        warn = f"VERSION file ({version}) and git tag ({tag_show}) disagree"
    return {"version": version, "source": revision, "tag": tag, "tags": tags, "dirty": dirty,
            "detail": detail, "warning": warn}


# md5 of the nested .gitignore as shipped from v0.24.0 to v2.6.0 (same map
# as _install_utils.NESTED_GITIGNORE_PRISTINE_MD5; this file ships alone in
# the installed layers, so it carries its own copy)
OLD_NESTED_GITIGNORE_MD5 = frozenset((
    "52658b88fbb479b058fab3ef0aa65a5f", "6bd14f6c445816b49da7ae6bc7d7ef30",
    "e8ba38b9ecfb43e01bb5c0e1100505ff", "42d97c71f5f32d22d50eed8d222e27c8",
    "d1a73d93702377928056ef48a6b4f7cf", "86696fc9f1ca98198caab904bc5cb01d",
))


def check_ignore(host_root: Path, cat_dir_name="cursor-agent-team"):
    """Inspect the owning index and effective exclusions for new state."""
    ws = host_root / cat_dir_name / "ai_workspace"
    if not ws.is_dir() or ws.is_symlink() or ws.parent.is_symlink():
        return {"tracked_files": None, "policy": "none", "status": "critical",
                "detail": "no ai_workspace/ — cannot save state. Restore or install the workspace."}
    cat = ws.parent
    owner = cat if (cat / ".git").exists() else host_root
    actual = run_git(cat, "rev-parse", "--show-toplevel")
    issues = []
    if not actual or Path(actual).resolve() != owner.resolve():
        issues.append("cannot identify owning Git repository")
    elif not run_git(cat, "symbolic-ref", "--quiet", "HEAD"):
        issues.append("detached HEAD: switch to a private local branch")

    def paths(*args):
        raw = run_git(cat, "ls-files", "-z", *args, "--", "ai_workspace")
        if raw is None:
            issues.append("Git index unavailable")
        return {p for p in (raw or "").split("\0") if p}

    def durable(names):
        return {p for p in names if not p.startswith(("ai_workspace/inspiration_capital/cards/",
                                                     "ai_workspace/sessions/"))
                and not set(p.split("/")) & {"temp", "__pycache__", ".pytest_cache"}
                and not p.endswith((".log", ".bak", ".pyc", ".DS_Store"))}

    n = len(durable(paths()))
    pending = durable(paths("--others", "--exclude-standard"))
    ignored = durable(paths("--others", "--ignored", "--exclude-standard"))
    probes = ["ai_workspace/" + name for name in
              ("notes/closing-log.md", "notes/2000-01-01-snapshot-01.md",
               "memory/decisions/20000101-000000-probe.md",
               "plans/PLAN-CAT-001.md", "discussion_topics.md", "scratchpad/notes/session.md")]
    try:
        probe = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=cat,
                               input="\0".join(probes) + "\0", capture_output=True, text=True, timeout=10)
        blocked = probe.stdout.strip("\0").split("\0") if probe.stdout else []
        if probe.returncode not in (0, 1):
            issues.append("cannot determine effective Git exclusions")
    except (OSError, subprocess.TimeoutExpired):
        blocked = []
        issues.append("cannot determine effective Git exclusions")
    if not n:
        issues.append("no workspace files in the index")
    if ignored or blocked:
        issues.append("Git ignores state (no forced add): " + ", ".join(sorted(ignored | set(blocked))[:3]))
    nested_ignore = host_root / cat_dir_name / ".gitignore"
    policy = "unknown"
    memory_ignored = False
    if nested_ignore.is_file():
        gi = nested_ignore.read_text(encoding="utf-8")
        active = [l.strip() for l in gi.splitlines() if l.strip() and not l.lstrip().startswith("#")]
        memory_ignored = ("ai_workspace/notes/" in active or "ai_workspace/**" in active
                          or any(l.startswith("ai_workspace/scratchpad/*") for l in active))
        if "agent memory, tracked" in gi or "v2.7.0: agent memory is tracked" in gi:
            policy = "memory-v2.7"                  # shipped, or brought up to it in place
        elif "CAT STATE LAYER" in gi:
            policy = "whitelist-v0.24"
        elif "ai_workspace/**" in gi:
            policy = "legacy-ignore-all"
        else:
            policy = "custom"
    untracked = len(pending | ignored)
    status = "critical" if issues else ("warn" if untracked else "ok")
    warning = None
    # a warning only for a file nobody touched: an older pristine one (md5).
    # A host that un-commented a zone on purpose, or a file the installer
    # rewrote, is a decision, not an oversight.
    pristine_old = False
    if memory_ignored and policy not in ("legacy-ignore-all", "memory-v2.7") and nested_ignore.is_file():
        import hashlib
        pristine_old = hashlib.md5(nested_ignore.read_bytes()).hexdigest() in OLD_NESTED_GITIGNORE_MD5
    if pristine_old:
        warning = ("the nested .gitignore predates v2.7.0: it still excludes notes/ or scratchpad/ "
                   "(agent memory is tracked since v2.7.0) — replace it with the shipped file")
    detail = (f"owner={owner}, {n} state files in index, {len(pending)} untracked, "
              f"{len(ignored)} ignored, .gitignore policy={policy}")
    if issues:
        detail += " — " + " / ".join(dict.fromkeys(issues)) + ". Review before closing. --no-commit is disk only."
    return {"tracked_files": n, "policy": policy, "status": status, "warning": warning,
            "untracked_memory": untracked, "ignored": len(ignored), "pending": len(pending),
            "blocked": blocked, "owner": str(owner), "detail": detail}


def check_parallel(host_root: Path, cat_dir_name="cursor-agent-team"):
    """v2.7.0: is this a branch worktree of the parallel mode, and how many
    are open? Informational — nothing here is an issue by itself."""
    linked = (host_root / ".git").is_file()
    branch = run_git(host_root, "rev-parse", "--abbrev-ref", "HEAD") or ""
    m = re.match(r"^cat/(P[1-9][0-9]*)-(.+)$", branch)
    if linked and m:
        detail = (f"branch worktree of {m.group(1)} ({m.group(2)}); its memory goes under "
                  f"{cat_dir_name}/ai_workspace/branches/{m.group(1)}/")
    elif linked:
        detail = "a linked worktree that is not a CAT branch worktree"
    else:
        open_dirs = sorted(p.name for p in (host_root / ".cat" / "worktrees").glob("P*") if p.is_dir()) \
            if (host_root / ".cat" / "worktrees").is_dir() else []
        detail = (f"main checkout; {len(open_dirs)} branch worktree(s) open"
                  + (f" ({', '.join(open_dirs)})" if open_dirs else "")
                  + " — cat_parallel.py status lists them")
    return {"linked": linked, "branch": m.group(1) if m else None,
            "open_worktrees": 0 if linked else len(open_dirs), "detail": detail}


def check_layout(host_root: Path, cat_dir_name="cursor-agent-team"):
    """Layout check: do the places a submodule is recorded in agree with each
    other — the nested .git, the gitlink in the host index, the .gitmodules
    entry. Any disagreement means the layout is neither of the two shapes."""
    issues = []
    host_git = host_root / ".git"
    if not (host_git.is_dir() or host_git.is_file()):
        return {"issues": [], "detail": "host is not a git repo"}
    ls = run_git(host_root, "ls-files", "-s", "--", cat_dir_name) or ""
    cat_links = [l for l in ls.splitlines()
                 if l.startswith("160000 ") and l.partition("\t")[2] == cat_dir_name]
    gitmodules_cat = False
    if (host_root / ".gitmodules").is_file():
        gm = (host_root / ".gitmodules").read_text(encoding="utf-8")
        for ln in gm.splitlines():
            s = ln.strip()
            if s.startswith("path") and "=" in s:
                if s.split("=", 1)[1].strip().strip('"') == cat_dir_name:
                    gitmodules_cat = True
    if gitmodules_cat and not cat_links:
        issues.append(".gitmodules has an entry for CAT but the host index "
                      "has no gitlink")
    if cat_links and not gitmodules_cat:
        issues.append("CAT gitlink lacks .gitmodules entry")
    if cat_links and not (host_root / cat_dir_name / ".git").exists():
        issues.append("gitlink registered but no nested .git")
    return {"issues": issues,
            "detail": f"gitlinks={len(cat_links)}; issues={len(issues)}"}


def _version_tuple(text):
    """'v2.5.1' / '2.5.1' -> (2, 5, 1). Anything else -> None — including
    values that are not strings (a hand-edited record may hold a number)."""
    if not isinstance(text, str):
        return None
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)$", text.strip())
    return tuple(int(x) for x in m.groups()) if m else None


def check_install(host_root: Path, cat_root: Path):
    """Install-layer check (v2.5.1, issue #12). The four original checks read
    the product tree only. A host can therefore carry a product tree at one
    version and an installed layer (skills, rules, commands) at another, and
    pass — which is how a write-gateway defect fixed in the product tree went
    on reproducing from the stale copies.

    Reads every install record (<host>/.<host-dir>/.cursor-agent-team-installed
    — a host can carry one per IDE) and compares, file by file, what is
    installed with what the product tree would install now:
      - a record version older than VERSION, or any installed file that
        differs from its source: critical (the layer is stale)
      - identical content but no install since the product tree changed:
        warn (nothing to fix; recorded so a real reinstall is not assumed)
    No record means the check does not apply (e.g. submodule-only installs).
    """
    markers = [m for m in sorted(host_root.glob(".*/.cursor-agent-team-installed"))
               if m.is_file()]
    if not markers:
        return {"applicable": False, "status": "ok",
                "detail": "no install record (check not applicable)"}

    # where each installer copies from, by the host directory it installs into.
    # WorkBuddy skills come from the generated `_workbuddy/skills/` tree (not
    # the host-agnostic `_skills/`), because they carry agent_created: true
    # and WorkBuddy routing cues — v2.6.0 (FR-WB-002, clean-room test).
    source_dirs = {
        ".cursor": "_cursor",
        ".claude": "_claude",
        ".trae": "_trae_cn",
        ".workbuddy": "_workbuddy",
    }
    src_text = (cat_root / "VERSION").read_text(encoding="utf-8") \
        if (cat_root / "VERSION").is_file() else ""
    ver_prod = _version_tuple(src_text)

    per_record, problems = [], []
    stale_all, missing_all = [], []
    for marker in markers:
        host_dir = marker.parent.name
        src_dir = source_dirs.get(host_dir, "_trae_cn")
        try:
            rec = json.loads(marker.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            rec = None
            err = str(e)
        else:
            # valid JSON that is not an object (a list, a string, null) is as
            # unreadable as broken JSON: v2.5.1–v2.5.8 reached rec.get() with
            # it and the whole run ended in a traceback (v2.5.9)
            err = "record is not a JSON object"
        if not isinstance(rec, dict):
            per_record.append({"marker": str(marker), "status": "critical",
                               "stale": [], "missing": [], "warning": None,
                               "detail": f"{host_dir}: install record unreadable: {err}"})
            problems.append(f"{host_dir}: install record unreadable")
            continue
        raw_files = rec.get("files", [])
        files = [f for f in (raw_files if isinstance(raw_files, list) else [])
                 if isinstance(f, str)]

        def product_source(rel, _dir=src_dir, _host=host_dir):
            """Installed path -> the product-tree file it is a copy of."""
            parts = rel.split("/")
            if len(parts) >= 4 and parts[1] == "skills":
                # WorkBuddy skills are generated from _skills/ into
                # _workbuddy/skills/ with frontmatter/body transforms; compare
                # against the generated tree, else every skill looks stale.
                skills_root = ("_workbuddy/skills" if _host == ".workbuddy"
                               else "_skills")
                return cat_root / skills_root / Path(*parts[2:])
            if len(parts) == 3 and parts[1] in ("rules", "commands"):
                return cat_root / _dir / parts[1] / parts[2]
            return None                               # e.g. AGENTS.md: host-owned

        stale, missing = [], []
        for rel in files:
            src = product_source(rel)
            if src is None or not src.is_file():
                continue                               # no longer shipped: not stale
            dst = host_root / rel
            if not dst.is_file():
                missing.append(rel)
            elif dst.read_bytes() != src.read_bytes():
                stale.append(rel)

        ver_raw = rec.get("version")
        ver_rec = _version_tuple(ver_raw)
        older = bool(ver_rec and ver_prod and ver_rec < ver_prod)
        # shown as written when it is a non-empty string, else "not recorded"
        # (same wording as the installers' end-of-run note, v2.5.4)
        ver_shown = ver_raw if isinstance(ver_raw, str) and ver_raw.strip() else "not recorded"

        rec_problems = []
        if older:
            rec_problems.append(f"installed {ver_shown}, product tree "
                                f"v{'.'.join(map(str, ver_prod))}")
        if stale:
            rec_problems.append(f"{len(stale)} installed file(s) differ from the product tree")
        if missing:
            rec_problems.append(f"{len(missing)} listed file(s) missing")

        warn = None
        if not rec_problems:
            raw_stamp = rec.get("installed_at")
            if isinstance(raw_stamp, str):
                try:
                    installed_at = datetime.strptime(raw_stamp, "%Y-%m-%d %H:%M:%S")
                    newest = max(p.stat().st_mtime for p in src_files(cat_root)
                                 if p.is_file())
                    # The record keeps whole seconds; a file's mtime carries
                    # fractions. A file written in the install's own second is
                    # therefore not "after" it — only the next second is (v2.5.7).
                    if datetime.fromtimestamp(newest) >= installed_at + timedelta(seconds=1):
                        warn = "product tree changed after the last install; " \
                               "installed files are identical, no action needed"
                except (ValueError, OSError, StopIteration):
                    pass
            # a non-string stamp (null, a number: a hand-edited record) has no
            # comparable time; v2.5.1–v2.5.7 raised TypeError here and the
            # whole run ended in a traceback (v2.5.8)

        status = "critical" if rec_problems else "ok"
        per_record.append({
            "marker": str(marker), "status": status,
            # the JSON field keeps the raw value; only the printed text normalises it
            "recorded_version": ver_raw, "stale": stale,
            "missing": missing, "warning": warn,
            "detail": (f"{host_dir}: record {ver_shown}, "
                       f"{len(rec_problems)} problem(s): " + "; ".join(rec_problems))
            if rec_problems
            else f"{host_dir}: record {ver_shown}; installed files match the product tree"})
        if rec_problems:
            problems.append(f"{host_dir}: " + "; ".join(rec_problems))
            stale_all.extend(stale)          # installed paths start with their
            missing_all.extend(missing)      # own host dir, so they stay distinct

    warnings = [r["warning"] for r in per_record if r.get("warning")]
    return {"applicable": True,
            "status": "critical" if problems else "ok",
            "records": per_record,
            "stale": stale_all, "missing": missing_all,
            "warning": "; ".join(warnings) if warnings else None,
            "detail": "; ".join(r["detail"] for r in per_record)}


# The managed AGENTS.md section the installers write for the round-close rule
# (每轮收尾落盘). This file ships alone in the installed doctor skill, so it
# carries its own copy of the wording; _scripts/tests/test_round_close_rule.py
# keeps it byte-equal with _install_utils.ROUND_CLOSE_SECTION.
ROUND_CLOSE_START = ("<!-- CAT:ROUND-CLOSE START (managed by the "
                     "cursor-agent-team installers — do not edit between "
                     "the markers) -->")
ROUND_CLOSE_END = "<!-- CAT:ROUND-CLOSE END -->"
ROUND_CLOSE_HEADING = "## 每轮收尾落盘 (Cursor Agent Team)"
ROUND_CLOSE_BODY = """状态落盘到 `cursor-agent-team/ai_workspace/`，不留在对话里。满足任一触发时机就做一轮收尾：完成一轮实质性工作（方案或决定敲定、一节改完、一轮审阅改完）；换章节、换话题或开始下一阶段之前；每天收工之前；用户说「先停一下」的时候；上下文明细快满、即将被压缩之前。

先确认所在检出。在普通目录宿主中，每个独立会话各用一棵工作树，切到目标检出再用其中的脚本。下列主线步骤在分叉里按本段调整。分叉只改分工内的宿主代码，状态写在 `ai_workspace/branches/<Pn>/`，含自己的话题、笔记和草稿。留言只追加，结构化记忆经 `cat_memory.py` 写到共用的 `ai_workspace/memory/`。主话题和共享计划交给主会话，登记表交给 `cat_parallel.py`。

收尾四步：

1. **话题树**。先用 `python3 cursor-agent-team/_scripts/cat_write.py topic-read FILE` 把 `discussion_topics.md` 复制到 `ai_workspace/scratchpad/temp/` 下的新文件，保存返回的 `base`。只在副本追加本轮 round。用 `cat_write.py topic-round FILE --base BASE` 经 `validate_topic_tree.py` 校验写入，或交给收尾命令的 `--tree-file FILE --tree-base BASE`，二选一。分叉读取加 `--branch Pn`，写用 `branch-topic FILE --branch Pn --base BASE`，或交给同一收尾命令写本分叉的 `topic.md`。冲突后重读新稿，只重放本轮改动，不能给旧稿换基线。
2. **状态笔记**。在 `ai_workspace/notes/` 写清进度、决定及理由、未决问题、下一步和关键路径。手工追加用 `python3 cursor-agent-team/_scripts/cat_write.py notes --append "<内容>" <文件名>`。分叉中笔记、记忆门行和快照自动落在自己的 `notes/`。自动收尾用 `--note`，另须用 `--memory ID` 逐条点名本轮记忆或给 `--memory-skipped "理由"`。
3. **计划**。分叉在小结或留言中报告进度。主会话另用 `update_plan_status.py PLAN-ID --status completed` 更新已完成的计划与 `ai_workspace/plans/INDEX.md`。未完成时按实际状态填写。
4. **git**。自动收尾只提交可核对的本轮状态。其余文件逐一复核后用 `python3 cursor-agent-team/_scripts/commit_workspace.py <文件路径...> -m "<提交信息>"` 提交。目标已有暂存、混入旧稿或归属不明时先停下拆分。子模块只在自身本地分支保存，宿主指针不变。

分叉末轮可用 `--summary "结论、验证、遗留和下一步"` 新建并提交 `summary.md`。已有小结单独复核提交。分叉先 `sync`，冲突留在分叉处理。验证并评审最新提交，依次 `cat_parallel.py merge --reviewed SHA`，基线变化就重新同步复审。小结合回后再 `close`。主会话用 `cat_parallel.py handoff` 读已合入的小结，核对后按需汇总到主树。

不在项目根新建 HANDOFF、STATE 之类的状态文件，状态唯一信源是 `cursor-agent-team/ai_workspace/`。精确细节以文件和 git 为准，不依赖对话记忆。完整收尾协议见 `cursor-agent-team/AGENTS-GUIDE.md` 第 4 节，自动收尾入口为 `python3 cursor-agent-team/_scripts/closing_protocol.py`，须带记忆闸门参数。"""
# what must sit between the two markers in a host AGENTS.md
ROUND_CLOSE_BETWEEN = f"\n{ROUND_CLOSE_HEADING}\n\n{ROUND_CLOSE_BODY}\n"


def check_round_close(host_root: Path) -> dict:
    """Round-close rule check (v3.1.0): the managed CAT:ROUND-CLOSE section in
    the host root AGENTS.md exists and is byte-current with the product text.

    The section is EXPECTED on the hosts whose always-on channel is AGENTS.md
    — a .trae or .workbuddy install record; its absence there is critical
    (the rule never reaches the host's agents). On the rules-directory hosts
    (.cursor / .claude records) the same text ships as a rule file and the
    section is not expected: the check reports n/a and stays green. A present
    section that drifted from the product wording is critical with the same
    remedy as a stale install layer: run the installer again."""
    agents = host_root / "AGENTS.md"
    text = ""
    if agents.is_file():
        try:
            text = agents.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
    if ROUND_CLOSE_START in text and ROUND_CLOSE_END in text:
        m = re.search(re.escape(ROUND_CLOSE_START) + r"(.*?)" + re.escape(ROUND_CLOSE_END),
                      text, re.S)
        if m is not None and m.group(1) == ROUND_CLOSE_BETWEEN:
            return {"status": "ok", "critical": None,
                    "detail": "round-close section present and current"}
        return {"status": "critical",
                "critical": "round-close section drifted in AGENTS.md "
                            "(run the installer again to refresh it)",
                "detail": "round-close section present but drifted from the product text"}
    # no section — is this host supposed to carry one?
    channel = any(p.parent.name in (".trae", ".workbuddy")
                  for p in host_root.glob(".*/.cursor-agent-team-installed") if p.is_file())
    if channel:
        return {"status": "critical",
                "critical": "no round-close section in AGENTS.md "
                            "(run the installer again to add it)",
                "detail": "no round-close section in AGENTS.md (required on this host)"}
    if not agents.is_file():
        return {"status": "ok", "critical": None,
                "detail": "no AGENTS.md at the host root (check not applicable)"}
    return {"status": "ok", "critical": None,
            "detail": "not applicable (on this host the round-close rule "
                      "ships in the rules directory, not AGENTS.md)"}


def check_memory(cat_root: Path) -> dict:
    """Agent memory (3.0.0): (active memories, active memories past
    stale_after). Read from the headers only; a memory whose header cannot
    be read is not counted. Self-contained on purpose — the installed copy
    of this file has no sibling to import."""
    import glob
    mem = cat_root / "ai_workspace" / "memory"
    if not mem.is_dir():
        return {"present": False, "active": 0, "stale": 0,
                "detail": "no memory/ directory (scaffolded since 3.0.0; the installer adds it)"}
    today = date.today().isoformat()
    active = stale = 0
    stamp = re.compile(r"^\d{8}-\d{6}-.+\.md$")
    for p in glob.glob(str(mem / "*" / "*.md")):
        if not stamp.match(os.path.basename(p)):
            continue                                # a class README
        try:
            lines = open(p, encoding="utf-8").read().split("\n")
        except (OSError, UnicodeDecodeError):
            continue
        status = after = None
        for ln in lines[1:]:
            if ln.strip() == "---":
                break
            if ln.startswith("status:"):
                status = ln.split(":", 1)[1].strip().strip("\"'")
            elif ln.startswith("stale_after:"):
                after = ln.split(":", 1)[1].strip().strip("\"'")
        if status == "active":
            active += 1
            if after and after < today:
                stale += 1
    word = "memory" if active == 1 else "memories"
    detail = f"{active} {word}, {stale} past stale_after"
    return {"present": True, "active": active, "stale": stale, "detail": detail}


# what the four installers copy out of the product tree. _workbuddy/skills is
# generated from _skills/ and is what the WorkBuddy installer copies (v2.6.0).
INSTALL_SOURCE_DIRS = ("_skills", "_cursor/rules", "_cursor/commands",
                       "_claude/rules", "_claude/commands",
                       "_trae_cn/rules", "_trae_cn/commands",
                       "_workbuddy/skills")


def src_files(cat_root: Path):
    """Product-tree files an install would copy."""
    for sub in INSTALL_SOURCE_DIRS:
        d = cat_root / sub
        if d.is_dir():
            yield from (p for p in d.rglob("*") if p.is_file())


def doctor(host_root: Path, json_out=False):
    host_root = host_root.resolve()
    cat = host_root / "cursor-agent-team"
    cat = cat if cat.is_dir() else (PRODUCT if PRODUCT.name == "cursor-agent-team" else cat)
    cat_root = cat.resolve()

    form, form_detail = detect_form(host_root)
    ver = check_version(cat_root)
    ign = check_ignore(host_root)
    lay = check_layout(host_root)
    inst = check_install(host_root, cat_root)
    par = check_parallel(host_root)
    rc = check_round_close(host_root)       # v3.1.0: the round-close rule section
    mem = check_memory(cat_root)            # 3.0.0: a count, not a check

    criticals = []
    if form not in ("plain-dir", "submodule"):
        criticals.append(f"form={form} ({form_detail})")
    if ign["status"] == "critical":
        # v2.6.0 (FR-WB-002): the label used to hard-code "(legacy ignore-all)"
        # even when the detected policy was whitelist-v0.24 and the state was
        # simply untracked (e.g. the host ignores cursor-agent-team/ wholesale).
        # Report the actual policy instead of a misleading fixed string.
        criticals.append("state storage: " + ign["detail"])
    # when the form is unknown, its own critical line already carries the
    # mismatch; the layout check then only lists it in its issues
    if lay["issues"] and form != "unknown":
        criticals.append("irregular layout: " + "; ".join(lay["issues"]))
    if inst["status"] == "critical":
        criticals.append("install layer stale (run the installer again)")
    if rc["status"] == "critical":
        criticals.append(rc["critical"])

    result = {
        "host": str(host_root), "form": form, "form_detail": form_detail,
        "version": ver, "ignore": ign, "layout": lay, "install": inst,
        "parallel": par,
        "round_close": rc,
        "memory": mem,
        "criticals": criticals, "ok": not criticals,
    }

    if json_out:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "OK" if result["ok"] else "ISSUES"
        print(f"cat_doctor: {status}  (host: {host_root})")
        print(f"  form    : {form} — {form_detail}")
        print(f"  version : {ver['detail']}" + (f"  [WARN {ver['warning']}]" if ver['warning'] else ""))
        print(f"  ignore  : {ign['detail']}  [{ign['status']}]"
              + (f"  [WARN {ign['warning']}]" if ign.get("warning") else ""))
        print(f"  parallel: {par['detail']}")
        print(f"  layout  : {lay['detail']}")
        for issue in lay["issues"]:
            print(f"            issue: {issue}")
        if not inst["applicable"]:
            print(f"  install : {inst['detail']}  [n/a]")
        else:
            for i, rec in enumerate(inst["records"]):
                print(("  install : " if i == 0 else "            ") + rec["detail"]
                      + (f"  [WARN {rec['warning']}]" if rec.get("warning") else ""))
                stale = rec.get("stale", [])
                for s in stale[:5]:
                    print(f"            stale: {s}")
                if len(stale) > 5:
                    print(f"            ... and {len(stale) - 5} more")
                for s in rec.get("missing", [])[:5]:
                    print(f"            missing: {s}")
        print(f"  roundclose: {rc['detail']}  [{rc['status']}]")
        for c in criticals:
            print(f"  CRITICAL: {c}")
        # the last line (3.0.0): agent memory at a glance
        print(f"  memory  : {mem['detail']}")
    return result


def fleet(roots, json_out=False):
    rows, all_ok = [], True
    for r in roots:
        res = doctor(Path(r), json_out=False)
        all_ok = all_ok and res["ok"]
        rows.append(res)
    if json_out:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        print(f"{'HOST':<42} {'FORM':<28} {'VER':<9} {'IGNORE':<9} OK")
        for r in rows:
            print(f"{r['host']:<42} {r['form']:<28} "
                  f"{(r['version']['version'] or '?')[:8]:<9} "
                  f"{r['ignore']['status']:<9} {'yes' if r['ok'] else 'NO'}")
    return all_ok, rows


def main() -> int:
    p = argparse.ArgumentParser(description="CAT cold-start & deployment health check")
    p.add_argument("--root", help="host repo root (default: this product's parent)")
    p.add_argument("--fleet", nargs="+", metavar="HOST_ROOT",
                   help="audit multiple host roots (read-only)")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    if args.fleet:
        ok, _ = fleet(args.fleet, args.json)
        return 0 if ok else 1
    root = Path(args.root) if args.root else PRODUCT.parent
    res = doctor(root, args.json)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
