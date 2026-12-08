<p align="center">
  <img src="assets/logo-zh.png" alt="CAT" width="140">
</p>

<h1 align="center">CAT</h1>

<p align="center">
  <b>战役意图你来定，司令部来落实。</b><br>
  一层给强模型配的工作纪律。六个习惯默认加载，本本账都可机检。
</p>

<p align="center">
  <img src="assets/banner-v3-zh.svg" alt="CAT，俯视的一张战役地图：一个目标点，几层参谋标图，各分队沿通道展开" width="760">
</p>

<p align="center">
  &nbsp; <b>Trae CN</b> · <b>Cursor</b> · <b>Claude Code</b>&nbsp; | &nbsp; <a href="README.md">English</a> · <b>简体中文</b>
</p>

---

## 1 指挥员与司令部

看一个智能体框架，先看它是什么组织。

多数框架是会议室。一个模型轮着戴几顶面具，人坐主位，选面具、定议程、一步步下达战术指令。CAT 起初也是这样。现在改成了司令部。

司令部里，你是指挥员，下达战役意图，不定打法。模型是司令部，拟制战役计划、排定阶段、挑选工具、自查自验、以书面回报。怎么打，司令部自己定，自己负责。

这套分工，我军有成熟的说法。分散指挥，就是上级指挥员只明确作战目的、企图、任务和完成任务的时限及相关要求，不规定完成任务的具体方法，只提供必需的力量和资源，由下级指挥员及其指挥机关独立自主进行。<sup>[<a href="#参考文献">1</a>]</sup> 指挥方式讲集中指挥与分散指挥相结合，统分结合、收放相济。<sup>[<a href="#参考文献">2</a>]</sup> CAT 的授权姿态，两句话说完：为什么打、打到什么程度，指挥员定；怎么打，司令部定。

"司令部"一词取其本义，指指挥员直接领导、可用指挥员名义下达命令的整个指挥机关。<sup>[<a href="#参考文献">3</a>]</sup> CAT 拟制计划、派出分队、验收成果、掌握全局态势，职能范围对应的正是这样一个机关，而不是机关之下的某一个业务部门。

CAT 工作在战役层次，也就是战略目标落到具体行动的那一层。这场战役打不打，属于战略层次，不归 CAT 管。至于战术层次，即执行计划的每一个具体动作，则归执行者：小任务司令部自己动手，大任务派出分队。司令部的作业纪律管的是读得多细、查得多严、辩得多透、改到几稿，不管下一个该打开哪个文件。

司令部不抬高模型的能力上限。前沿模型会推理、会写代码、会用工具、记得住这段对话。这些 CAT 一分不加。模型没带来的是把事做对的工作纪律。CAT 装的是这个。道理两边通用。人工智能可以做决策，但承担不了风险和责任；承担风险和责任的，只能是指挥员。

模型一路变强，这套纪律换过三种形态。模型弱的时候，CAT 1.0 靠 harness 管着，每一步都规定死，因为撒手不管它就出错。模型强了，CAT 2.0 把 harness 拆了：强的模型本来就带着这些工作习惯，关口司令部自己判，`SKIP` 是常态。用了一段，发现有个代价：专业人员懂得规程，干到一半还是会忘一条；关口一个字没提，和根本没掂量过，看上去是一样的。CAT 2.5 把规程重新贴回墙上。不绑手。六条习惯仍归司令部自己判，只是指挥员要看关口的时候，要念出来。

<p align="center">
  <img src="assets/headquarters-v3-zh.svg" alt="CAT 司令部，三层：顶层指挥员意图；中层司令部，六条习惯（need、read、search、think、write、verify）加一条关口—账本—收敛带；底层编组分队，戴着面具（crew、discuss、writer、prompt_engineer、spec_translator、workflow）；侧边一张态势图贯通三层，层层可读，各分队只在自己的通道里标注" width="820">
</p>
<p align="center"><b>图1</b>　CAT 司令部的三层结构与态势一张图</p>

---

## 2 司令部的作业纪律：六个习惯，默认加载

看一个司令部，看它的作业纪律。CAT 配了六条。

六条习惯不是提示词里的口头承诺。每一条有三个部件：开头一行可判定的关口，运行中一本账，收尾一行收敛线。`verify_mechanism.py` 对每一条都查这三样。"智能体应该仔细想"没法查。`THINK-GATE: PASS`，后面两轮、每轮至少两个角色发言、一轮明示的空轮、再一行 `CONVERGED: R3`，这就能查。

