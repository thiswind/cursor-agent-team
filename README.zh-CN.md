<p align="center">
  <img src="assets/logo-zh.png" alt="CAT" width="140">
</p>

<h1 align="center">CAT</h1>

<p align="center">
  <b>目标你来定，做法它来定。</b><br>
  给强模型配的一层工作纪律。六条习惯默认加载，每一本账都可以机器检查。
</p>

<p align="center">
  <img src="assets/banner-v3-zh.svg" alt="CAT 横幅" width="760">
</p>

<p align="center">
  &nbsp; <b>Trae CN</b> · <b>Cursor</b> · <b>Claude Code</b> · <b>WorkBuddy</b>&nbsp; | &nbsp; <a href="README.md">English</a> · <b>简体中文</b>
</p>

---

## 1 它是什么，不是什么

**CAT（Cursor Agent Team）是一层工作纪律。** 装进你的项目之后，在里面干活的智能体多了一套习惯：听清需求再动手，要紧的文档多读几遍，用到的外部事实先核实，拿不准的决定先辩论，要紧的文字改到不再改，说「做完了」之前先把整件事再查一遍，直到一轮查不出新东西。

它不是三样东西：

- **不是替模型干活的框架。** 它不替模型规划步骤，不替它选工具，不替它写代码。这些前沿模型自己会。
- **不是把每一步管死的流程。** 没有必须按顺序经过的检查点，没有「不过某关不得进入下一步」。每条习惯这次走不走，由模型自己判断。
- **不是能力增强。** 推理、写码、用工具、记上下文，模型带什么来，CAT 一分不加。

那它是干什么的？**强模型不缺能力，缺的是把一件事做对的纪律。** 一个能干的人也知道该「先读再改」，可忙起来还是会跳过这一步，模型也一样。CAT 装的就是这个：把「专业人员都懂、但干到一半会漏」的那几条，做成默认加载的习惯，再配一本查得动的账。

<p align="center">
  <img src="assets/headquarters-v3-zh.svg" alt="结构图，用指挥所的比喻画成三层：上层是下达意图的人，中层是六条习惯和各自的关口、账本、收敛线，下层是按需派出的子智能体" width="820">
</p>
<p align="center"><b>图 1</b>　CAT 的结构。这张图用军事比喻画：图里的「指挥员」是你，「司令部」是模型，「分队」是它派出的子智能体。</p>

---

## 2 一条授权线：为什么做归你，怎么做归它

给强模型下任务，交代清楚三件事就够了：**目的、终态、禁区**。路线不用你定。

```text
目的：  论文方法章读起来是一条论证，不是一张清单。
终态：  一份不用向合作者道歉就能发出去的 LaTeX 稿；符号与 preliminaries.md 一致，每条引用都有 PDF 原文。
禁区：  不碰 experiments 目录。
```

CAT 把这条线写进了规则：

- **你定「为什么做、做到什么程度」。** 目标、验收标准、不碰什么，由你给。
- **它定「怎么做」。** 路线、顺序、工具、怎么验证，由它选，也由它负责。
- **只在意图本身含糊时才问你。** 为「怎么做」的细节来回请示，不算尽责。

---

## 3 六条习惯：默认加载，判断归它，账可机检

六条习惯不是提示词里的口头承诺，每一条都有三个部件。后文反复用三个词：**关口**是动手前的一行判断，**账本**是过程留下的记录，**收敛**是「再做也不会有新东西」的那个停止点。

| 部件 | 作用 |
|---|---|
| **关口行** | 动手之前的一行判断：这条习惯这次值不值得走。`PASS` 就按规程走，`SKIP(理由)` 就跳过。 |
| **账本** | 走的时候留下的一本账：读了哪几个视角、每轮新增了什么、决定的理由链、被否决的备选。 |
| **收敛线** | 账本的最后一行：再走一轮也不会有新东西，所以停。 |

**`SKIP` 是常态。** 改一行代码、修一个明确的小问题，六条习惯一条也不必走，这是合格答案。只有猜错代价大、漏读一句就要返工、决定不可逆的时候，某一条才 `PASS`。为了显得认真而把六条都走一遍，是仪式，不是纪律。

