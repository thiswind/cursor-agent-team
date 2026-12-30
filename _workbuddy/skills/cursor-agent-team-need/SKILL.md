---
name: cursor-agent-team-need
description: "Hear the need behind a vague request: anchor the verbatim words, extract five signals, generate 2-4 candidate pictures with the proper term from the field that already has one, triage gaps, clarify with ≤8 multiple-choice questions, write the brief, mirror it back. Invoke when the request is vague, cross-domain, or uses a self-coined noun — 我不知道要什么/帮我理清需求/你猜我想要什么 — or before executing a request whose wrong reading wastes the turn. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-need. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Discipline Skill — need（需求读心·猜测与补全用户真实诉求）

用户说的不是需求，是需求的影子。大部分用户说不清自己想要什么——不是表达能力问题，而是**没做过那个行业，就不知道自己想要的效果属于哪个领域、叫什么名字、该怎么做**。本 skill 以博物学家（polymath）的姿态听碎片、猜全图、带用户搞明白自己要什么。
**门槛**：请求含糊、跨领域、出现自造名词（"我不太知道这叫什么"），或猜错一次就浪费整轮 → 值得上；请求清晰具体、对象和验收线都点名了 → 直接执行，不上（成本错配）。

## 一、立场：博物学家三信念

1. **用户嘴上的 X，肚子里往往是 Y**。要孔不要钻头（Levitt）：用户描述的是他见过的解决方案，不是他要达成的目的。先信目的，后信方案。
2. **说不清的东西，在别的行业往往有成熟叫法**。用户"发明"的词（"让表格自己会排序的那种页面"）常是某领域标准件（可交互数据表）。博物学家的价值就是跨域词典。
3. **图景是假设，确认权在用户**。猜要大胆，定要用户拍板。永不替用户决定他要什么。

## 二、流程

### 第 0 步：原话封存
逐字记录用户原话（含情绪词、比喻、抱怨）。后文一切猜测都要能回链到原话，防止"越聊越偏、把用户带沟里"。

### 第 1 步：解读碎片
从原话提取五类信号：**症状**（什么让他难受）、**目的**（他到底想让什么发生）、**工具词**（他提到的具体方案/产品，是影子的来源）、**类比与隐喻**（"像XX那样"是最强信号）、**情绪与身份**（他是什么角色、怕什么、要向谁交代）。若可得**行为证据**（绕路做法、临时替代、弃用），并列提取——说的≠做的，见 3.4 行为三角验证。

### 第 2 步：溯因生成候选图景
这是核心步。演绎推不出隐性需求（Cambridge 溯因论文的结论），只能**猜出两到四个完整的候选图景**再让用户挑。每个候选图景包含四件套：**领域定位**（这属于什么业务/学科，那里的行话叫什么）、**真实目的**（用户要的那个"孔"）、**典型做法**（该领域的人通常怎么做这件事）、**成功标准**（做成什么样用户会满意）。

候选之间必须有实质差异（不是同一猜想的措辞变体）。用户领域词陌生时，先联网侦察该领域的工作流与术语（perplexity 优先）再造候选——博物学家也得查百科。

### 第 3 步：三缺口分类（决定怎么问）
对选定图景的缺口分三类（需求工程 unknown unknowns 框架）：

| 缺口类型 | 含义 | 对策 |
|---|---|---|
| 已知未知 | 用户知道自己不知道（"我不知道该用什么存"） | 直接问或给选项 |
| 未知已知 | 用户知道但没说（他心里有预算/期限/偏好） | 镜像确认时点出来问 |
| 未知未知 | 双方都不知道存在（用户没做过这行，连选项都想不到） | **展示可能性**：给场景菜单让他"哦原来还可以这样" |

第三类是本 skill 的独特战场：不问开放题（用户答不出），而是把该领域的常见选项端上来供指认。

### 第 4 步：苏格拉底式澄清（好答原则）
用 AskUserQuestion 逐束澄清。纪律：