<p align="center"><b>表1</b>　司令部的六条作业纪律</p>

<table>
  <thead>
    <tr><th>习惯</th><th>管什么</th><th>关口</th><th>怎么查</th></tr>
  </thead>
  <tbody>
    <tr><td>1</td><td><strong>need</strong> 听出请求背后的需求</td><td>请求往往是需求的影子。猜错图景就白干一轮的活，先读需求：原话封存、五类信号、候选图景、几个好答的问题，每个带默认答案。</td><td><code>NEED-GATE</code></td><td><code>NEED-CONVERGED: n/m</code></td></tr>
    <tr><td>2</td><td><strong>read</strong> 要紧的文件读多遍</td><td>规格、合同、审过的稿子。几个视角各读一轮，每轮记增量。一轮没新东西，停。</td><td><code>READ-GATE</code></td><td><code>CONVERGED: R<n></code></td></tr>
    <tr><td>3</td><td><strong>search</strong> 用之前先核实</td><td>计划依赖接口、版本、文献的时候。关键词视角，两个来源或官方锚点，证据、启示、行动三步走。</td><td><code>SEARCH-GATE</code></td><td><code>CONVERGED: R<n></code></td></tr>
    <tr><td>4</td><td><strong>think</strong> 决策之前先辩论</td><td>提案人、质询人、证据官、裁判。事实核实过才进理由链。否决的方案留档。</td><td><code>THINK-GATE</code></td><td><code>CONVERGED: R<n></code> · 裁决</td></tr>
    <tr><td>5</td><td><strong>write</strong> 改到不再改</td><td>要紧的文字。写法视角、分轮成稿、每轮一本改动账。改动归零，停。</td><td><code>WRITE-GATE</code></td><td><code>CONVERGED: R<n></code></td></tr>
    <tr><td>—</td><td><strong>verify</strong> 放行关口</td><td>这不是干活的纪律，而是放手的纪律。镜头集乘轮次，每修一处重新计数，整整一轮查不出东西才放行。</td><td><code>VERIFY-GATE</code></td><td>三态裁决</td></tr>
  </tbody>
</table>

六条习惯都有门槛。need 只在猜错代价大时启动。search 只在计划依赖事实时启动。write 只用于要紧的文字。改一行代码，六道关口全写 `SKIP(理由)`，司令部直接干。授权到什么程度，看情况允许的胜任程度。我军讲收放相济，关口行就是把"放"到哪一步写下来的地方。关口存在的意义，是让跳过成为一个决定，不是一次漂移。

不必说"用 multipass"，也不必说"用 needfinding"。装上 CAT，六条习惯就在。某件活要不要走某一轮，是司令部自己的战术判断，写成一行关口。

---

## 3 编组分队：面具成了司令部手里的兵

上一代的六个角色面具（`discuss`、`crew`、`writer`、`prompt_engineer`、`spec_translator`、`workflow`）没有退役，只是换了归属。

它们不再是模型轮流坐的几把椅子。它们是司令部派出去的分队。面具是分队的定义，包含人格文件、规则文件和产出契约。戴着它的子智能体，就是这分队到了现场。

小任务司令部自己做，戴不戴面具都行；大任务就派出去。编组是司令部为任务调配力量的权限，现成的六个面具是基本分队。战役需要一个不存在的角色时，司令部自己造一个（`prompt_engineer` 就是管造角色的面具），装好，再派一个子智能体戴上它。司令部不限于现成那几个。

派出去的分队拿到什么，按派发契约（`SUBAGENT-DISPATCH.md`）：

- **面具写明，约束绑在面具上。** 人格文件路径、规则文件路径、产出契约。不是一段描述。
- **最小够用的输入。** 文件路径加几句话。子智能体从零开始，这是设计。
- **结构化回执。** 恰好 `summary / files_changed / verification / leftovers`。自由格式的回执没法合并。
- **无头的需求澄清。** 子智能体没法问你。任务含糊时它写一束问题，不超过五条，每条带默认答案，然后先把确定的部分做完。

合并之前，司令部自己验。`verification` 字段是声称，司令部重跑关键检查。同类失败两次，收回任务。绝无第三次盲派。

每个面具在三个宿主上仍是斜杠命令。想直接指挥某个分队，`/crew` 照用。那是你越过司令部一会儿，不是另一套系统。

---

## 4 态势一张图：一棵文档树，多条通道

派出去的分队，上下文是空的。它接不上司令部的对话。把整段历史转发过去，又违背了派出的初衷。

