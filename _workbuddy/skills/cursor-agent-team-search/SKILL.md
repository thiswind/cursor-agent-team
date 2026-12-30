---
name: cursor-agent-team-search
description: "Survey a topic's literature/tooling space through keyword viewpoints × rounds × engines, cross-validating until new hits dry up; output SURVEY (evidence) + INSIGHTS (actions). Invoke when the user says 全面搜索/全面调研/文献调研/相关工作摸底, or when a paper's positioning or a design decision rests on what else exists. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-search. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Discipline Skill — search（多轮多视角文献调研）

把"多遍阅读一份文档"的方法论搬到文献空间：**单轮搜索只能捞出"这组关键词碰巧能命中的"那部分文献；换视角重新组织关键词再搜，会捞出第一轮完全没出现的近邻工作**。榨干一个课题的相关文献空间 = 用一组互补视角各搜一轮（本地 PDF 池与联网搜索都如此），交叉验证采信，直到新信息增量趋零。
**门槛**：调研结论要支撑论文定位或设计决策（"漏掉一篇近邻就可能定位错误"）→ 值得上；查某篇具体论文、核对某个数字、随手确认概念 → 直接检索，不上。

**时间敏感判据（答前的知识截止检查）**：断言涉及会随时间变化的事实——近期事件、当前版本、价格、政策、项目现状——即使你觉得自己知道，也算外部事实：你的参数化知识有截止（knowledge cutoff），过期知识与错误知识在答案里等价。先查 [references/model-knowledge-cutoffs.yaml](references/model-knowledge-cutoffs.yaml)：知道自己是哪个模型就查表比对截止日期；不知道自己是谁、表里没有、或表龄超过一年，一律取保守默认（先搜再答）。表龄超 12 个月且可联网时，可跑 `python3 cursor-agent-team/_scripts/fetch_model_cutoffs.py` 刷新运行时缓存（`ai_workspace/temp/model-cutoffs-cache.json`，社区聚合值只作提示不作断言依据，静态表仍是权威）。把查到的日期写进账本——判断归你，材料已上桌。

## 一、三原则（本方法论的宪法）

1. **多视角**：一轮只用一组同质的观察方向。视角 = 一组围绕同一问题的同义/近义/换位关键词（如"模型选择必要性论证"视角：model selection necessity / why model selection matters / selector justification）。不同视角看同一片文献空间的不同侧面，缺一个视角就漏一片近邻。
2. **多轮次**：视角轮转多轮，每轮显式记录"这轮新发现了什么"；综合时只采信多轮反复出现、交叉验证过的结论。
3. **多变式**：哪怕同一个关键词，也**再搜一次或多翻几页**。理由：搜索引擎结果有偶然性和时间衰减，第 2 页第 3 页埋着高相关结果；换一个引擎同词重搜等于换一个排序视角。单次检索的排序不是真理，多搜一次是廉价的保险。

## 二、标准流程（五阶段）

### 第 0 轮：本地池盘点（先盘点再出发）

- 摸清已下载 PDF 的分布（哪些子目录、多少篇、各自主题簇），读已有的调研/索引文件。
- 目的：①避免重复调研已榨干过的池子；②已有结论是"已知集合"，后续轮次只记录**增量**。
- 若本地池与课题强相关，本地池深读是**主要部分**，联网是补充；反之亦然。

### 阶段 A：本地池多视角轮读

- 每轮一个视角读池内论文（PDF 可用 pdftotext -layout 提取后读；池大时可并行子代理，一代理一视角）。
- 视角集设计从"**风险锚定 + 开放扩展**"来：风险锚定 = 手头任务最怕被审稿人攻击的点（如"必要性论证怎么写""与最近邻工作的差异句"），每个风险点开一个视角去文献里找**别人是怎么处理这个问题的**；开放扩展 = 保留 1 轮不设预设立场，纯扫最新动向。
- 每轮记录：该视角下每篇的相关事实 + 原文锚点（页码/章节），供后续引用。

### 阶段 B：联网多轮多引擎搜索

- **视角驱动关键词**：把阶段 A 的每个视角翻译成 2–4 组英文关键词（同义改写、上下位词、社区黑话各来一组）。不同学术社区对同一概念用词不同（如 ML 社区 model selection vs DB 社区 training-free selection），每组关键词就是一次社区穿越。
- **多引擎交叉**：至少两个引擎轮换（tavily/perplexity/WebSearch/Google Scholar 直查均可），同一关键词在不同引擎可各搜一次——这本身就是多变式原则的落地。
- **多翻页**：高相关轮次翻到第 2–3 页；结果列表里反复出现的条目优先采信。
- **追链**：命中一篇高相关论文后，顺它的 related work 反向查它引的和引它的（引文网是比关键词检索更可靠的近邻发现器）。
- 顶刊顶会限定词（venue 名、近三年）作为部分轮次的过滤器，但不过滤所有轮次——新工作先挂 arXiv。

