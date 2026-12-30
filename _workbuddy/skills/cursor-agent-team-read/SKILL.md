---
name: cursor-agent-team-read
description: "Read a decision-critical document through several viewpoints, several rounds, logging increments until a round yields nothing new — then produce the action list. Invoke when the user says 全面阅读/全面读/深挖这份文档/多读几遍, or before acting on a spec, contract, review or long plan where missing one line means rework. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-read. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Discipline Skill — read（多角度×多轮双层深读文档）

对重要文档做**多视角、多轮次**双层反复阅读，彻底榨干有效信息。一句话原理：**单遍阅读只能提取"读者带着的那个目的"所对应的信息，换个目的再读，会读出第一遍完全没注意到的东西；而任何固定角度集都不完备，整组角度还必须重复多轮，每轮都可能发现上轮漏掉的东西。**
**门槛**：重要会议记录、要据以做决策的论文/报告、评审意见、长篇需求规范、法律合同——凡"读漏一条就可能返工或误判"→ 值得上；快速浏览、查单一事实、随手翻的资料 → 不上。

本 skill 与 cursor-agent-team-search（搜）、cursor-agent-team-write（写）同构，三者的关系见文末对照表。

## 一、双层结构（先分清这两个词）

- **视角（角度）**：一次阅读所带的一个目的/观察方向。同一轮内逐个轮转，每个视角读一遍全文。
- **轮（round）**：一整组视角全部执行一遍，算一轮。第一轮榨完后，**用同样的（或修正过的）角度集再整体重扫一遍**，这是第二轮。
- 两者不可混用。"通常 4–6 个视角收敛"说的是视角数；**轮数由增量收敛决定，至少做第二轮**。

为什么同一角度集重扫还会出新东西：①第一遍提取受当时工作记忆和上下文限制，重读时前一遍的框架已沉淀，同样的"找约束"视角会落到不同句子上；②前几个视角的产出会改变后几个视角的敏感点；③智能体不是智者，智者千虑必有一失，我们的失率更高，必须用轮次冗余对冲。

## 二、第 0 步：构角（升级点，先于一切阅读）

角度集不是固定清单，是**按文档和任务现构**的。构角三问（以"最擅长做这件事的行家"自居回答）：

1. **这份文档漏读哪类信息会出事？**（决定必选视角）
2. **这份文档的类型和场景决定哪些专用视角？**（会议逐字稿看立场归属，论文看主张-证据匹配，评审意见看致命/建议/误解三分）
3. **我的当前任务需要从它拿到什么？**（决定对照视角的靶子）

构角产出：视角清单（名称+每视角一句话目的），落盘留痕。通用基底（多数文档适用，可增删）：

| 视角 | 提取什么 |
|---|---|
| 总调子/主旨 | 核心主张、定论、最重要的判断 |
| 事实/清单 | 具体的工具、名词、数据、条目、步骤，列全 |
| 方法论/纪律 | 流程、原则、约束、红线、禁忌 |
| 当事人立场/自认要害 | 各发言者承认的弱点、担忧、真实动机 |
| 协作者/他者定位 | 第三方/评审的视角、贡献、与主线关系 |
| 对照与查漏 | 提取结果与当前任务对照，产出偏差+待决清单 |

按类型加配：会议逐字稿 +（谁说的/对话结构/拍板vs待定/语气强度）；论文/报告 +（主张vs证据匹配/假设显式性/未证明断言/相关工作differential）；评审意见 +（致命/建议/误解三分/审稿人真实关切）；需求规范 +（硬/软约束/隐含前提/接口边界）。

## 三、标准流程

```
第0步 构角（落盘视角清单）
第1轮 逐视角读全文，逐视角记录提取（落盘）
      轮末做轮内对照，得到第1轮总产出
第2轮 用同一角度集（或按第1轮暴露补新角度）整体重扫
      每视角只记增量：本轮新看到的事实/约束/立场/问题
      轮末对照第1轮，判定：有实质增量 → 进第3轮；增量趋零 → 收敛
第N轮 同上，直到某轮全角度扫完增量基本归零
```

**收敛判据（轮级，不是视角级）**：某一轮结束时，所有视角的增量记录只有重复确认、措辞性修正，没有新事实、新约束、新立场、新问题——才允许停。**只做一轮不允许停**；判断"新视角无增量"只是轮内信号，不构成收敛证明。