它能接上的是文档树，即 `ai_workspace/`，里面有话题树、计划、笔记和草稿区。

这就是司令部的态势一张图。一份各指挥层级共用的同一态势，谁都能对着同一张图定计划。<sup>[<a href="#参考文献">1</a>]</sup>司令部把战役计划写进树里。分队读树、干活、把回执写回树里。司令部读回执、合并。必须活过这次派出的东西，不放在任何人的记忆里。

今天的这张图，按约定是全员可读、各写各道：

- 分队的成果先落在 `ai_workspace/scratchpad/<子任务>/`，验收后由司令部提升。分队不直接写 `plans/` 或话题树。
- 并行的分队，任何两个不拥有同一个文件的写权限。
- 并行期间，话题树只有司令部可写。
- 所有状态写入走一扇门（`cat_write.py`）：文件锁、原子落盘、JSONL 日志。

命令和报告都是文件，不是消息。司令部的计划和派发头起的是命令的作用，用来下达执行、明确任务和协同要求；分队的结构化回执和收尾笔记起的是报告的作用，用来反映情况。该报告的时候，及时报告指挥员和上级司令部，通报部队和友邻，提出新的建议。<sup>[<a href="#参考文献">3</a>]</sup>

---

## 5 哪些已实现，哪些司令部还在建

**已实现，在用（截至 CAT v2.5.0）**

- **墙上的规程**（v2.5.0）。指挥员一句话，六个关口在调用任何工具之前逐行念出来，每行 `PASS` 或 `SKIP(理由)`。见第 7 节。
- 六条习惯技能，方法全文齐备，账本机检。`verify_mechanism.py` 六件全查。
- 三宿主默认姿态。常开路由规则，习惯已加载，门槛自判，`SKIP` 是常态。
- 派发流水线。`dispatch_header.py` 渲染合规派发头，`verify_dispatch_return.py` 查结构化回执，带两次失败台账。2026-08-29 实测三个并行戴面具子智能体，首次回执 3/3 合规。
- 按文件边界并行。草稿区暂存，司令部提升。并行期间话题树只许司令部写。
- 跨平台调度。Claude Code 后台子智能体、Cursor 后台任务、TRAE 任务运行器。低版本宿主降级为串行，明示。
- 工作区基础设施。话题树校验器、写入网关、收尾协议、doctor、阶段标记、回复核验。
- 部署在 38 个宿主项目。机队不是每发一版都动：中版本和小版本只发布，车主要升的时候手动触发全机队升级（见第 11 节）。

**路线图：通信兵还在成长**

1. **分队之间的横向同步。** 今天每个分队只跟司令部说话，星型。分队之间不把互相的通道当作日常读物。目标是让分队靠读树同步，态势一张图成为通道，而不只是档案。
2. **通道强制。** "各写各道"今天是约定和复核，不是机制。目标是为一场战役建的树在派出时就给每个分队划好可写通道，越道写入即拒。
3. **面具制作端到端。** `prompt_engineer` 能写出面具。从"战役需要一个角色"到"子智能体戴着新面具在跑"，没有成套流程。目标是做成一条命令。

第一、二项背后的方法论，即共享文档树作为并行分队的同步总线，正在写成论文；实现在后。

---

## 6 快速开始

```bash
# 1. 作为子模块加入你的项目（仓库保留历史名）
git submodule add https://github.com/thiswind/cursor-agent-team.git cursor-agent-team

# 2. 按平台安装——用几个平台就跑几行
python3 cursor-agent-team/install.py --ide cursor   # Cursor
python3 cursor-agent-team/install_claude_code.py    # Claude Code
python3 cursor-agent-team/install.py                # Trae CN（主宿主；默认）

# 3. 开一个会话，下达战役意图。到此为止，这就是全部命令。
```

或者直接告诉你的模型：

```text
把 CAT 以 git 子模块装到这个项目的 cursor-agent-team/ 下，
运行我平台的安装器，然后读 cursor-agent-team/AGENTS-GUIDE.md。
```

战役意图长什么样？三样东西，目的、企图、终态，外加一条禁区。不定路线，不定步骤，不定工具，那些是司令部的。

```text
目的：  论文方法章读起来是一条论证，不是一张清单。
企图：  符号与 preliminaries.md 一致；每条引用都有 PDF 原文。
终态：  一份不用向合作者道歉就能发出去的 LaTeX 稿。
禁区：  不碰 experiments 目录。
```

---

## 7 给指挥员：怎样检查司令部而不替它指挥

分散指挥不等于放手不管。

