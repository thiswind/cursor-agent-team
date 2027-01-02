# DEPLOYMENT.md：CAT 部署指南

本文写给要把 CAT 装进某个项目的人或智能体。它讲八件事：部署形态、获取并钉在发行版、状态层入库、安装、体检、升级、卸载、并行会话。智能体开工后该守的纪律写在 `AGENTS-GUIDE.md` 里，本文不讲。

## 两种部署形态

CAT 装进宿主仓有两种形态。体检能认出这两种，其他情况见下文。

| 形态 | 长什么样 | 要留意 |
|---|---|---|
| 普通目录（默认） | `cursor-agent-team/` 是宿主仓里一个正常的被跟踪目录，里面没有嵌套的 `.git` | 最简单也最稳妥；状态文件直接提交到宿主仓 |
| 子模块 | `cursor-agent-team/` 里有嵌套的 `.git`，它可以是一个文件，也可以是一个目录；宿主索引里对应一项 gitlink，模式 160000，钉在上游某个 tag 上 | `ai_workspace/` 在子模块内；git 不允许往子模块路径添加文件，宿主仓存不下状态层 |

想知道自己是哪一种形态，跑体检：`python3 cursor-agent-team/_scripts/cat_doctor.py`，看输出里 `form` 那一行。宿主里没有 `cursor-agent-team/` 目录时，体检报 `form=absent`，同样算严重项。两种形态都不是的目录，体检报 `form=unknown`，同一行写明具体哪里不一致。这种目录算严重项，体检的退出码是 1。有三种情况会报 unknown：有嵌套的 `.git` 目录，宿主索引里却没有 gitlink；有 gitlink，目录里却没有嵌套 `.git`；`.gitmodules` 里有条目，gitlink 和嵌套 `.git` 却都没有。第二种是子模块已登记但没有检出，按提示跑 `git submodule update`，然后重跑一次体检。

## 获取并钉在发行版

默认把发行提交的文件导入宿主仓的普通目录。在宿主仓根目录运行下面几行。先选定带 `vendor_cat.py` 的发行标签，例如在 v4.0.0 发布后设置 `CAT_TAG=v4.0.0`，确认标签对应的完整提交号。产品克隆放在宿主外，后续升级继续使用。只从干净的产品仓取版本。使用 POSIX 环境（macOS、Linux 或 Windows 上的 WSL），写入网关和接力脚本依赖 Python 的 `fcntl`。设置 `CAT_IDE` 选择平台，默认 `trae_cn`。整段一起运行，任一步失败都停止，不单独续跑安装器。

```bash
(
  set -eu
  git clone https://github.com/thiswind/cursor-agent-team.git ../cat-product
  CAT_SHA=$(git -C ../cat-product rev-parse --verify "refs/tags/${CAT_TAG:?}^{commit}")
  git -C ../cat-product checkout --detach "$CAT_SHA"
  HEAD_SHA=$(git -C ../cat-product rev-parse --verify HEAD)
  [ "$HEAD_SHA" = "$CAT_SHA" ]
  python3 ../cat-product/_scripts/vendor_cat.py "$CAT_SHA"
  python3 cursor-agent-team/install.py --ide "${CAT_IDE:-trae_cn}"
)
```

首次导入先写同级临时目录，写完来源记录才改名。中断后检查宿主内的 `.cat-import-*` 残留，别把它们提交。目标不存在时用原产品克隆重跑下方升级命令。已有未知目录会被拒绝。脚本只取指定提交里的工作区种子和灵感卡脚本，不导入其他项目的历史。产品文件写入 `cursor-agent-team/`，来源记录在 `.cat-revision`。没有嵌套仓。安装后逐项检查产品、来源记录、需要共享的状态和平台安装层，提交到宿主仓。没有任何自动暂存。主项目自己的标签不决定 CAT 版本。

可选子模块用 `git submodule add https://github.com/thiswind/cursor-agent-team.git cursor-agent-team`，随后在子仓按同一方式解析标签到提交、检出并核对 HEAD。任何一步失败都停止，不运行安装器或提交子模块指针。宿主仅提交 `.gitmodules`、对应发行提交的 gitlink 和宿主安装层。子仓要存状态，先在其中 `git switch -c cat-local-state`。私有提交另行备份，别将其指针随手提交到宿主。切换或重新初始化子模块可能看不见私有分支上的数据。并行会话只支持普通目录。

## 状态层入库