### 阶段 C：交叉验证与采信门槛

综合时只把满足门槛的条目写入最终结果：

- **两源以上**：同一工作被两个引擎或两个视角轮独立命中，或本地池已有 + 联网核实；
- **原文锚点**：关键主张（方法、venue、年份）回到论文原文/官方页面核实，不用搜索摘要当依据；
- **标注定信度**：全文读过 > 摘要读过 > 仅搜索结果片段。仅片段采信的结论要显式标注"未核实"。
- 单源孤证不丢弃，单列"待核实"区。

### 阶段 D：综合对照轮（调研的终点不是清单是启示）

- 把全部轮次的增量汇成一张**近邻工作总表**（编号、来源轮次、定信度、与手头任务的关系）。
- **对照轮必做**：拿调研结论对照手头任务（论文风险点/设计决策），逐条产出"证据 → 启示 → 建议动作"，并区分"现在就改"与"待用户拍板"。
- 收敛判据：再开一轮新视角/新关键词，不再出现任何未见过的工作或结论 → 停止。实践中 5–8 轮收敛。

## 三、产出物（双件套）

1. **SURVEY.md（调研报告）**：方法说明（视角集、轮次、引擎）、本地池轮读结果、联网各轮发现、交叉验证记录、近邻工作总表、对照轮结论、遗留与后续。
2. **INSIGHTS.md（启示清单）**：按优先级组织的"对当前任务的具体启示与改法"，每条附证据锚点；末尾放**决策待办**（需用户拍板的选项）。

两件分开的理由：SURVEY 是证据档案（可复核），INSIGHTS 是行动接口（可执行），混在一起两者都做不好。

## 四、操作纪律

1. **一轮一视角**：一轮里混多个视角 = 退回单轮浅搜。
2. **逐轮显式记录增量**：只记"这轮新出现的"，与已知集合对照；不记录就无法判断收敛。
3. **风险锚定优先**：视角集先服务手头任务的风险点，开放扩展其次——纯开放漫游容易发散。
4. **关键词轮换优先于加限定**：捞不到时先换同义/换社区/换引擎，最后才加限定词收窄（加限定是放弃，不是挖掘）。
5. **借外部方法论只借思想**：网上有 deep search agent / survey 生成器等自动化方案，可借鉴其收敛判据、交叉验证设计，但本方法论以**人工设计的视角集合**驱动，不照搬其 LLM 自动改写关键词的流程——人的领域判断决定视角质量，这是不可外包的部分。

## 五、反模式

- ❌ 一轮搜索拿一堆结果就开始写结论（单视角单轮的命中率天花板极低）。
- ❌ 只搜第一页（第 2 页起的相关工作密度常高于第 1 页的头条）。
- ❌ 只用一个引擎（每家排序逻辑不同，等于只看了一个排序视角）。
- ❌ 把搜索结果摘要当论文本身引用（LLM 生成摘要会串味）。
- ❌ 调研结论止于文献清单，不落到"对我的任务意味着什么"（对照轮缺位 = 白调研）。
- ❌ 对查单一事实的小检索也上全套多轮（成本错配）。

## 六、何时用 / 不用

- **用**：论文写作前的相关工作摸底、方法定位的自查（"别人是否做过类似的东西"）、审稿风险点的文献加固、新方向开题前的全景扫描——凡是"漏掉一篇近邻就可能定位错误或返工"的调研。
- **不用**：查某篇具体论文、核对某个数字、随手确认一个概念——直接检索即可。

## 六.a 门槛、机检标记与档案落位

**机检标记**（`verify_mechanism.py search <账本目录>`，账本文件 `ledger.md`）：
- 账本 `ledger.md` 的首行是 `SEARCH-GATE: PASS`（或 `SKIP(理由)`），末行是机器收敛行 `CONVERGED: R<n>`——单独的一行、顶格；人读的收敛段落不能代替它

`ledger.md` 的骨架（建文件时先照抄，再往里填）：

```
SEARCH-GATE: PASS

[轮1·K1：___] 新证据：___
[轮1·K2：___] 新证据：___
[轮2·K1：___] 无增量
[轮2·K2：___] 无增量

## 对照与启示

| 证据 | 启示 | 行动 |
|---|---|---|
| ___ | ___ | ___ |

CONVERGED: R2
```
- 每轮每关键词视角一条：`[轮N·K<i>：引擎]`——K 大写、序号紧贴，如 `[轮2·K3：perplexity]`；"视角3" 写法机检不认
- PASS 时至少两个不同轮次；收敛行 `CONVERGED: R<n>`（或 `BUDGET: R<n>(理由)`）恰好一行
- 对照轮必须留痕：标题含 `对照` 或 `启示`（否则 warning）

