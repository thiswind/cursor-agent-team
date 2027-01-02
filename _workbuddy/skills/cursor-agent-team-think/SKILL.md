---
name: cursor-agent-team-think
description: "Run a multi-role, multi-round internal meeting on a decision: proposer, challenger, evidence officer (fact-check loop, memory never enters the reason chain), judge; converge when a round adds no new argument; output conclusion + reason chain + rejected alternatives into ai_workspace. Invoke when the user says 全面思考/全面想想/深入思考/权衡一下/帮我拿主意, or before an irreversible call. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-think. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Discipline Skill — think（多立场×多轮脑内会议·全面思考）

对重要决策、结论、方案做**多立场、多轮次**的脑内会议式思考，彻底想清并留痕。一句话原理：**单一立场的思考只产出"我方观点"，换一个立场再想会暴露第一遍完全看不见的漏洞；而任何固定角色集都不完备，整场会议还必须多轮进行，每轮记增量，直到新论点归零、立场收敛。**
**门槛**：决策不可逆或有争议（发版、删分支、改契约、花钱），或用户说"全面思考/帮我拿主意/这个结论靠不靠谱" → 值得开会；常规取舍、有惯例答案的选择 → 不开，直接定并留一句理由。

与 cursor-agent-team-read（读）/ search（搜）/ write（写）同构，文末四姐妹对照表。

## 一、双层结构（轮与角色，不可混淆）

- **角色（立场席位）**：会议中的一个发言位。提案人、质询人、证据官、裁判是基底，按议题加配。
- **轮**：全部角色发言一遍算一轮。第一轮亮立场与主张，第二轮互相驳诘，第三轮修补再攻……直到某轮全角色无新论点、无立场修正——收敛。
- **收敛判据（轮级）**：某轮增量账本只有重复确认、无新论点无立场移动，才允许裁判下结论。**只开一轮不允许收场**。

## 二、第 0 步：构角（定角色集，先于一切发言）

构角三问（以"最擅长议这个题的行家"自居回答）：

1. **这个议题想错了会怎样？**——高风险/不可逆议题必须设质询人与风险官。
2. **议题类型决定什么专用角色？**——技术选型加"执行者"（落地成本），面向用户的决策加"用户代言人"，含不确定性加"风险官"（后果与不可逆性）。
3. **我（思考者）天然偏向哪边？**——偏向即角色缺口，必须设对家席位给自己唱反调。

## 三、角色基底

| 角色 | 职责 |
|---|---|
| 提案人 | 给出候选结论与主张理由（可多个备选），大胆说，不确定也可说（标 [记忆]） |
| 质询人 | 攻击每个假设、找反例、问"如果反过来会怎样"；对事实断言追问"这是查过的还是记的" |
| 证据官 | 会议的**核查主席**：给每条论断标证据强度，主持事实核查环（见第四节），网查回填后改标注 |
| 裁判 | 轮末汇总：哪些论点站住、哪些被驳倒、立场是否移动；收敛时下结论 |
| 加配席位 | 风险官（后果与不可逆性）、执行者（落地成本与工期）、用户代言人（受影响方视角）、领域行家（按议题请）等 |

**证据强度标注体系**：

| 标注 | 含义 | 能否进结论区 |
|---|---|---|
| [实证·网证] | 已联网核实，附来源链接/出处 | ✓ |
| [实证·本地] | 本地文档/数据/实验结果可证，附文件路径 | ✓ |
| [推理] | 纯逻辑推演，不依赖外部事实 | ✓ |
| [记忆] | 凭记忆的断言，未经核实 | ✗ 只许驱动讨论，理由链拒收 |

## 四、事实核查环（发言—拦截—网查—回填）

**原则：角色大胆说，事实必须查。** 畅所欲言是会议的燃料，但事实性内容（名字、地名、时间、事件、方法论、定理、数字、引文、文献结论）在进入理由链之前必须过网查关——记忆会漂移、会自信地错，这正是会议要防的。

流程（不逐句打断会议节奏，攒批处理）：

1. **大胆说**：各角色凭现有认知发言，事实断言随口说但随手标 [记忆]，不因不确定而噤声。
2. **拦截**：证据官轮末汇集本轮全部 [记忆] 事实点，列成核查清单。
3. **网查**：批量发起联网核查。工具链优先级：`perplexity_ask`（快速单点事实）→ `perplexity_search` / `tavily_search`（需要多点交叉或查来源）→ `WebSearch`（兜底）。**关键事实（进结论区的、被质询人质疑过的）须两源交叉**；单一来源查不到的记 [记忆·查无]，视为存疑。
4. **回填**：查证结果回填标注。与记忆**相悖**的，原发言角色必须当场修正发言，修正过程记入会议档案（这是理由链的重要原料——"我们本来以为X，查证后发现是Y"）；查证**证实**的升级 [实证·网证] 附来源。

留痕要求：网查本身也是会议档案的一部分，逐条记"查了什么 → 用什么查的 → 结果 → 对哪条论点的影响"（模板见 references/execution-template.md）。

## 五、会议纪律