`ai_workspace/` 是智能体的记忆，默认入库。它的内容会随仓库走到拿到这个仓库的人手里。普通目录形态下，把宿主镜像到公开远端之前，先把这一点想清楚。

具体到每一区，只有下表标「不入」的例外。

| 区 | 入库 | 说明 |
|---|---|---|
| 话题树、`plans/**`、工作区的 `README.md` | 入 | 跨会话的记忆，CAT 的用处所在 |
| `notes/`、`scratchpad/**`（习惯账本、草稿、会话笔记） | 入 | 智能体记忆；账本是 `_scripts/verify_mechanism.py` 读的东西 |
| `crew/sessions/**`、`prompt_engineer/sessions/**`、`spec_translator/sessions/**` | 入 | 各组会话记录 |
| `memory/`、`branches/**`、`board/**` | 入 | 每条记忆一个文件；并行会话的分叉记忆和共享留言板 |
| `temp/`、`scratchpad/temp/`、`branches/*/scratchpad/temp/`、`temp/memory-index/` | 不入 | 运行期产物：写入口的锁、写日志、响应暂存文件、留言板的已读游标、记忆索引 |
| `sessions/`，以及任意层级下的 `.pytest_cache/`、`__pycache__/`、`*.bak`、`*.log` | 不入 | 旧布局留下的顶层会话草稿、缓存、备份和日志 |
| `inspiration_capital/cards/**` | 不入 | 用户内容，不是智能体记忆 |

上表所述是产品默认策略，实际能否跟踪还要看宿主和 Git 的有效规则。要改哪一区入库，可修改产品自带的嵌套 `.gitignore`。七个记忆区在这里各有一行注释：`notes/`、`scratchpad/`、分叉下的 `notes/` 和 `scratchpad/`、三组会话记录。去掉注释号，这一区就不再入库，也不再能 `git add`。别的区要改回不入库，得自己在这个文件里加一行。宿主根目录的 `.gitignore` 覆盖不了它。已经提交过的文件不会因此离开仓库，要再跑一次 `git rm --cached -r <区>`。

没有任何脚本会把整个 `ai_workspace/` 扫进一次提交。不需要会话逐个点名的提交只有两处。收尾一步把它这一轮写入的话题树及归档、笔记、新快照和用 `--memory ID` 点名且与写入记录吻合的记忆交给 `_scripts/commit_workspace.py` 提交。`_scripts/cat_parallel.py` 在开分叉时提交登记表和分叉的话题文件，关闭分叉时再提交一次登记表，并把分叉写在共用位置的记忆文件搬进分叉目录，连搬动一起提交，每次只提交点名的路径。其余的记忆由会话随工作一起提交，用 `_scripts/commit_workspace.py` 带明确的路径，路径必须是文件，目录会被拒绝；先确认整份文件都属于本轮。工具用独立索引核对内容和最终提交，保留其他路径的暂存。目标本身已有暂存会拒绝。子模块自动定位到子仓，路径相对子仓根填写。分离头指针时先切到私有本地分支，或用 `closing_protocol.py --no-commit` 配合记忆闸门仅落盘。子仓提交不会更新宿主指针，也不会推送。

安装器与体检向实际所属仓查询索引、未跟踪文件及有效忽略规则。索引有种子文件不代表新笔记可入库。被忽略的状态会点名提示，选定文件用 `git check-ignore -v -- <路径>` 查明原因。保密区不要强行入库。不能提交时收尾会停止，显式 `--no-commit` 只保存在磁盘。旧版未改过的六份嵌套忽略规则仍由安装器识别并升级。自定义规则保留，子模块沿用发行版。

## 安装器写入的收尾规则

每轮收尾落盘是产品规则，不是只在指南里写的建议。四个安装器把同一份规则文本写进宿主的常驻通道，宿主分两路。Trae CN 和 WorkBuddy 写宿主根 `AGENTS.md` 的 `CAT:ROUND-CLOSE` 托管小节。小节夹在一对注释标记之间，由安装器管理，标记之间不手改。这一小节挨着路由托管小节，独立于它。

Cursor 和 Claude Code 没有宿主根 `AGENTS.md` 的写入器，同一份文本经 `python3 cursor-agent-team/_scripts/convert_rules_trae_cn.py` 渲染成规则目录的 round-close 文件。`_cursor/rules/round-close.mdc` 设 alwaysApply，`_claude/rules/round-close.md` 是普通 markdown。