**档案落位**：`<项目根>/cursor-agent-team/ai_workspace/scratchpad/searches/<课题>-<YYYYMMDD>/`（`ledger.md` + `SURVEY.md` + `INSIGHTS.md`）——与 read 的 `scratchpad/reads/` 同构。非 CAT 项目写到 `<项目根>/docs/searches/`。

## 实例（本 skill 的提炼来源）

对一篇模型选择论文写作前的加固调研（已去名化）：第 0 轮盘点本地四池约 100 篇 PDF 与既有调研结论；本地三轮视角并行深读（P1 必要性论证模板、P2 问题→组件结构规律、P3 差异切割句式）；联网七轮三引擎（tavily/perplexity/WebSearch）视角关键词搜索，发现 14 项本地池没有的近邻工作（TSFM 零样本插补评测线、DB 社区 training-free 两阶段选择线、JMLR 相对 MMD 检验续作），其中 TSFM 线构成候选池设定的"必答题"；第七轮后新信息增量趋零判定收敛；综合对照轮把调研发现逐条对上此前答辩风险自查的模式清单，产出 SURVEY.md（证据档案）+ INSIGHTS.md（高/中/低优先级改法 + 四项决策待办）。关键教训：P1 视角在本地池读出的"必要性论证四模板"，正是联网轮发现的新近邻所缺的证据组织方式——本地轮读给联网轮提供了识别新东西的坐标系，两个阶段缺一不可。

## 四姐妹关系（读/搜/写/思同构对照）

| | 读 cursor-agent-team-read | 搜（本 skill） | 写 cursor-agent-team-write | 思 cursor-agent-team-think |
|---|---|---|---|---|
| 对象 | 已有文档 | 文献空间 | 待产文本 | 待决议题 |
| 视角/角色 | 提取目的 | 关键词集合 | 写法策略 | 立场席位 |
| 轮次 | 重读同一文档 | 重搜同一空间 | 重写同一段落 | 重辩同一议题 |
| 变式 | 同角度集重扫 | 同词重搜/换引擎/翻页 | 同视角重写前稿 | 同席位重辩并换攻点 |
| 收敛 | 增量信息归零 | 增量文献归零 | 增量改动归零 | 新论点归零+立场收敛 |
| 产出 | 理解+行动项 | 证据+启示 | 定稿+版本档案 | 结论+理由链（CAT留痕） |
| 强制触发 | 全面阅读 | 全面搜索 | 全面写作 | 全面思考 |

执行模板与增量账本模板见 [references/execution-template.md](references/execution-template.md)。

<!-- Generated from _skills/ by _scripts/build_workbuddy.py — do not edit by hand. Edit _skills/ or build_workbuddy.py and regenerate. -->

---

## WorkBuddy host notes (CAT adapter)

This skill is CAT's host-agnostic discipline content adapted for WorkBuddy, a
fourth host alongside Cursor, Claude Code and Trae CN. WorkBuddy-specific
contracts that override nothing above but bind how it is used here:

- **Routing**: WorkBuddy has no `alwaysApply` rules directory. Discovery is
  via this skill's `description` (kept in context) and explicit invocation;
  `/<skill-name>` invokes the skill directly — there is no separate command
  file. Adopt the mask/habit when the request matches, `SKIP(reason)` otherwise.
- **Memory policy (hard)**: cognitive artifacts — drafts, findings, decisions,
  test records, handoff snapshots — land in `cursor-agent-team/ai_workspace/`
  and its topic tree `discussion_topics.md`, **never** in WorkBuddy's
  `.workbuddy/memory/`. Other host agents (Claude Code, Trae CN, ChatGPT
  reading the conversation) read the same `ai_workspace/`; writing to
  WorkBuddy-private memory would make them lose information. Use `cat_write.py`
  for state writes; run scratchpad drafts under `ai_workspace/scratchpad/`.
- **Sub-agent dispatch**: WorkBuddy has real Agent/team tools and a task list.
  Use them for the parallel-dispatch intent of `SUBAGENT-DISPATCH.md`. CAT's
  "max 3 concurrent" cap and "detect host background-task capability" were
  prompt-only conventions, **not** a runtime — do not reproduce them as hard
  constraints. Keep the parts that audit well: explicit mask binding, minimal
  complete input, the four-field receipt (`summary/files_changed/verification/
  leftovers`), file-boundary write splits, and two-strikes rejection.
- **Phase markers**: `phase_marker.py` / `verify_response.py` remain available
  machine-checked contracts. If a WorkBuddy session does not run them, the
  gate is a discipline choice, not a host failure — report the gate line.