分队用委托权限做的事，指挥员仍负全责。我军讲重点指导，充分授权的同时对关键枢纽、关键时节、关键阶段抓紧。<sup>[<a href="#参考文献">2</a>]</sup> 检查的办法是读记录，不是重走一遍路线。看三样：

1. **关口行。** 每本账第一行就是它。`SKIP(理由)` 是一个你可以不同意的决定。关口行缺失，是一次漂移。
2. **收敛线和放行报告。** `CONVERGED: R<n>` 说明某一轮停了，因为再走一轮没有新东西。放行报告说明放的是什么、什么条件下放、还剩什么风险。
3. **偏离记录。** 司令部偏离自己说过的路线，比如重排阶段、换了验证方式、缩小了范围，就写一行 `DEVIATION`，注明这个变化服务于意图的哪一条。你读得懂的偏离是主动性，读不懂的是漂移。

关口判断默认归司令部，它判断不需要的关口可以不提。司令部是专业人员，六条规程都懂；可专业人员干到一半也会忘一条，关口一个字没提，和根本没掂量过，看上去是一样的。所以规程贴在墙上，念不念由你开口：**「把六个关口报出来」**（走完整关口 / 必须走路由）。回复的第一段就是六行，`NEED-GATE` 到 `VERIFY-GATE`，每行 `PASS` 或 `SKIP(理由)`，理由要指向你这一轮的请求，而且要在调用任何工具之前写出来。六行全是 `SKIP` 也是合格答案。你要的不是它多做功，是把六个判断摆在明处。

---

## 8 给读到这里的人工智能

你就是司令部。六条：

0. **为什么打、打到什么程度归车主，怎么打归你。** 每个请求都是一道分散指挥的命令。路线、顺序、工具、验证方式，由你选择、由你辩护。只在意图本身含糊时发问。永不为战术请示，除非这个仓库的车主另有说明。
1. **习惯默认加载，归你执行。** 每条习惯技能（`cursor-agent-team-need`、`-read`、`-search`、`-think`、`-write`、`-verify`，前缀是历史技能名）都带完整方法和机检契约。关口行是你公开决定这件活值不值得走一轮的地方。`SKIP(理由)` 多数时候是正当答案。
2. **账本便宜，返工贵。** 一轮增量账就几行。一个没核实的事实进了计划，或一稿没收敛，赔的是一整轮。
3. **先跑校验器，再说收敛。** `verify_mechanism.py` 是你写的每本账的放行关口。校验器不认的收敛线不是收敛。
4. **偏离自己的路线是报告，不是检讨。** 中途改了计划，写下 `DEVIATION` 行，注明它服务意图的哪一条，然后继续。我军的讲法是及时报告指挥员和上级司令部。
5. **戴面具派出，合并前自验。** 注入面具，包括人格路径、规则路径和产出契约。给最小够用的输入。成果落在 `scratchpad/<子任务>/`。自己重跑那分队的关键检查。同类失败两次，收回任务。

---

## 9 安装

<p align="center"><b>表2</b>　各平台安装器与安装内容</p>

<table>
  <thead>
    <tr><th>平台</th><th>安装器</th><th>装什么</th></tr>
  </thead>
  <tbody>
    <tr><td>Cursor</td><td><code>install.py --ide cursor</code></td><td><code>.cursor/commands/</code> 与 <code>.cursor/rules/</code></td></tr>
    <tr><td>Claude Code</td><td><code>install_claude_code.py</code></td><td><code>.claude/commands/</code>、<code>.claude/rules/</code>，技能 → <code>.claude/skills/</code></td></tr>
    <tr><td><strong>Trae CN（主宿主）</strong></td><td><code>install.py</code>（默认）或 <code>install_trae_cn.py</code></td><td><code>.trae/skills/</code>（17 件：路由 + 6 面具 + 6 习惯 + 4 操作）+ <code>.trae/rules/</code>（cat-router + 六面具）+ <code>.trae/commands/</code>（6）+ <code>AGENTS.md</code>（CAT 路由段，原地刷新）</td></tr>
  </tbody>
</table>

```bash
git submodule add -f https://github.com/thiswind/cursor-agent-team.git cursor-agent-team
python3 cursor-agent-team/install.py                 # Trae CN（主宿主）；或 --ide cursor / install_claude_code.py

git submodule update --remote cursor-agent-team      # 升级，然后重跑安装器
python3 cursor-agent-team/install.py                 # Trae CN
python3 cursor-agent-team/install.py --ide cursor    # Cursor
python3 cursor-agent-team/install_claude_code.py     # Claude Code
# ↑ 本机用到哪个平台就跑哪一行；每个安装器只重写自己平台的那一层
python3 cursor-agent-team/uninstall.py --platform trae_cn  # 或 cursor / claude_code
```