规则文本的唯一措辞源是 `_scripts/_install_utils.py` 的 `ROUND_CLOSE_BODY`。`cat_doctor.py` 自带一份逐字副本，用于体检比对，测试保证两份一致。文本讲两件事。满足五类触发时机之一就做一轮收尾：完成一轮实质性工作（方案或决定敲定、一节改完、一轮审阅改完）；换章节、换话题或开始下一阶段之前；每天收工之前；用户说「先停一下」的时候；上下文明细快满、即将被压缩之前。然后按收尾四步落盘，四步是话题树、状态笔记、计划、git，细节以托管文本为准，本节不重复。

完整收尾协议在 `AGENTS-GUIDE.md` 第 4 节，托管文本末句也是这样指向的，协议可用 `python3 cursor-agent-team/_scripts/closing_protocol.py` 一次跑完。`cat_doctor.py` 的 roundclose 检查把宿主根 `AGENTS.md` 的托管小节与产品文本逐字比对，缺了或不一致都算严重项。收尾规则走规则目录的宿主上，这一项不适用。

## 安装器与落点

四个宿主各有一个安装器，装的东西和落点如下。

| 宿主 | 运行哪个 | 装什么 | 落在哪里 |
|---|---|---|---|
| Trae CN | `python3 cursor-agent-team/install.py`（默认），或 `python3 cursor-agent-team/install_trae_cn.py` | 19 个技能、7 份规则、6 个命令；另在根目录 `AGENTS.md` 写入路由段与收尾规则托管小节 | `.trae/skills/`、`.trae/rules/`、`.trae/commands/`、`AGENTS.md` |
| Claude Code | `python3 cursor-agent-team/install_claude_code.py`，或 `python3 cursor-agent-team/install.py --ide claude_code` | 15 个技能、4 份规则、6 个命令 | `.claude/skills/`、`.claude/rules/`、`.claude/commands/`；不动 `AGENTS.md` |
| Cursor | `python3 cursor-agent-team/install.py --ide cursor` | 6 个命令、16 份规则 | `.cursor/commands/`、`.cursor/rules/` |
| WorkBuddy | `python3 cursor-agent-team/install.py --ide workbuddy`，或 `python3 cursor-agent-team/install_workbuddy.py` | 19 个技能，取自生成好的 `_workbuddy/skills/` | `.workbuddy/skills/`；没有规则目录，也没有命令文件 |

正式支持的宿主是 Trae CN 和 Claude Code。Cursor 和 WorkBuddy 的适配代码留在仓库里，属于实验性，暂不支持。

## 安装器的共同性质

安装成功只说明平台层已复制。若状态层报 critical，按提示检查持久化条件，首次导入要先审阅并提交宿主文件。每个安装器只更新自己的平台，已有工作区文件只补缺。

安装前统一预检命令、规则和技能。与新源相同的副本可直接登记。内容不同，须有该平台 CAT 记录中的路径和匹配当前文件的旧摘要才可替换。只有路径、缺摘要或本地改过时，先备份并人工合并，确认可以采用产品版本后再重试。设置 `CAT_PRESERVE_UNRECORDED=1` 可保留未登记且不同的技能文件，安装器会点名跳过，不认领这些文件。保留的定制需要另行核对。

安装期间暂停其他写入。副本、宿主根 `AGENTS.md` 和安装记录分别在同目录原子替换。已有 `AGENTS.md` 只刷新 CAT 小节。记录最后写入，整层不会一起回滚。中断后先核对差异，再从相同产品提交重跑该平台安装器。

安装器收尾时会列出宿主上还落后的其他层，并给出更新命令，安装记录里读不出可认版本的那一层也在名单里。状态层那一步见「状态层入库」一节末段，这里不重复。`_skills/` 是静态分发的，认技能的宿主可以直接注册，安装器留给只认命令文件的宿主。

## 体检

体检回答的问题是：CAT 在这里装得对不对？命令是 `python3 cursor-agent-team/_scripts/cat_doctor.py`，默认查它所在的宿主；加 `--root` 查另一个宿主，加 `--fleet` 一次查多个，加 `--json` 得到机器可读的输出。它做六项检查。`form` 看这是两种形态里的哪一种。`version` 看 VERSION 文件和最近的 tag 是否一致，工作树是否干净。`ignore` 看状态层是否真的入库，用的是哪套政策。`layout` 看嵌套的 `.git`、宿主索引里的 gitlink 和 `.gitmodules` 的条目三者是否一致。`install` 看装好的那一层是否还是产品树现在带的那一份，没有安装记录的宿主上这一项不适用，输出写 n/a。`roundclose` 看宿主根 `AGENTS.md` 的收尾规则托管小节是否与产品文本逐字一致，缺了或不一致都算严重项；收尾规则走规则目录的宿主上，这一项不适用，输出写明 not applicable，状态 ok。有严重项时退出码是 1，要当成阻塞处理。输出里有三处只是信息，不是检查：`ignore` 行末尾尚未入库的笔记和草稿数量、`parallel` 一行、`memory` 一行。