它们共用的方法是：**换一个视角，就会看见上一遍看不见的东西；但任何一组视角都不完备，所以整组视角要重复几轮，每轮记下新增的东西，直到一轮下来不再有新增。** 读文档、做调研、做决定、写稿子、做审计，用的都是这个方法，只是视角不同。

「认真想过了」没法查。这样就能查：一本决策账写着关口行、两轮里每轮至少两个角色发言、一轮明示的空轮，最后一行是 `CONVERGED: R2`。`verify_mechanism.py` 查的就是这些形状，六条习惯的账各查各的。

<p align="center"><b>表 1</b>　六条习惯</p>

| 习惯 | 管什么 | 什么时候走 |
|---|---|---|
| **need** | 听出请求背后的需求 | 请求含糊到猜错就白干 |
| **read** | 要紧的文档读多遍 | 规格、合同、审过的稿子在指挥工作，漏一句就要返工 |
| **search** | 用之前先核实 | 计划依赖接口、版本、文献这类外部事实 |
| **think** | 决定之前先辩论 | 决定不可逆，或有争议 |
| **write** | 要紧的文字改到不再改 | 一段读者会评判的文字 |
| **verify** | 说完成之前再查一遍 | 准备说「做完了」的时候 |

<p align="center"><b>表 2</b>　账本里记什么，什么时候算完</p>

| 习惯 | 账本里记什么 | 什么时候算完 |
|---|---|---|
| need | 你的原话、请求里的信号、几个候选的图景、问题与默认答案 | 图景与问题收敛，写成一份需求书 |
| read | 这一遍从哪个视角读、读到了什么上一遍没读到的东西 | 一轮读下来没有新增 |
| search | 关键词视角、来源、交叉核实的结果 | 换关键词、换来源都不再出现新结果 |
| think | 提案人、质询人、证据官、裁判各自的发言；被否决的备选 | 一轮辩论没有新的论点 |
| write | 每一稿、每一处改动的理由 | 一轮修改的增量为零 |
| verify | 每一轮、每个镜头查了什么、查出了什么、怎么修的 | 最后一次修复之后，跑出一个没有任何新发现的完整轮次 |

---

## 4 墙上的规程：你要看，它就念出来

第 3 节把「走不走」交给模型判断。这有一个代价。墙上的规程就是为它而来的。

判断归模型，也包括**提不提这一条**。绝大多数时候这是对的，总不能每说一句话都报一遍六道关口。但它有个洞：**懂规程的人，干到一半还是会漏掉一条。** 而一条从没被提起的关口，和一条被掂量过之后跳过的关口，从外面看一模一样。

这个办法不是把模型的手绑起来，是把规程贴回墙上：

- 平时六条习惯归它自己判断，不提也行。
- 你说一句「**走完整关口**」或「**必须走路由**」，它就要在调用任何工具之前，在回复的第一段写满六行——从 `NEED-GATE` 到 `VERIFY-GATE`，一条习惯一行——每一行是 `PASS` 或者 `SKIP(理由)`。理由要指向你这一次的请求，「任务简单」不算理由。
- 六行全是 `SKIP`，是合格答案。被禁止的是某一条没被提起。

没有检查点，没有强制流程，平时不多占一个字。你要看的时候，说上面任意一句，它念出来。

---

## 5 你怎么检查它：读账，不用重走

你不用把它走过的路重走一遍。读它留下的账就够了。**漂移**指它偏离了自己声明的做法却没有说明；看三样，都是为了把漂移找出来：

1. **关口行。** 每本账的第一行。`SKIP(理由)` 是一个你可以不同意的决定。该有的账没有、关口行缺失，是一次漂移。
2. **收敛线和放行报告。** `CONVERGED: R<n>` 说明它停在第几轮，理由是再走一轮没有新东西。放行报告写明放的是什么、附带什么条件、还剩什么风险。
3. **偏离记录。** 它偏离自己说过的路线，比如重排了阶段、换了验证方式、缩小了范围，就写一行 `DEVIATION`，注明这个变化服务于你意图里的哪一条。读得懂的偏离是主动性，读不懂的是漂移。

