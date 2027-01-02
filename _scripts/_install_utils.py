#!/usr/bin/env python3
"""Shared utilities for cross-platform install scripts."""

import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

COLORS = {
    "red": "\033[0;31m",
    "green": "\033[0;32m",
    "yellow": "\033[1;33m",
}
NC = "\033[0m"


def colored_print(msg, color="green"):
    """Print colored message. Falls back to plain text if color unsupported."""
    code = COLORS.get(color, "")
    if code:
        print(f"{code}{msg}{NC}")
    else:
        print(msg)


def ensure_dir(path):
    """Create directory (and parents) if it doesn't exist."""
    os.makedirs(path, exist_ok=True)


def copy_file(src, dst, overwrite=True):
    """Copy a single file. Returns True on success, False on failure."""
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if not overwrite and os.path.lexists(dst):
            return False
        shutil.copy2(src, dst)
        return True
    except (FileNotFoundError, OSError) as e:
        colored_print(f"Error copying {src} -> {dst}: {e}", "red")
        return False


def _validate_destination(path, project_root):
    """Reject symlinked destination components and paths outside project_root."""
    root = os.path.abspath(project_root)
    resolved_root = os.path.realpath(root)
    absolute = os.path.abspath(path)
    try:
        if os.path.commonpath([root, absolute]) != root:
            raise OSError(f"destination is outside project root: {path}")
    except ValueError:
        raise OSError(f"destination is outside project root: {path}")
    current = root
    relative = os.path.relpath(absolute, root)
    if relative != ".":
        for component in relative.split(os.sep):
            current = os.path.join(current, component)
            if os.path.islink(current):
                raise OSError(f"destination contains symlink: {current}")
    if os.path.commonpath([resolved_root, os.path.realpath(absolute)]) != resolved_root:
        raise OSError(f"resolved destination is outside project root: {path}")