体检之后跑一遍冒烟测试：`python3 cursor-agent-team/_scripts/cat_smoke.py`。两个脚本回答的问题不同。冒烟测试问的是写入口、收尾流程和子智能体返回核验器在这个版本上还能不能用。它在一个一次性的工作区里跑一组固定任务，不调用模型。升级之后两个都跑。`ignore` 行带 `[WARN]`，只在嵌套的 `.gitignore` 还是一份没人动过、仍在排除记忆的旧文件时出现。`parallel` 一行说明当前检出是不是并行模式的分叉工作树；在主检出里，它列出打开着几个分叉工作树；在别的链接工作树里，它说明这里不是 CAT 的分叉工作树。

## 升级

**从 3.x 升到 4.0**。先清点旧脚本和未合回的分叉。话题写入必须先用 `topic-read` 取得新稿和基线，再给写入命令传 `--base`，或给收尾的 `--tree-file` 配 `--tree-base`。旧稿不能直接重交。自动提交需要支持 `git hook run --ignore-missing` 的 Git。先备份已有工作区、配置、忽略规则、安装层定制和子模块私有提交，保留旧笔记原位。不要跨版本混用写入器和安装层。

升级分两步，顺序不能反。先更新产品树，再对宿主用的每一层各跑一次安装器。安装器只做第二步：它从产品树里读文件，复制到宿主上自己平台的那一层，再写安装记录。它不会更新产品树自身的版本，只在里面做两件事：补上 `ai_workspace/` 里缺的文件，以及处理嵌套的 `.gitignore`，后者见「状态层入库」一节末段。只跑一个安装器时，宿主上其他平台的技能、规则和命令还停在旧版本，有人报告过 `.cursor/` 那一层停在旧版的情况。

1. 子模块形态：在 `cursor-agent-team/` 里先 `git fetch --tags`，用 `git log --oneline HEAD..<目标 tag>` 列出当前提交到目标 tag 之间的提交，再用 `git show <目标 tag>:CHANGELOG.md` 读目标发行版的变更记录，看它改了什么。普通目录形态：比对当前的 `VERSION` 文件和目标发行版的 `VERSION` 文件，读目标发行版的 `CHANGELOG.md`（上游仓库里看），看它改了什么。
2. 动手之前跑一次体检：`python3 cursor-agent-team/_scripts/cat_doctor.py`，确认形态完好。
3. 暂停并发写入，按形态更新产品树。**子模块**先在私有分支保存并备份状态，再检出目标标签对应的提交并核对 HEAD。宿主固定发行指针。另开私有分支合入旧状态，逐项解决种子冲突，勿把私有提交推给上游。子模块跳过下方普通目录命令，不支持并行会话。

   **普通目录**在宿主根执行下方整段。沿用宿主外的干净产品克隆 `../cat-product`。若还没有，先按上文的 `git clone` 命令单独克隆，成功后再继续。设置 `CAT_TAG` 和所用平台 `CAT_IDE`。已有工作区、配置和嵌套忽略文件只补缺。升级逐文件替换，来源记录最后更新。中断后检查差异，用相同目标提交重试。

   **无来源记录的旧机队**逐台核实旧版。依据宿主部署记录、旧快照和实际产品文件确认来源，不能只凭 `VERSION` 猜。若确认某台从官方 v3.1.0 原样导入，可在下方子 shell 内取消 `OLD_SHA` 示例行的注释。其他机器换成各自核实的旧产品完整提交号。两版对象都须在外部产品克隆中可读。来源不明、旧对象缺失或发现定制冲突就停下人工核对，不要伪造 `.cat-revision` 或整目录覆盖。

   ```bash
   (
     set -eu
     git -C ../cat-product fetch --tags
     CAT_SHA=$(git -C ../cat-product rev-parse --verify "refs/tags/${CAT_TAG:?}^{commit}")
     git -C ../cat-product checkout --detach "$CAT_SHA"
     HEAD_SHA=$(git -C ../cat-product rev-parse --verify HEAD)
     [ "$HEAD_SHA" = "$CAT_SHA" ]
     if [ -d cursor-agent-team ] && [ ! -e cursor-agent-team/.cat-revision ]; then
       OLD_SHA=
       # OLD_SHA=568d6777d60336ee96d1e224f93fd44d091c13b4
       python3 ../cat-product/_scripts/vendor_cat.py "$CAT_SHA" --previous "${OLD_SHA:?请先核实旧产品提交}"
     else
       python3 ../cat-product/_scripts/vendor_cat.py "$CAT_SHA"
     fi
     python3 cursor-agent-team/install.py --ide "${CAT_IDE:-trae_cn}"
   )
   ```