派出去的活另有一条：子智能体回执里的 `verification` 是**声称**，不是证据。合并之前，派活的那个模型自己把关键检查重跑一遍。同一类失败连续两次，任务收回来，没有第三次盲派。

---

## 6 派活与状态：子智能体、面具、文档树

小任务模型自己做。大任务它派出子智能体，派的时候给三样东西，缺一样回执就会走样：

- **面具。** 一份人格文件、一份规则文件、一份产出契约。现成的有六个：`discuss`（讨论）、`crew`（执行）、`writer`（写作）、`prompt_engineer`（造角色）、`spec_translator`（计划转规格）、`workflow`（并行执行）。需要现成的六个之外的角色，它可以自己造一个再派。
- **最小够用的输入。** 文件路径加几句话，不转发整段对话。子智能体从零开始，这是有意的：上下文隔开，互不干扰。
- **一份结构化的回执。** 恰好四个字段：`summary`、`files_changed`、`verification`、`leftovers`。自由格式的回执没法合并，也没法审。

任务含糊而子智能体又没法向你提问时，它把问题写成一组，不超过五个，每个带一个默认答案，然后先把确定的部分做完。

必须活过这次会话的东西，都落在磁盘上的 `ai_workspace/` 里：话题树、计划、笔记、草稿。这是模型和子智能体共用的同一份状态，谁要接手都读它，不靠谁的记忆。并行派活时，任何两个子智能体不拥有同一个文件的写权限；话题树只有派活的那个模型能写。话题树、计划勾选和笔记追加走同一个脚本 `cat_write.py`：一把锁，先写临时文件再替换，每次写入记一行日志；话题树换版之前还要先过校验器。

彼此独立的会话也可以并行：每个会话一个 git 工作树、一份自己的分叉话题文件，靠随合并流动的共享留言板协调（`cat_parallel.py start`）。这是可选项：只用一个会话时照旧在主检出里工作，什么都没变。规则见 `AGENTS-GUIDE.md` §6。后续会话没法从代码、文档和 git 历史里读出来的东西，记在 `ai_workspace/memory/`，一条记忆一个文件（`_scripts/cat_memory.py`）；规则见 `AGENTS-GUIDE.md` §7。

新会话可运行 `python3 cursor-agent-team/_scripts/cat_context.py`，按[项目接力](docs/PROJECT-CONTEXT.md)中的办法回查进度、风险和下一步。摘要随读随建，不用另填表。换模型、换宿主或并行派活时，可在日常笔记里留下[使用证据](docs/FIELD-EVIDENCE.md)。

在 Trae CN、Cursor 和 Claude Code 三个宿主上，每个面具也是一条斜杠命令，想直接用哪个就敲哪个：`/crew`、`/discuss`、`/writer`、`/prompt_engineer`、`/spec_translator`、`/workflow`。在 WorkBuddy 上，同样的面具是 skill，直接以 `/cursor-agent-team-<面具名>` 调用。

---

## 7 安装

需要 Git 和 Python 3.10 或更新版本，四个宿主任选。**受支持的宿主是 Trae CN 和 Claude Code**；Cursor 与 WorkBuddy 的适配代码留在树里，属于实验性、暂不支持。安装器只用 Python 标准库。写入网关和接力依赖 `fcntl`，请用 macOS、Linux 或 WSL。选择带 `vendor_cat.py` 的发行标签，整段一起运行，任何一步失败都停止。