**增量账本纪律**：每轮每视角的增量单独成条记录（格式：`[轮2·V3：名称] 新发现：…`——机检只认 `V<序号>` 大写紧贴，不认"视角3"），无增量写"无增量"。账本是收敛判定的唯一依据，也是后续对照轮的原材料。

## 四、每视角的操作纪律

1. 一视角一目的：一轮里不混杂目的。
2. 逐视角落盘：不落盘的提取视同没做。
3. 原文锚点：每条提取带位置/原话，防误读、可回溯。
4. 对照轮（视角）必做，且对照靶子是"我当前的任务"。
5. 榨干的终点是行动：产出行动项清单，否则白读。

## 五、产出物

1. 视角清单（第 0 步构角结果）。
2. 分轮分视角的提取记录 + 增量账本。
3. 对照表：文档要求 vs 当前认知/现状（吻合 ✓ / 偏差 ⚠ / 缺失 ✗）。
4. 待决问题清单（标注"仍需问用户"还是"可自行决断"）。
5. 行动项。

## 六、反模式（避免）

- ❌ 一轮即停：角度集过一遍就动手，不重扫。
- ❌ 轮角混用：把"六视角"叫"六轮"，永远只有一轮。
- ❌ 清单式构角：不问文档特点直接套六视角，专用视角缺失。
- ❌ 只提取不落盘、或落盘不记增量账本：收敛判定失去依据。
- ❌ 只提取不对照：读完不落到"和我的任务什么关系"，白读。
- ❌ 把"读了很多遍"当成果，不产出对照表/待决清单/行动项。
- ❌ 对不重要文档上全套双层结构（成本浪费，本方法论只用于值得榨干的文档）。

## 六.a 档案落位与机检契约

视角清单 + 增量账本写入 CAT：`<项目根>/cursor-agent-team/ai_workspace/scratchpad/reads/<文档名>-<YYYYMMDD>/`（`viewpoints.md` + `ledger.md`）——与 think 的 `scratchpad/thinks/` 同构。非 CAT 项目写到 `<项目根>/docs/reads/`，在交付物里注明留痕位置。

**机检**（读完必过）：`python3 cursor-agent-team/_scripts/verify_mechanism.py read <该目录>`——①`ledger.md` 首行 `READ-GATE: PASS`（或 `SKIP(理由)`）；②`[轮1·V<i>]` 至少一条 + 至少两个不同轮次；③收敛行恰好一行 `CONVERGED: R<n>`（n ≥ 2）或 `BUDGET: R<n>(理由)`——§四的"轮末收敛判定"块是给人读的，机检不读它，必须另写这一行——`ledger.md` 的首行与末行就是这两条机器行，建文件时先照抄下面四行再往中间填，收尾只把 `R2` 改成实际跑到的最后一轮：

```
READ-GATE: PASS
（各轮的 [轮N·V<i>] 条目与对照表写在这里）
CONVERGED: R2
```
（完整骨架见 [模板一·B](references/execution-template.md)）；④`对照` 标题/`对照表` 在场。

## 七、何时用 / 不用

- **用**：重要会议记录、要据以做决策的论文/报告、评审意见、长篇需求规范、法律合同——凡"读漏一条就可能返工或误判"。
- **不用**：快速浏览、查单一事实、随手翻的资料。

## 八、执行记录范例

见 [references/execution-template.md](references/execution-template.md)（含增量账本模板与两次实测范例）。

## 九、三姐妹关系（读/搜/写同构对照）

| | 读（本 skill） | 搜 cursor-agent-team-search | 写 cursor-agent-team-write | 思 cursor-agent-team-think |
|---|---|---|---|---|
| 对象 | 已有文档 | 文献空间 | 待产文本 | 待决议题 |
| 视角/角色 | 提取目的 | 关键词集合 | 写法策略 | 立场席位 |
| 轮次 | 重读同一文档 | 重搜同一空间 | 重写同一段落 | 重辩同一议题 |
| 变式 | 同角度集重扫 | 同词重搜/换引擎/翻页 | 同视角重写前稿 | 同席位重辩并换攻点 |
| 收敛 | 增量信息归零 | 增量文献归零 | 增量改动归零 | 新论点归零+立场收敛 |
| 产出 | 理解+行动项 | 证据+启示 | 定稿+版本档案 | 结论+理由链（CAT留痕） |
| 强制触发 | 全面阅读 | 全面搜索 | 全面写作 | 全面思考 |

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