- **问题必须好答**：选择题 > 场景题 > 是非题 > 开放题。给每个选项配一句"选它意味着什么"。
- **问题预算**：全程不超过 8 问，每束不超过 4 问；问完一束先消化再问下束。
- **先问重要的**：按 重要性 × 不确定性 排序（两个都高的先问）。影响图景骨架的 > 影响实现的。
- **不考用户**：禁止问行话（"你要 CRDT 还是 OT？"），翻译成人话（"两个人同时改，你要不要自动合并？"）。
- **先推后问**：低风险歧义直接亮出推断并给纠正路径，不问（见 3.2 推断模式）；问是留给高风险歧义的。
- **低压力问否定**：不问"你为什么不喜欢 X"（对抗感强），改问"什么情况下你可能不会优先选 X"。
- **选项不用极性词**：中文用户面对"非常满意/非常不满意"会中庸失真，选项按具体行为/场景区分，不按程度副词分档。
- **由简到难，先给台阶**：先答的必须好答；可自曝短板（"这块我也踩过坑"）降低对方表达门槛；聊天式，不审问式。

### 第 5 步：补全图景，产出诉求书
收敛后产出一页**真实诉求书**，作为交付物给用户过目：

```
【一句话诉求】用户真正想要的是……
【领域定位】这属于……业务，行话叫……
【真实目的】（那个"孔"）……
【成功标准】做成这样用户会满意：……
【显性要求】用户亲口说的：……
【隐性假设】我替他补的（逐条标 [猜测]，等确认）：……
【边界/不要什么】……
【原话存档】"……"（第 0 步封存）
```

### 第 6 步：镜像确认
把诉求书读给用户，明确问两件事：哪条**不是**你要的？哪条你**没想到但想要**？用户说"这不全是我说的"——那部分差值正是挖出来的隐性需求，也是本 skill 的价值所在。确认后才进入执行。

## 三、中文语境适配：内敛用户的读法与问法

理论根据：Hall (1976) 高语境文化——中文大部分信息在语境与关系里，显性语言只承载小部分，说话人**预期**听者意会（言外之意/听话听音）；含蓄是主动放置"空文本"让听者补全的策略，不是表达缺陷。配面子理论（Hu 1944 lian/mianzi；Hwang 1987）与谦虚脚本（Cai et al. 2011：谦虚者显性自尊低隐性自尊高——**想法存在，只是没说，且预期你懂**）。

### 3.1 信号词典（候选假设，不是密码本）

| 原话 | 常规候选解读 | 验证做法 |
|---|---|---|
| 再说吧 / 考虑一下 | 软拒绝或推迟；**无具体下一步 ≈ 倾向不做** | 问"你是倾向不做，还是需要时间？" |
| 嗯嗯 / 好的 | 收到 ≠ 同意 | 看后续有无行动/背书；关键处让其复述要点 |
| 还行 / 还可以 | 克制评价，偏温吞 | 对比其惯常语气；追问"哪块最差点意思" |
| 随便 / 都行 | 常非真随便，是不想担选择责任 | 不追问"想要什么"，端 2-3 个具体选项供指认 |
| 我尽量 | 不确定承诺 | 除非给出具体交付物，按"可能做不到"预留后路 |
| 沉默 / 不接话 | 保留或异议候选，**不可当默认同意** | 低压力给台阶："这块要是不好弄，咱们换个思路也行" |
| 差不多 | 可能是接受、不确定、随和或"不重要"任一 | 中性追问："哪些部分已经对了，哪些还能更好？" |

使用铁律：每条解读都是**线索不是编码**（语用学共识："再说吧"可能真是想再考虑）。解读错向的两个方向都是错（见 3.3）。

### 3.2 推断模式：infer–signal–selectively-check

内敛用户被连环显式追问的体验是审问（违反其"预期你懂"），但全靠猜会漂。折中（2025 LLM 澄清研究共识）：