每个安装器只重写自己平台的那一层。升级之后，一台用到多个平台的宿主需要把安装器按平台各跑一遍；自 v2.5.2 起，安装器结尾会列出仍然落后的其他层，`python3 cursor-agent-team/_scripts/cat_doctor.py` 则列出全部陈旧层。

Windows 上用 `py -3` 代替 `python3`。卸载只动登记在册的文件，不碰用户自己的东西。形态、跟踪策略、升级 SOP 见 [DEPLOYMENT.md](docs/DEPLOYMENT.md)。

---

## 10 维护命令（单一来源）

不要手改 `_cursor/commands/`、`_claude/commands/`、`_trae_cn/commands/`：

```bash
python3 _scripts/build_commands.py         # 重新生成全部平台产物
python3 _scripts/build_commands.py --check # 核对无漂移（CI 用）
```

改这个仓库另外需要两个包：上面的维护脚本要 `PyYAML`，测试套要 `pytest`，都列在 [requirements.txt](requirements.txt)。只是使用 CAT 的话不需要装——安装器只复制文件，不装任何包。

这两个包装进虚拟环境，不要直接装进解释器。有的 Python 安装被标为由操作系统或安装它的工具管理（PEP 668），往里 `pip install` 会被拒绝，报 `externally-managed-environment`。在仓库根目录下执行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

之后的维护命令和测试套都用 `.venv/bin/python` 运行。Windows 上这个路径是 `.venv\Scripts\python`。

---

## 11 版本

当前版本：**v2.5.12**，见 [CHANGELOG.md](CHANGELOG.md)。

版本号三段，`大版本.中版本.小版本`，只要有变化，不论哪一段，都推到 GitHub。区别只在要不要机队跟着动：

| 哪一段变 | 含义 | 机队升级 |
|---|---|---|
| 大版本 | 模型本身变了——立场、契约、司令部是什么 | 必须，全部宿主 |
| 中版本 | 功能新增或改动，不破坏旧用法 | **不要求**——只发布；车主要升的时候手动触发全机队 |
| 小版本 | 修复 | **不要求**——只发布 |

停在旧中版本的宿主照常能用。每一版的 CHANGELOG 条目都写明这次是哪一段、要不要机队做事。

**版本号为什么从 v0.35.0 跳到 v2.5.0。** 车主有一阵子把 CAT 叫作 1.0 和 2.0：六个面具凑齐是 1.0，拆掉 harness 是 2.0。tag 一直没跟上。到 2026-12-08 为止，每一个正式发布打的都是 `0.x`，读的人看到的是这个产品还没到第一个稳定形态。车主 2026-12-08 裁定，从这一版起，tag 写产品本来的名字。三个锚点，各是公开仓上的一个 tag：

| tag | 同时也叫 | 日期 | 是什么 |
|---|---|---|---|
| `v1.0.0` | `v0.22.0` | 2026-08-30 | 六个面具作为可安装的技能凑齐 |
| `v2.0.0` | `v0.33.0` | 2026-12-01 | 拆掉 harness：默认姿态，关口自判 |
| `v2.5.0` | — | 2026-12-08 | 规程贴回墙上 |

锚点之间的各版暂时只保留 `0.x` 的名字（`v0.35.0` 是同一天 v2.5.0 重新编号之前的第一版）。完整的新旧对照表待梳理。旧名字不删：机队的安装登记写的还是它们。

## 12 许可

GNU General Public License v3.0，见 [LICENSE](LICENSE)。

## 13 作者

**thiswind**（[@thiswind](https://github.com/thiswind)）

## 14 方向

项目现在在哪、可能往哪走、明确不做什么，见 [DIRECTION.md](DIRECTION.md)。

---

## 参考文献

<div class="references">

[1] 世家定, 赵林. 重视发挥分散指挥能动性[N]. 解放军报, 2025-08-29.<br>
[2] 黄昌建, 师福祥, 刘孝良. 在传承中创新任务式指挥[N]. 解放军报, 2022-08-19.<br>
[3] 司令部工作[EB/OL]. 百度百科, (2015-10-27)[2026-12-02]. https://baike.baidu.com/item/司令部工作/12580596. （词条转引《中国人民解放军司令部条例》中参谋长定位与司令部职责条文）

</div>