```bash
# 宿主仓根目录，先设置发行标签，例如 v4.0.0 发布后用 CAT_TAG=v4.0.0。CAT_IDE 可选 trae_cn、claude_code、cursor、workbuddy。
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

或者直接告诉你的模型：

```text
按部署指南解析发行标签、核对检出的提交号，导入到项目的 cursor-agent-team/ 普通目录。
仅在导入成功后运行我这个平台的安装器，再读 cursor-agent-team/AGENTS-GUIDE.md。任一步失败就停下。
```

各平台装进来的东西：

| 宿主 | 落在哪里 |
|---|---|
| Trae CN | `.trae/skills/`、`.trae/rules/`、`.trae/commands/`，以及宿主根目录 `AGENTS.md` 里的一段路由规则 |
| Cursor | `.cursor/commands/`、`.cursor/rules/` |
| Claude Code | `.claude/skills/`、`.claude/commands/`、`.claude/rules/` |
| WorkBuddy | `.workbuddy/skills/`（19 个 skill：主路由 + 六面具 + 六习惯 + 操作 skill），每个都带 `agent_created: true` 和 WorkBuddy 路由提示 |

每个安装器也把收尾规则本身装进宿主：Trae CN 与 WorkBuddy 把托管的 `CAT:ROUND-CLOSE` 小节写进宿主根 `AGENTS.md`。Cursor 与 Claude Code 把同一段文本装成 `round-close` 规则文件。收尾纪律因此作为产品规则交付，不是指南里的散文。

每个安装器只重写自己平台的那一层，并以 `AGENTS.md` 或规则文件的形式给模型一份常驻的入口说明。WorkBuddy 没有 `alwaysApply` 规则目录，也没有独立的命令文件——路由靠每个 skill 的 `description`，`/<skill 名>` 直接调用。WorkBuddy 的认知产物落在 `cursor-agent-team/ai_workspace/` 及其话题树，**绝不**写进 `.workbuddy/memory/`，这样读同一会话的其他宿主智能体不会丢信息。

`_workbuddy/skills/` 下的 WorkBuddy 技能由 host-agnostic 的 `_skills/` 生成，已随仓库发布。若你从源码检出且这些产物缺失，装 WorkBuddy 前先跑一次 `python3 cursor-agent-team/_scripts/build_workbuddy.py`（用 `--check` 做漂移检查）。

普通目录由宿主仓保存产品、`.cat-revision` 和经审阅的项目记忆。提交前核对可见范围。子模块仍可选，状态须在子仓私有分支另存，不能用并行工作树。

**从 3.x 升级**时，写树命令须先读稿并传 `--base`，收尾写树须传 `--tree-base`。无 `.cat-revision` 的旧普通目录先核实旧产品提交，再用 `--previous`。备份状态和定制后，按[部署指南](docs/DEPLOYMENT.md)导入新发行提交，再重跑所用的各平台安装器。保留已有工作区。安装层有无法由旧摘要确认的差异时，先保留定制并人工协调。中断后用同一提交重试。

**体检**：`python3 cursor-agent-team/_scripts/cat_doctor.py`。它查六件事：部署形态、版本、忽略规则、布局是否自洽、各平台安装层是否与产品树一致、宿主根 `AGENTS.md` 的收尾规则托管小节是否与产品文本一致。升级完跑一次，它点名还落后的层。

卸载：`python3 cursor-agent-team/uninstall.py --platform trae_cn`（或 `cursor`、`claude_code`、`workbuddy`）。只动安装登记在册的文件。

更多部署形态与跟踪策略见 [DEPLOYMENT.md](docs/DEPLOYMENT.md)。

---

## 8 改这个仓库

命令与规则文件是生成物，源头在 `commands.yaml`，不要手改生成出来的文件。下面两条维护命令在产品目录里运行：

```bash
cd cursor-agent-team
python3 _scripts/build_commands.py          # 重新生成
python3 _scripts/build_commands.py --check  # 核对生成物与源文件是否一致
```

维护脚本要 `PyYAML`，测试套要 `pytest`，都列在 [requirements.txt](requirements.txt)。只是使用 CAT 不需要装它们。装的时候放进虚拟环境：有的 Python 安装由操作系统或安装它的工具管理（PEP 668），直接 `pip install` 会被拒绝。下面两条在产品目录的根目录执行，也就是上一段 `cd` 进去的那个目录；如果上一段的窗口还开着，直接跑即可：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

之后的维护命令和测试套都用 `.venv/bin/python` 运行。Windows 上这个路径是 `.venv\Scripts\python`。

当前版本见 [VERSION](VERSION)，逐版改动记录见 [CHANGELOG.md](CHANGELOG.md)。项目的方向说明见 [DIRECTION.md](DIRECTION.md)。