4. 普通目录命令已安装一个平台。只有整段成功后才继续安装其他平台。子模块完成上一步后按「安装器与落点」逐层安装。任一安装失败都先解决问题。逐项复核产品、来源记录或子模块指针、安装层及其记录，分别提交应共享的内容。
5. 读安装器的状态层说明，决定哪些尚未入库的记忆要提交，用 `_scripts/commit_workspace.py` 带明确的文件路径提交它们。嵌套的 `.gitignore` 带本地改动时，按项目共享策略复核有效忽略规则。子模块形态下，这些提交做在 `cursor-agent-team/` 自己的仓库里：在私有本地分支上按子仓相对路径提交。
6. 再跑一次体检，再跑一遍 `python3 cursor-agent-team/_scripts/cat_smoke.py`。
7. 用 `python3 cursor-agent-team/_scripts/cat_write.py topic-read FILE` 取得新稿，保留返回的 `base`。追加一轮升级记录后用 `python3 cursor-agent-team/_scripts/cat_write.py topic-round FILE --base BASE` 落盘，冲突就重读新稿再追加。提交树及新归档。子模块形态下同样提交在 `cursor-agent-team/` 里。

从更早的发行版升上来之后，宿主会碰到三件以前没有的事。一是盘上原有的笔记和草稿从被忽略变成可以入库，怎么处理见「状态层入库」一节末段。二是收尾多了一道记忆闸门。收尾一开始先看 `--memory` 和 `--memory-skipped` 这两个选项给了没有；都没给时，收尾不会开始，什么都不会写。会话必须选一个。三是主检出里可能开着分叉工作树，它们放在主检出的目录里面。带两个 f 的 `git clean -ffdx` 会把它们连同里面的东西一起删掉，带一个 f 的 `git clean -fdx` 会跳过它们；要跑前者，先等这些分叉都关闭。

## 卸载

`python3 cursor-agent-team/uninstall.py` 删除一层里安装记录在册的文件，以及这份安装记录。没登记在册的文件它不碰，只把因此空掉的目录一并删掉。只装了一个平台时，它自动认出是哪一层。装了几个平台时，不带 `--platform` 运行会报错并列出它们，要用 `--platform` 指定一层。它默认先问一次确认，加 `--yes` 跳过确认。

卸载以后，下面这些留着。不带 `--remove-submodule` 时，卸载器从不碰 `ai_workspace/`，状态层原样保留。Trae CN 的安装器写进宿主根目录 `AGENTS.md` 的那段路由规则分两种情况：宿主原先就有这个文件时，安装器只在末尾追加那一段，卸载器不处理它，要删得自己动手；宿主原先没有这个文件时，安装器新建的整个文件登记在册，会随卸载一起删掉。产品树 `cursor-agent-team/` 本身留着。它是子模块时默认也保留；加 `--remove-submodule` 会把整个 `cursor-agent-team/` 目录连同里面的 `ai_workspace/` 一起删掉，状态层要留的话先拷出来。移除之后在宿主仓提交一次。

## 并行会话

并行会话是一种可选的工作方式，只用一个会话时什么都不变。它只在普通目录形态下可用，还要 git 2.20 或更高，版本更老时 `start` 会拒绝。`python3 cursor-agent-team/_scripts/cat_parallel.py start` 在子模块形态下直接拒绝，说明这种形态不支持并行，要把 `cursor-agent-team/` 改成普通跟踪目录后再用。要用的时候，主检出的会话给每个并行会话开一个 git 工作树，位置在主检出的 `.cat/worktrees/<分叉号>-<名字>/` 里，各自在一个自己的分支上。几个会话或进程同时写文件时怎么不打架，那套写入口的规则在 `AGENTS-GUIDE.md`，本文不讲；并行会话自己怎么做事，见 `cursor-agent-team-parallel` 技能。