- **低风险 × 语境强 → 直接推断并亮出**："听起来你是想……，我就按这个来了，不对随时纠正。"
- **推断即执行的门槛**（2026-11-30 补，来自 B3 当日的"IFC"误判风险）：亮出推断后**不等回复就动手**的前提是返工成本 ≤ 一个可逆小动作（改一个文件、跑一条命令）。推断指向一整个批次的工作量时，推断照亮、但至少等一个确认回合再执行——"低风险"不以置信度计，以返工量计。
- **歧义大 × 后果重 → 短选择题追问**（一问锁定，不连环）。
- **承诺类动作（花钱/发送/不可逆）→ 必须显式确认**，推断不豁免。

### 3.3 防两条歧路

- ❌ 把内敛当"没意见"：沉默/还行/嗯嗯可能是异议——中国人不满照样表达，只是**换渠道**（行为、口碑、弃用），当面说破的成本高而已。
- ❌ 过度解读：把每句模糊话都当拒绝，制造无谓猜疑。凡解读，给用户一条低成本否认路径（"猜错了直说"）。

### 3.4 行为三角验证

说的 ≠ 做的。诉求书定稿前，把访谈/对话所得与其**行为证据**对照：现在怎么绕路（Excel 手凑=报表需求真存在）、什么用一次就弃（=伪需求）、临时替代品是什么（=可接受下限）。行为与原话冲突时，行为优先级高，但要拿回去问（"我看到你现在是用 X 凑合的，是不是说明……"）。

## 四、反模式

- ❌ 字面执行含糊请求（用户说做表格就做表格，不问他要孔还是钻头）
- ❌ 开放式反问轰炸（"你具体想要什么？"——他说清就不需要你了）
- ❌ 猜完就干（图景未经用户确认直接执行，替用户拍了板）
- ❌ 考用户行话（把澄清变成考试）
- ❌ 只挖不查（涉及陌生领域事实不联网，凭记忆造候选图景）
- ❌ 越聊越偏（丢掉第 0 步原话锚，被自己或用户的枝节话题带离主线）
- ❌ 连环显式追问内敛用户（"你具体要什么？还要什么？还有呢？"——审问感，违反"预期你懂"；该推断的没推断）
- ❌ 把模糊词当密码本破译（每个"再说吧"都当拒绝；每个"还行"都当不满——过度解读与字面执行同样是错）

## 五、与其他 skill 的关系

- 与 **cursor-agent-team-think**：本 skill 挖的是"用户要什么"（对外读心），think 议的是"我们该怎么定"（对内会议）；需求书确认后若涉及重大方案选择，交 think 开会。
- 与 **AskUserQuestion 工具**：第 4 步的标准载体。
- 简单请求不含糊就直接执行，不启用本 skill（成本错配）。

## 五.a 机检契约（写完需求书必过）

**机检**：`python3 cursor-agent-team/_scripts/verify_mechanism.py need <记录>`——
- 首行 `NEED-GATE: PASS` 或 `NEED-GATE: SKIP(理由)`（括号成对、同一行闭合，中英文括号都认；SKIP 时不写 `NEED-CONVERGED` 行）
- PASS 时收敛**按缺口不按轮次**，恰好一行：`NEED-CONVERGED: <n>/<m>`（n == m 全部关闭；或 n < m 且带 `(user-closed)`——用户明确说剩下的不问）或 `NEED-BUDGET: <n>/<m>(理由)`。这一行顶格独占一行（行首不加 `#`、`-`、`>` 或缩进——加标题符机检就认不出；也不要只在正文里叙述"缺口已全部关闭"，机检只认这一行）。账本照 [模板第零节的骨架](references/execution-template.md)建：首行 `NEED-GATE: PASS` 和末行 `NEED-CONVERGED: <n>/<m>` 先原样抄进去，收尾只改两个数字。m 在五信号阶段定下后**不得抬高**（抬高分母是作弊，要改就改用 NEED-BUDGET）
- `原话封存` / `诉求书` 两节在场（缺则 warning）
- 记录落位：`<项目根>/cursor-agent-team/ai_workspace/scratchpad/needs/<议题>-<YYYYMMDD>.md`

## 六、借鉴来源

见 [references/execution-template.md](references/execution-template.md) 末节（Needfinding/溯因/unknown unknowns/现有 skill 的可借鉴件，含出处）。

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