1. 一角色一立场，逐角色落盘发言；不落盘视同没说。
2. 证据强度四档标注（[实证·网证]/[实证·本地]/[推理]/[记忆]，见第三节）；**理由链拒收 [记忆]**，关键事实还须两源交叉。
3. **被驳倒的论点必须记录驳倒理由**——这是理由链的原料，也是未来回溯的凭据。
4. 禁止和稀泥：裁判要么给明确倾向，要么明确列出"未决条件"（缺哪个证据即可定夺），不许"各有道理"收场。
5. 轮末对照：本轮新论点/立场修正/被驳倒项记入增量账本；无增量才进收敛判定。
6. **收敛前置条件**：核查清单清零——所有进结论区的事实点必须已升级 [实证·网证] 或 [实证·本地]，或明确移入存疑项；带着未回填的 [记忆] 不许下结论。

## 六、留痕（写入 CAT，防漂移的关键）

讨论过程与结论写入 CAT：`<项目根>/cursor-agent-team/ai_workspace/`（CAT 是状态唯一信源）；档案落在 `ai_workspace/scratchpad/thinks/YYYY-MM-DD-议题slug.md`，机检命令传这个文件。文件模板与落位见 [references/execution-template.md](references/execution-template.md)，要点：

- 文件头是**结论区**：结论 + 理由链（每条编号并回链到轮次记录）+ 被否决备选及否决理由 + 存疑项 + 留痕位置。
- 正文是**轮次档案**：逐轮逐角色发言原文（含被驳倒的）。
- 重要议题收敛后经 `cat_write.py notes --append` 追加到深度笔记（主线 `ai_workspace/notes/`，分叉自动定位），注明纪要路径。
- 非 CAT 项目降级：写 `<项目根>/docs/` 或用户指定处，结论区注明留痕位置。

之后任何人（含未来会话）问"为什么得出这个结论"，读结论区即可回溯，不漂移。

**机检标记（v0.33.3 起，与 read/search/write 同一纪律）**：档案第一行写门槛判定 `THINK-GATE: PASS(为什么值得开会)` 或 `THINK-GATE: SKIP(理由)`——一行改动、明确小修、无需裁决的事直接 SKIP，不开会。PASS 的档案必须能让 `python3 cursor-agent-team/_scripts/verify_mechanism.py think <档案>` 通过：

- 轮次标题 `## R1` `## R2` …，每条发言带角色标签 `**[R2·质询人]**`；**收敛轮之前的每一轮至少两个角色发言**（独白不是会议）。
- 事实状态标注在场：`[实证·本地]` / `[实证·网证]` / `[记忆]` / `[未核实]`——证据官的核查环要留痕。
- 收敛行 `CONVERGED: R<n>`（n ≥ 2，可带括号说明）或 `BUDGET: R<n>(裁决理由)`，恰好一行。**这是单独的一行机器标记，写在 `## Verdict` 段之后、档案最后一行**；写了裁决、写了空轮声明，都不等于写了这一行——漏了它机检报「no convergence line」。

档案的骨架（建文件时先照抄，再往里填；完整模板见 [references/execution-template.md](references/execution-template.md)）：

```
THINK-GATE: PASS(为什么值得开会)

## R1
**[R1·提案人]** …
**[R1·质询人]** …

## R2
**[R2·质询人]** …（回应 R1 的驳难）
**[R2·裁判]** …（立场是否移动）

## R3
**[R3·全体]** 全镜头扫一遍，无新论点 → 空轮

## Verdict
裁决 + 被否决备选

CONVERGED: R3
```

- **空轮声明**：收敛的那一轮必须是"全体扫一遍、零新论点"的肯定句（如 `[R3·全体] 全镜头扫一遍 → 空轮`，加粗、后面带说明都认；这一行顶格独占一行）；这一轮允许只有一个发言者，之前的轮不允许。"还没空轮" "尚未空轮" 之类的否定句不算。
- `## Verdict` / `## 结论` 段：裁决 + 被否决备选。

## 七、反模式

- ❌ 一轮即散会（单轮直答）
- ❌ 角色混声（一条发言里"虽然但是其实"，立场不清）
- ❌ 只记结论不记驳倒过程（理由链断供，回溯必然漂移）
- ❌ 裁判和稀泥
- ❌ 讨论完不留痕（等于没讨论）
- ❌ **凭记忆放行事实断言**（[记忆] 未核查就进了理由链——这正是"说得出来却漂移了"的根源）
- ❌ **因怕错而噤声**（不敢说 [记忆] 断言，会议失去燃料；正确姿势是大胆说+随手标注，把核实交给核查环）
- ❌ 鸡毛蒜皮上全会（成本错配：日常小决策直答，重要决策才开会）

## 八、四姐妹对照

| | read 读 | search 搜 | write 写 | think 思（本 skill） |
|---|---|---|---|---|
| 对象 | 已有文档 | 文献空间 | 待产文本 | 待决议题 |
| 视角/角色 | 提取目的 | 关键词集合 | 写法策略 | 立场席位 |
| 轮次 | 重读同一文档 | 重搜同一空间 | 重写同一段落 | 重辩同一议题 |
| 收敛 | 增量信息归零 | 增量文献归零 | 增量改动归零 | 新论点归零 + 立场收敛 |
| 产出 | 理解+行动项 | 证据+启示 | 定稿+版本档案 | 结论+理由链（CAT 留痕） |
| 强制触发语 | 全面阅读 | 全面搜索 | 全面写作 | 全面思考 |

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