def load_owned_files(install_info_path):
    """Load the previously-installed file list (ownership record).

    Returns [] when no record exists (first install).
    """
    try:
        with open(install_info_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [x for x in data.get("files", []) if isinstance(x, str)]
    except (OSError, json.JSONDecodeError):
        return []


def _is_cat_owned_target(dst_rel: str, target_rel: str) -> bool:
    """Files inside a CAT skill directory are CAT's, not the host's.

    v0.33.1 (fleet audit 2026-12-01): 36 of 38 hosts had master/mask skills
    that no install record listed (copied by hand or by an older installer),
    so `copy_dirs` treated them as user files and skipped them on every
    re-install — the install layer silently froze at v0.20-v0.29 while the
    product tree moved on. A directory named cursor-agent-team* under
    <host>/.*/skills/ is by construction CAT-owned: only SKILL.md and
    scripts/* live there by design, so those are refreshed even without a
    record; anything else a host dropped in (notes, obsolete files, custom
    skills) stays protected. Hosts that deliberately customise a CAT skill
    set CAT_PRESERVE_UNRECORDED=1 to restore the old keep-everything
    behaviour. `target_rel` is the file path relative to the host root."""
    if os.environ.get("CAT_PRESERVE_UNRECORDED"):
        return False
    parts = target_rel.replace("\\", "/").split("/")
    if "skills" not in parts:
        return False
    i = parts.index("skills")
    if i + 2 >= len(parts) or not parts[i + 1].startswith("cursor-agent-team"):
        return False
    leaf = parts[-1]
    return leaf == "SKILL.md" or "scripts" in parts[i + 2:]


def detect_local_edits(install_info_path, project_root):
    """Detect host modifications to installer-owned files.

    Returns ([owned_files], [edited_files]). A file counts as locally
    edited when its content differs from the install record's md5 map
    (recorded since v0.24.0; files without an md5 entry are assumed
    unedited to avoid false alarms on legacy records).
    """
    owned = load_owned_files(install_info_path)
    if not owned:
        return [], []
    try:
        with open(install_info_path, "r", encoding="utf-8") as f:
            md5map = json.load(f).get("md5", {})
    except (OSError, json.JSONDecodeError):
        return owned, []
    edited = []
    for rel in owned:
        recorded = md5map.get(rel)
        if not recorded:
            continue
        p = os.path.join(project_root, rel)
        if os.path.isfile(p):
            with open(p, "rb") as fh:
                actual = hashlib.md5(fh.read()).hexdigest()
            if actual != recorded:
                edited.append(rel)
    return owned, edited


def copy_files(file_list, src_base, dst_base):
    """Batch copy files. file_list is [(src_rel, dst_rel), ...].
    Returns (success_list, fail_list)."""
    success, fail = [], []
    for src_rel, dst_rel in file_list:
        src = os.path.join(src_base, src_rel)
        dst = os.path.join(dst_base, dst_rel)
        try:
            _validate_destination(dst, dst_base)
        except OSError as e:
            colored_print(f"Error copying {src} -> {dst}: {e}", "red")
            fail.append(dst_rel)
            continue
        if copy_file(src, dst):
            success.append(dst_rel)
            colored_print(f"  ✓ {dst_rel}", "green")
        else:
            fail.append(dst_rel)
            colored_print(f"  ✗ {dst_rel}", "red")
    return success, fail


def copy_dirs(dir_list, src_base, dst_base, owned_files=None):
    """Merge-copy directories while preserving existing destination files.

    Returns individual copied files so recorded-file-only uninstall does not
    remove user-owned files added to an installed directory.
    """
    success, fail = [], []
    owned_files = set(owned_files or [])
    for src_rel, dst_rel in dir_list:
        src = os.path.join(src_base, src_rel)
        dst = os.path.join(dst_base, dst_rel)
        try:
            if not os.path.isdir(src):
                raise FileNotFoundError(src)
            copied = []
            for root, _, filenames in os.walk(src):
                rel_root = os.path.relpath(root, src)
                target_root = dst if rel_root == "." else os.path.join(dst, rel_root)
                _validate_destination(target_root, dst_base)
                os.makedirs(target_root, exist_ok=True)
                for filename in sorted(filenames):
                    source_file = os.path.join(root, filename)
                    target_file = os.path.join(target_root, filename)
                    target_rel = os.path.relpath(target_file, dst_base)
                    _validate_destination(target_file, dst_base)
                    if (os.path.lexists(target_file) and target_rel not in owned_files
                            and not _is_cat_owned_target(dst_rel, target_rel)):
                        continue
                    shutil.copy2(source_file, target_file)
                    copied.append(os.path.relpath(target_file, dst_base))
            success.extend(copied)
            colored_print(f"  ✓ {dst_rel}", "green")
        except (FileNotFoundError, OSError) as e:
            fail.append(dst_rel)
            colored_print(f"  ✗ {dst_rel}: {e}", "red")
    return success, fail


def get_version(submodule_dir):
    """Get version from an exact tag, then tracked release metadata."""
    version = "0.1.0"
    try:
        result = subprocess.run(
            ["git", "describe", "--tags", "--exact-match", "HEAD"],
            cwd=submodule_dir, capture_output=True, text=True,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except FileNotFoundError:
        pass

    version_file = os.path.join(submodule_dir, "VERSION")
    if os.path.isfile(version_file):
        with open(version_file, encoding="utf-8") as f:
            value = f.read().strip()
        if value:
            return value if value.startswith("v") else f"v{value}"

    changelog = os.path.join(submodule_dir, "CHANGELOG.md")
    if os.path.isfile(changelog):
        with open(changelog, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"^## \[(.+?)\]", line)
                if m:
                    version = m.group(1)
                    break
    return version


def project_root_for(install_info_path):
    """Host root that owns an install record: the parent of the .<host>/
    directory the record lives in (<host>/.trae/.cursor-agent-team-installed
    -> <host>). Record paths are relative to it."""
    return os.path.dirname(os.path.dirname(os.path.abspath(install_info_path)))


# installer entrypoint for each host directory an install record can live in
LAYER_INSTALLERS = {".trae": "install_trae_cn.py", ".cursor": "install.py --ide cursor",
                    ".claude": "install_claude_code.py",
                    ".workbuddy": "install.py --ide workbuddy"}   # v2.6.0


def other_platform_layers(project_root, version, this_host_dir):
    """Install records of the OTHER platforms on this host whose recorded
    version is older than the one just installed (issue #16). Upgrading the
    product tree and re-running one installer leaves the other platforms'
    layers — skills, rules, commands — at the old version, silently: each
    installer only rewrites its own layer. Returns [(host_dir, recorded)].
    """
    others = []
    for host_dir in sorted(LAYER_INSTALLERS):
        if host_dir == this_host_dir:
            continue
        marker = os.path.join(project_root, host_dir, ".cursor-agent-team-installed")
        if not os.path.isfile(marker):
            continue                               # platform not installed here
        try:
            with open(marker, encoding="utf-8") as f:
                rec = json.load(f)
        except (OSError, ValueError):
            rec = None
        if not isinstance(rec, dict):
            others.append((host_dir, None))        # unreadable, or not a record
            continue
        recorded = rec.get("version")
        if not isinstance(recorded, str):
            # the installers only ever write a string; anything else (a list,
            # a dict, a bare number) is not a version to compare or to print
            recorded = "" if recorded is not None else None
        if recorded is None or not re.findall(r"\d+", recorded):
            # nothing to compare: whether the layer is behind is unknown, so
            # it is named rather than passed over in silence
            others.append((host_dir, recorded or ""))
        elif _version_older(recorded, version):
            others.append((host_dir, recorded))
    return others


def _version_older(a, b):
    """True when version a sorts below b ('v2.5.1' and '2.5.1' both accepted)."""
    def key(v):
        nums = re.findall(r"\d+", str(v or ""))
        return tuple(int(n) for n in nums) if nums else ()
    ka, kb = key(a), key(b)
    return bool(ka) and bool(kb) and ka < kb


def print_other_platform_note(project_root, version, this_host_dir, submodule_dir):
    """Closing note of each installer: list the other platforms' layers on
    this host that are behind, with the command that brings each up to date.
    A layer whose record cannot be read is listed too, under its own words —
    whether it is behind is exactly what could not be determined."""
    behind = other_platform_layers(project_root, version, this_host_dir)
    if not behind:
        return                                   # silent when nothing is behind
    if all(not recorded for _, recorded in behind):
        lead = ("Note: another platform's install record on this host has no "
                "readable version; its layer may be behind ")
    else:
        lead = "Note: other platform layer(s) on this host are behind "
    colored_print(lead + f"{version}:", "yellow")
    for host_dir, recorded in behind:
        entry = LAYER_INSTALLERS[host_dir]
        if recorded is None:
            print(f"  {host_dir}/  install record unreadable")
        elif recorded:
            print(f"  {host_dir}/  installed {recorded}")
        else:
            print(f"  {host_dir}/  installed, version not recorded")
        print(f"    update: python {submodule_dir}/{entry}")
    print("  Each installer rewrites only its own layer; run the one for each")
    print("  platform you use (or `cat_doctor.py` lists every stale layer).")
    print()


# one-line labels for the mask commands; the Cursor and Claude Code command
# files carry no frontmatter, so the labels live here and the summary lists
# exactly the commands the installer copied (v2.5.5)
COMMAND_LABELS = {
    "discuss": "Discussion partner",
    "prompt_engineer": "Prompt engineer",
    "crew": "Crew member",
    "writer": "Writer (Draft -> Review -> Final)",
    "spec_translator": "Spec-Kit translator",
    "workflow": "Supervised parallel executor",
}


def print_command_summary(command_files, title):
    """Print `<title>` and one line per command the installer copied, taken
    from the installer's own copy manifest — a command added to the manifest
    shows up here without anyone remembering to edit a second list."""
    names = sorted(os.path.splitext(os.path.basename(dst))[0]
                   for _, dst in command_files)
    print(title)
    for name in names:
        print(f"  /{name} - {COMMAND_LABELS.get(name, name)}")
    print()


def write_install_info(path, version, platform_name, files_list):
    """Write JSON installation record for artifacts owned by this install."""
    owned_files = list(dict.fromkeys(item for item in files_list if isinstance(item, str)))
    md5map = {}
    for rel in owned_files:
        # Paths in the record are relative to the HOST root, not to the
        # record's own directory (.trae/). Since v0.24.0 this line joined
        # ".trae" a second time, every read raised OSError and was swallowed
        # below — so the md5 map was always empty and detect_local_edits()
        # never warned. Fixed in v2.5.1 (issue #12, install-layer case).
        p = rel if os.path.isabs(rel) else os.path.join(project_root_for(path), rel)
        try:
            with open(p, "rb") as fh:
                md5map[rel] = hashlib.md5(fh.read()).hexdigest()
        except OSError:
            pass
    data = {
        "version": version,
        "installed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": "cursor-agent-team",
        "platform": platform_name,
        "files": owned_files,
        "md5": md5map,
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def update_gitignore(project_root, pattern):
    """Add pattern to .gitignore if not already present."""
    gi_path = os.path.join(project_root, ".gitignore")
    existing = ""
    if os.path.isfile(gi_path):
        with open(gi_path, encoding="utf-8") as f:
            existing = f.read()

    lines = existing.splitlines()
    for line in lines:
        stripped = line.strip()
        if stripped == pattern or stripped == f"/{pattern}":
            colored_print(f"  Pattern '{pattern}' already in .gitignore", "yellow")
            return

    with open(gi_path, "a", encoding="utf-8") as f:
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(f"# Cursor AI Agent Team Framework (submodule)\n")
        f.write(f"{pattern}\n")
    colored_print(f"  ✓ Added '{pattern}' to .gitignore", "green")


# md5 of every pristine nested .gitignore this installer knows how to bring
# up to the v2.7.0 policy in place (an edited file is never overwritten).
# (the six layouts the file had from v0.24.0, when notes became excluded,
# to v2.6.0; older files are the ignore-everything policy and are named, not
# rewritten — their layout differs too much to transform safely)
NESTED_GITIGNORE_PRISTINE_MD5 = {
    "52658b88fbb479b058fab3ef0aa65a5f": "v2.5.13-v2.6.0",
    "6bd14f6c445816b49da7ae6bc7d7ef30": "v0.35.0-2026-12-08",
    "e8ba38b9ecfb43e01bb5c0e1100505ff": "2026-12-01",
    "42d97c71f5f32d22d50eed8d222e27c8": "2026-10-27",
    "d1a73d93702377928056ef48a6b4f7cf": "v0.25.0",
    "86696fc9f1ca98198caab904bc5cb01d": "v0.24.0",
}
MEMORY_MARKER = "agent memory, tracked"
UPGRADED_MARKER = "v2.7.0: agent memory is tracked"   # written by the in-place upgrade below
OLD_MEMORY_RULES = ("ai_workspace/scratchpad/*", "!ai_workspace/scratchpad/README.md", "ai_workspace/notes/")
NEW_RUNTIME_RULES = ("ai_workspace/scratchpad/temp/", "ai_workspace/branches/*/scratchpad/temp/")
MEMORY_ZONES = ("notes", "scratchpad")


def state_layer_policy(submodule_dir):
    """v2.7.0: ai_workspace is agent memory — notes/ and the whole
    scratchpad/ are tracked by default. The rules live in the nested
    cursor-agent-team/.gitignore, which no installer owns. So:

      - already on the v2.7.0 policy   nothing to say
      - a pristine older file (md5)    brought up to the new policy in place:
                                       the memory rules are commented out and
                                       the runtime rules for temp/ are added
      - a file with local edits        kept as it is; a warning names the
                                       lines to remove (never overwritten)

    Returns (status, detail). Every installer prints it after the workspace
    step, next to the count of memory files not tracked yet.
    """
    path = os.path.join(submodule_dir, ".gitignore")
    if os.path.isfile(os.path.join(submodule_dir, ".git")):
        return "skipped", "nested .gitignore: git submodule form, the file comes with the tag"
    if not os.path.isfile(path):
        return "skipped", "nested .gitignore: not present"
    with open(path, "rb") as fh:
        raw = fh.read()
    text = raw.decode("utf-8")
    active = [l.strip() for l in text.splitlines() if l.strip() and not l.lstrip().startswith("#")]
    excludes_memory = "ai_workspace/notes/" in active or \
        "ai_workspace/scratchpad/*" in active
    if (MEMORY_MARKER in text or UPGRADED_MARKER in text) and not excludes_memory:
        return "current", "nested .gitignore: v2.7.0 policy (agent memory tracked)"
    version = NESTED_GITIGNORE_PRISTINE_MD5.get(hashlib.md5(raw).hexdigest())
    if excludes_memory and version:
        out = []
        for line in text.splitlines():
            if line.strip() in OLD_MEMORY_RULES:
                out.append(f"# {UPGRADED_MARKER} — uncomment a line to keep that zone untracked")
                out.append("# " + line)
            else:
                out.append(line)
        out += ["", "# runtime artefacts of parallel sessions (v2.7.0)"] + list(NEW_RUNTIME_RULES)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(out) + "\n")
        colored_print(f"  \u2713 Nested .gitignore ({version}, unedited) brought up to the v2.7.0 policy: "
                      "notes/ and scratchpad/ are tracked", "green")
        return "updated", f"nested .gitignore: pristine {version} brought up to the v2.7.0 policy"
    if excludes_memory:
        colored_print("  Warning: the nested cursor-agent-team/.gitignore still excludes agent memory "
                      "(notes/ or scratchpad/). Since v2.7.0 they are tracked. It has local edits, so it "
                      "was not touched; to adopt the policy, comment out these lines:", "yellow")
        for line in active:
            if line in OLD_MEMORY_RULES:
                colored_print(f"      {line}", "yellow")
        return "edited", "nested .gitignore: has local edits and still excludes notes/ or scratchpad/"
    return "custom", "nested .gitignore: custom, does not exclude agent memory"


def print_memory_note(project_root, submodule_dir, cat_dir_name="cursor-agent-team"):
    """One line for the host agent: notes and drafts on disk that git does
    not track yet. They became addable in v2.7.0; whether they are committed
    is the host agent's decision (CAT adds no path on its own)."""
    n = 0
    if os.path.isdir(os.path.join(project_root, ".git")):
        for zone in MEMORY_ZONES:
            zone_root = os.path.join(submodule_dir, "ai_workspace", zone)
            if not os.path.isdir(zone_root):
                continue
            on_disk = 0
            for base, dirs, files in os.walk(zone_root):
                dirs[:] = [d for d in dirs if d != "temp"]
                on_disk += len(files)
            listed = subprocess.run(
                ["git", "ls-files", "-z", "--", f"ai_workspace/{zone}"],
                cwd=submodule_dir, capture_output=True)
            n += max(0, on_disk - listed.stdout.count(b"\0"))
    colored_print("State layer note (v2.7.0): notes/ and scratchpad/ are agent memory and are "
                  "tracked by default; nothing is committed by itself.", "green")
    colored_print(f"  {n} note/scratchpad file(s) on disk are not tracked yet \u2014 commit the ones "
                  "that should travel (commit_workspace.py takes explicit paths).", "yellow")
    return n


# ---------------------------------------------------------------------------
# Round-close rule (每轮收尾落盘) — one text, every host.
#
# The installers whose always-on channel is the host root AGENTS.md (Trae CN,
# WorkBuddy) write it as the managed CAT:ROUND-CLOSE section below, next to
# the CAT:ROUTING section and independent of it. The hosts with a rules
# directory (Cursor, Claude Code) receive the same ROUND_CLOSE_BODY rendered
# by _scripts/convert_rules_trae_cn.py into _cursor/rules/round-close.mdc and
# _claude/rules/round-close.md. cat_doctor.py carries its own copy of the
# section text because the installed doctor ships alone; a test keeps the
# copies equal. No other wording source exists.
# ---------------------------------------------------------------------------

ROUND_CLOSE_START = ("<!-- CAT:ROUND-CLOSE START (managed by the "
                     "cursor-agent-team installers — do not edit between "
                     "the markers) -->")
ROUND_CLOSE_HEADING = "## 每轮收尾落盘 (Cursor Agent Team)"
ROUND_CLOSE_END = "<!-- CAT:ROUND-CLOSE END -->"

ROUND_CLOSE_BODY = """状态落盘到 `cursor-agent-team/ai_workspace/`，不留在对话里。满足任一触发时机就做一轮收尾：完成一轮实质性工作（方案或决定敲定、一节改完、一轮审阅改完）；换章节、换话题或开始下一阶段之前；每天收工之前；用户说「先停一下」的时候；上下文明细快满、即将被压缩之前。

先确认所在检出。在普通目录宿主中，每个独立会话各用一棵工作树，切到目标检出再用其中的脚本。下列主线步骤在分叉里按本段调整。分叉只改分工内的宿主代码，状态写在 `ai_workspace/branches/<Pn>/`，含自己的话题、笔记和草稿。留言只追加，结构化记忆经 `cat_memory.py` 写到共用的 `ai_workspace/memory/`。主话题和共享计划交给主会话，登记表交给 `cat_parallel.py`。

收尾四步：

1. **话题树**。先用 `python3 cursor-agent-team/_scripts/cat_write.py topic-read FILE` 把 `discussion_topics.md` 复制到 `ai_workspace/scratchpad/temp/` 下的新文件，保存返回的 `base`。只在副本追加本轮 round。用 `cat_write.py topic-round FILE --base BASE` 经 `validate_topic_tree.py` 校验写入，或交给收尾命令的 `--tree-file FILE --tree-base BASE`，二选一。分叉读取加 `--branch Pn`，写用 `branch-topic FILE --branch Pn --base BASE`，或交给同一收尾命令写本分叉的 `topic.md`。冲突后重读新稿，只重放本轮改动，不能给旧稿换基线。
2. **状态笔记**。在 `ai_workspace/notes/` 写清进度、决定及理由、未决问题、下一步和关键路径。手工追加用 `python3 cursor-agent-team/_scripts/cat_write.py notes --append "<内容>" <文件名>`。分叉中笔记、记忆门行和快照自动落在自己的 `notes/`。自动收尾用 `--note`，另须用 `--memory ID` 逐条点名本轮记忆或给 `--memory-skipped "理由"`。
3. **计划**。分叉在小结或留言中报告进度。主会话另用 `update_plan_status.py PLAN-ID --status completed` 更新已完成的计划与 `ai_workspace/plans/INDEX.md`。未完成时按实际状态填写。
4. **git**。自动收尾只提交可核对的本轮状态。其余文件逐一复核后用 `python3 cursor-agent-team/_scripts/commit_workspace.py <文件路径...> -m "<提交信息>"` 提交。目标已有暂存、混入旧稿或归属不明时先停下拆分。子模块只在自身本地分支保存，宿主指针不变。

分叉末轮可用 `--summary "结论、验证、遗留和下一步"` 新建并提交 `summary.md`。已有小结单独复核提交。分叉先 `sync`，冲突留在分叉处理。验证并评审最新提交，依次 `cat_parallel.py merge --reviewed SHA`，基线变化就重新同步复审。小结合回后再 `close`。主会话用 `cat_parallel.py handoff` 读已合入的小结，核对后按需汇总到主树。

不在项目根新建 HANDOFF、STATE 之类的状态文件，状态唯一信源是 `cursor-agent-team/ai_workspace/`。精确细节以文件和 git 为准，不依赖对话记忆。完整收尾协议见 `cursor-agent-team/AGENTS-GUIDE.md` 第 4 节，自动收尾入口为 `python3 cursor-agent-team/_scripts/closing_protocol.py`，须带记忆闸门参数。"""

# The full managed section: markers, heading, body, markers. One trailing
# newline; the writers strip it as their shapes need.
ROUND_CLOSE_SECTION = (
    f"{ROUND_CLOSE_START}\n{ROUND_CLOSE_HEADING}\n\n"
    f"{ROUND_CLOSE_BODY}\n{ROUND_CLOSE_END}\n")

# The text between the two markers, used for exact drift comparison.
ROUND_CLOSE_BETWEEN = f"\n{ROUND_CLOSE_HEADING}\n\n{ROUND_CLOSE_BODY}\n"


def apply_round_close_section(text: str) -> str:
    """Return `text` with the CAT:ROUND-CLOSE section current.

    Two shapes:
      1. markers present — replace between START and END in place; every
         byte outside the markers is preserved;
      2. no markers — append the section at the end.
    """
    if ROUND_CLOSE_START in text:
        pat = re.compile(re.escape(ROUND_CLOSE_START) + r".*?" + re.escape(ROUND_CLOSE_END), re.S)
        return pat.sub(lambda _m: ROUND_CLOSE_SECTION.rstrip("\n"), text, count=1)
    return text.rstrip("\n") + "\n\n" + ROUND_CLOSE_SECTION


def ensure_round_close_section(project_root):
    """Make the host root AGENTS.md carry the current CAT:ROUND-CLOSE section.

    Returns one of: "created" (no AGENTS.md existed; the file now holds only
    this section — the installer records it, so uninstall removes the file),
    "appended", "refreshed", or "current". The host's own content is never
    rewritten; only the text between the CAT markers is CAT's."""
    agents_path = os.path.join(project_root, "AGENTS.md")
    if not os.path.exists(agents_path):
        with open(agents_path, "w", encoding="utf-8") as f:
            f.write(ROUND_CLOSE_SECTION)
        return "created"
    with open(agents_path, encoding="utf-8") as f:
        existing = f.read()
    marked = ROUND_CLOSE_START in existing
    updated = apply_round_close_section(existing)
    if updated == existing:
        return "current"
    with open(agents_path, "w", encoding="utf-8") as f:
        f.write(updated)
    return "refreshed" if marked else "appended"


def warn_if_ignored(project_root, pattern):
    """Warn if the host .gitignore hides the submodule path."""
    gi_path = os.path.join(project_root, ".gitignore")
    if not os.path.isfile(gi_path):
        return

    with open(gi_path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Match bare, rooted, and trailing-slash directory forms:
        # `cursor-agent-team`, `/cursor-agent-team`, `cursor-agent-team/`.
        # v2.6.0 (FR-WB-003, clean-room): the trailing-slash form silently
        # escaped detection on every host, hiding the state-layer warning.
        normalized = stripped.rstrip("/")
        if normalized == pattern or normalized == f"/{pattern}":
            colored_print(
                f"  Warning: .gitignore contains '{stripped}'. If this is a git submodule, "
                "commit the submodule gitlink and consider removing that ignore rule.",
                "yellow",
            )
            return


def print_git_tracking_note(paths):
    """Print files users commonly commit after submodule installation."""
    print("Git tracking note:")
    print("  If installed as a submodule, commit these files in your host project:")
    for path in paths:
        print(f"    {path}")


def get_project_root(script_path):
    """Derive project root from install script path (parent of parent)."""
    return str(Path(script_path).resolve().parent.parent)


def get_submodule_dir(script_path):
    """Derive submodule directory from install script path (parent)."""
    return str(Path(script_path).resolve().parent)


def check_environment(project_root, submodule_dir):
    """Check that .git and submodule directory exist. Returns (ok, message)."""
    if not os.path.isdir(os.path.join(project_root, ".git")):
        return False, "Not in a git repository."
    if not os.path.isdir(submodule_dir):
        return False, f"Submodule not found at {submodule_dir}."
    return True, "Environment check passed."


def ensure_ai_workspace(submodule_dir):
    """
    Generate ai_workspace from config if ai_workspace_config.json exists.
    Returns (True, None) on success, (False, error_message) on failure, (None, None) if skipped (no config).
    """
    config_path = os.path.join(submodule_dir, "ai_workspace_config.json")
    if not os.path.isfile(config_path):
        return None, None
    try:
        import generate_ai_workspace as gen_ws
        gen_ws.run(submodule_dir, config_path=config_path)
        return True, None
    except Exception as e:
        return False, str(e)