`python3 cursor-agent-team/_scripts/cat_parallel.py` 的这几个子命令操作的是你运行它时所站的那个检出，先切进去再跑。

| 命令 | 做什么 | 什么时候跑 |
|---|---|---|
| `start --name <名字>` | 分下一个分叉号，主线算 P1。写登记表 `ai_workspace/branches/INDEX.md` 和分叉的第一份 `topic.md`，在基线上提交。建分支 `cat/<分叉号>-<名字>` 和它的工作树，把 `/.cat/` 加进本克隆的 `.git/info/exclude`。复制宿主没跟踪的安装层，以及 `ai_workspace/parallel/include.txt` 里列的路径。仓库里别的都不改：不设 `extensions.worktreeConfig`，不开稀疏检出，不给工作树另建 exclude 文件，不建链接 | 在主检出里，要分出一个并行会话时 |
| `status` | 列出每个分叉领先、落后、未提交、未读各是多少，并打印新留言 | 随时 |
| `merge [--reviewed SHA]` | 两端干净才继续。指定已审完整提交号时要求分叉已同步且提交未变。普通模式会先在分叉整合基线。校验候选树后，按仓加锁依次快进 | 分叉完成验证和评审后 |
| `handoff [Pn ...]` | 从当前基分支同一提交读取登记表和小结，含已关闭项。指定编号须全部登记在当前基分支，省略时只列该分支的项 | 主检出切回登记的基分支后汇总或接力 |
| `sync` | 把基线合进分叉，冲突就停，然后打印新留言 | 在分叉里，开始下一步之前 |
| `board post`、`board reply`、`board unread` | 发留言、回留言、看没读的留言。都经过写入口。留言要等本分叉 `merge`、对方 `sync` 之后才到 | 分叉之间要说话、要看别人的留言时 |
| `adopt` | 把写在共用位置的新文件挪进分叉目录；已提交的那类连搬动一起由脚本提交，没提交的自己提交 | 往共用路径写了文件之后；`merge`、`sync`、`status` 也会顺带做 |
| `close` | 列出工作树里既没提交也没合并的东西。有这种文件、有未合并的提交或没写 `summary.md` 时拒绝，`--force` 是唯一的越过方式，它会丢弃这些文件，未合并的提交留在分支上。通过后在登记表里标为关闭并提交，删除工作树；没有未合并内容时连分支一起删。分叉目录留在历史里。`--keep` 只在登记表里标为关闭，工作树和分支都留着 | 在分叉里，分叉收尾时 |

分叉可增删改名分工内的宿主业务文件。交接前约定共享接口、配置、依赖锁和生成物归谁维护。提交前同步基线，重建已跟踪的生成物并连同源文件验证、评审。若已审提交或基线变化，重新同步复审。本地构建输出不随合并传递。

分叉不能改 CAT 程序、安装层、根规则、主话题、登记表、共享计划和其他分叉。CAT 目录内只收本分叉文件、署本人编号的新留言和合规结构化记忆。旧留言不得改删，记忆不得删移。快进前检查 Git 净差，改名查两端。升级前先处理旧分叉中的越界改动，升级后重跑所用安装器。操作步骤和完整路径清单见 `AGENTS-GUIDE.md` 第 6 节。

分叉的笔记和草稿按路径放在 `ai_workspace/branches/<分叉号>/`。工作树里共用的 `notes/` 和 `scratchpad/` 是主线的文件，只读。未提交的新文件仅在源和目标均不在 HEAD 和索引中、目标未占用时搬动，搬后自行提交。暂存删除后留在盘上的原件不动。分叉已提交的新增文件没有后续改动时，脚本会搬动并单独提交。分叉改了主线原有的文件时，`merge` 拒绝。记忆双重取代的处理见 `AGENTS-GUIDE.md` 7.7。宿主若带别的子模块，`start` 会警告它们在新工作树里是空的。

并行会话有四条限制。留言不是即时到的，要等两边都动过手才到，见上表 `board` 一行。`merge` 和 `sync` 遇到冲突就停下，基线不动，冲突留在分叉的工作树里，由会话自己解决，脚本不替它合。分叉的工作树只在干净时才移除，怎么判断、怎么越过见上表 `close` 一行。分叉工作树在主检出的目录里面。在主检出里跑 `git clean -ffdx` 会把它们连同里面的东西一起删掉，跑 `git clean -fdx` 则会跳过它们。
