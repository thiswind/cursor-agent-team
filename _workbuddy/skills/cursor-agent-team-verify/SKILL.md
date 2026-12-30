---
name: cursor-agent-team-verify
description: "Audit a deliverable through lenses (cold-start journey, adversarial, first-read, cross-version, spec, fork, regression) × rounds; fix on sight, restart the convergence count after every fix, release only after one full empty round after the last fix. Invoke when the user says 全面检查/万无一失/放行前/推送前/上线前/投稿前终检/交付前终检, or when one public mistake costs rework or trust. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-verify. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Discipline Skill — verify（多镜头×多轮收敛审计·万无一失放行关口）

对即将放行的交付物做**多镜头、多轮次**的深度审计，直到收敛才放行。一句话原理：**单一镜头只能看见"这副眼镜照着的那一面"，换镜头会照出完全看不见的缺陷；任何固定镜头集都不完备，整组镜头必须重复多轮；而每一轮修掉的东西又可能弄坏别的东西——所以收敛的唯一证据是最后一次修复之后的一个完整空轮，不是"我觉得查完了"。**
**门槛**：放行级产物——对外发布、改契约、动别的会话依赖的状态、用户说"万无一失/确保没问题" → 值得上；一行小修、草稿、探索性编辑、发一条消息 → 不上，普通自查即可（门槛绑放行级，不绑任务大小）。

## 一、与五姐妹的分工（先对号入座）

read 榨信息（输入侧）、search 查文献（证据侧）、think 拿决策（脑内）、write 出文本（产出侧）——四姐妹在前，**verify 是第五道关口：验交付物（出口）**。verify 的每个镜头必以 cursor-agent-team-read 深读、中途决策必过 cursor-agent-team-think，独有件是：**镜头集、修复-回归环、空轮收敛证明**。

## 二、双层结构（镜头与轮，不可混淆）

- **镜头（lens）**：一副眼镜 = 一个观察方向 + 一套查法。一轮内逐镜头轮转。
- **轮（round）**：全部镜头过一遍算一轮。第 2 轮起允许按前轮暴露**补新镜头**（补的镜头有发现 → 该轮不算空轮，正常修复重启）。
- **宁重叠，不漏**：镜头间覆盖同一区域是特性不是浪费，明令允许。
- **修复重启**：轮内任何一次修复 → 该轮不得作为空轮，收敛计数清零。

## 三、第 0 步：构角（定镜头集，先于一切实查）

构角不是拍脑袋列清单，先嵌套两个姐妹步骤，产出落盘进镜头清单：

1. **cursor-agent-team-need 读心，挖验收线**：这个产物放行给谁消费？错一次疼在哪（公开事故/返工/信誉损失）？用户嘴里的"全面检查/确保没问题"背后真正的放行标准是什么？验收线模糊就先做自答式读心——由执行者推断验收线并把推断依据落盘（消费方、错一次的代价、推断出的放行标准），仅当根本无法推断时才升级问用户（那属阻塞决策，不受"轮中途不停"约束）。镜头对着模糊标准开，轮次再多也是空转。
2. **cursor-agent-team-think 脑内会议，裁镜头集**：以三问为议题开一场快速会议——提案人列候选镜头、质询人专攻"哪个镜头缺口最可能让产物翻车"、裁判定稿；镜头取舍有分歧当场驳诘出结论，不许和稀泥。

三问（以"最想弄垮这个产物的对手"自居回答，作为脑内会议议题）：

1. **这产物放出去后，谁会第一个发现错？他怎么发现的？**——决定主力镜头：审稿人会跑代码 → 复现旅程；新用户零上下文 → 冷启动全旅程；找茬的人 → 恶意对抗。
2. **产物类型决定什么专用镜头？**——代码 → 跨平台/依赖版本/复现旅程/分叉歧义；文档 → 首读走查/陈旧引用/悬空承诺；数据表 → 跨版本对账/派生数字连锁；配置 → 分叉歧义（默认值 vs 文档声明）。
3. **我（作者/前几轮修复者）的盲区在哪？**——自己写的数字不会怀疑 → 跨版本对账；自己熟的入口路径 → 冷启动；自己没走过的错路 → 恶意对抗。

镜头基底（通用，按产物加配）：

| 镜头 | 查什么 |
|---|---|
| 冷启动全旅程 | 当作用户第一次拿到：从官方入口一步一步走到目标结果，零上下文、零假设、零私有路径 |
| 恶意对抗 | 故意走错：漏参数/错 seed/用旧版本/极端输入/跳步骤——每条错路要么被明确报错拦截，要么文档有注记，**不许静默错下去** |
| 首读走查 | 以首读者身份逐句读文档：分叉表述、陈旧引用、悬空承诺（承诺了不存在/已改名的东西） |
| 跨版本对账 | 同一事实在不同位置/版本/时间的表述与数字互相矛盾——手抄数字是重灾区 |
| 规格符合 | 对照需求/审稿意见/验收标准逐条核：每条有着落，着落可指认到具体文件/行为 |
| 分叉与歧义 | 同一目标是否存在多条可达路径（命令/脚本/文档指引），路径间结果是否一致；默认路径是否唯一且无歧义 |
| 修复回归 | 前几轮修的点在最新状态下重验：修复没被后续修复破坏、文档声明与修复后行为一致 |

## 四、标准流程

```
第0步 构角（cursor-agent-team-need 挖验收线 → cursor-agent-team-think 裁镜头集 → 落盘镜头清单）
第1轮 逐镜头实查（每镜头按 cursor-agent-team-read 全面读透：戴镜头身份多视角反复读产物，
      榨干增量才许下"无新发现"结论；每镜头落盘：查了什么 → 怎么查 → 结果）
      镜头间冲突/修复方案取舍等争议点 → cursor-agent-team-think 快速会议裁决，留痕
      发现即修（当场修+留痕），修法有备选时 cursor-agent-team-think 裁，记增量账本 + 修复台账
      轮末若有发现 → mini-need 复核：这些发现暴露了验收线的哪处误解？
      校准理解（必要时调整镜头）再进下轮——三个嵌套方法论每轮全挂：
      镜头内 cursor-agent-team-read、争议 cursor-agent-team-think、轮末 cursor-agent-team-need 复核
第2轮 同镜头集重扫 + 回归上轮全部修复点；只记增量；可补新镜头（补镜头仍走 think 裁定）
…
空轮   某轮全镜头跑完：零新发现、零新修复 → 该轮即收敛证明（必须落盘）
放行   产出放行报告
```

**每镜头的深度底线是 cursor-agent-team-read**：镜头只给了观察方向，读的深度由 cursor-agent-team-read 保证——构好该镜头的视角集（如"审稿人视角""恶意用户视角""首读者视角"）对产物反复读、轮间记增量，榨干信息才叫跑过这个镜头；单遍扫一眼下"无新发现"结论视为镜头未跑。

**收敛判据（唯一形式）：最后一次修复之后，一个完整空轮的落盘账本。**
"我觉得没问题了""应该都覆盖了""已经跑了很多轮"都不是收敛证据。空轮账本必须逐镜头列"查了什么 / 怎么查的 / 结果 = 无新发现"，**无落盘视同没跑**。只跑过一轮的产物没有资格谈收敛。

## 五、修复-回归环

1. **发现即修**：当场修掉并留痕（缺陷 → 修法 → 验证结果），不攒问题清单尾巴——本关口产放行报告，不产 inspection report。
2. **修复即重启**：收敛计数清零；空轮必须在最后一次修复之后产生。
3. **回归义务**：下一轮必须重验全部修复点；若修复改变了其他镜头的验证前提（改了默认路径、文档声明、接口行为），相关镜头整段重跑。
4. **修不动的不硬修**：确属无法当场解决的，列入放行报告的残余风险区，明示不许静默吞掉。

## 六、审计纪律（反偷懒条款）

1. **镜头不跳过、不合并**："顺带看了"不算那个镜头跑过。
2. **宁重叠不漏**：宁可两镜头重复覆盖同一区域，不许以"前面查过了"为由跳过。
3. **轮中途不停下问用户**：非阻塞决策自决（重要决策走 cursor-agent-team-think）并留痕；用户只在放行报告处做最终检查。第 0 步验收线根本无法推断时的升级提问除外（阻塞决策）。
4. **空轮不打折**：没跑满全镜头集的轮不能当空轮；空轮里新补镜头若有发现，回修复重启。
5. **每镜头产物可复现**：命令、路径、对比值全部落盘（文档/方案类产物则落盘视角集与阅读/实查记录），他人照跑能得出同样结论。

## 七、产出物（放行报告）

1. 镜头清单（构角结果）
2. 轮次 × 镜头增量账本（含每轮修复台账）
3. 空轮证明（最后一次修复之后的完整零发现轮）
4. 残余风险区（不能修 / 不必修 / 待外部决策，逐条列明）
5. 放行结论：可放行 / 附条件放行（条件是什么）/ 不放行

留痕进 CAT `ai_workspace`：放行报告写入 `<项目根>/cursor-agent-team/ai_workspace/scratchpad/verify/<产物名>-<YYYYMMDD>.md`（与 read 的 `scratchpad/reads/`、think 的 `scratchpad/thinks/` 同构）。非 CAT 项目写 `<项目根>/docs/verify/`，报告内注明留痕位置。写完必过机检：`python3 cursor-agent-team/_scripts/verify_mechanism.py verify <报告>`——首行 `VERIFY-GATE: PASS`；报告里必须有 `可放行` / `附条件放行` / `不放行` 三个词之一作为结论（写成别的说法、或只在标题里带过，机检都报「没有放行结论」）；空轮行单独一行、整行以 `→ 空轮` 结尾（例：`第 3 轮：全镜头跑满，无新发现 → 空轮`；这一行里不要带发现编号 F<n>，上一轮修过什么写在上一轮的账本里）且在最后一次修复之后（空轮后任何 `F<n>`+修 的句子都会把收敛计数清零；放行结论那一行与残余风险区里回顾上一轮修过什么不算，例如「放行结论：可放行，唯一发现 F1 已修」）。执行模板、机检认的空轮行字面形状与实测范例见 [references/execution-template.md](references/execution-template.md)。

放行报告的骨架（建文件时先照抄，再往里填；完整模板见 [references/execution-template.md](references/execution-template.md)）：

```
VERIFY-GATE: PASS

# <产物> 放行报告

## 镜头清单（第 0 步构角）
- 镜头 1：…
- 镜头 2：…

### 第 1 轮
- [镜头 1] 查了什么 → 怎么查 → 发现：无新发现 / 发现并当场修复
- 轮末判定：有修复 → 进下一轮；无修复 → 进空轮

### 第 2 轮（空轮）
- 全镜头跑满，无新发现 → 空轮

## 残余风险
- R-1 …

放行结论：可放行
```

首行是门槛行，`## 镜头清单` 这个标题原样保留（机检认的是「镜头清单」这几个字，写成「镜头：…」也认），空轮行单独一行、以 `→ 空轮` 结尾，这一行里不写发现编号 `F<n>`、不写上一轮修过什么，最后一行是放行结论三个词之一。空轮行之后不再写发现编号，也不写上一轮修过什么：回归复核无需要单独声明，要写就只写一行「回归复核：复核无残留。」，不带 F 编号。


## 八、反模式

- ❌ 单轮即放行（最大忌：一轮只算开始）
- ❌ 把"感觉查完了"当收敛证据（收敛只认空轮落盘账本）
- ❌ 镜头跳过 / 合并 / 打折（"顺带看了"≠跑过）
- ❌ 修复不回归、修复不重启计数
- ❌ 只列问题清单不修（放行关口不是检查报告）
- ❌ 残余风险不声明（静默吞掉已知缺陷）
- ❌ 中途事事问用户（把关口降级为问答；自决+留痕）
- ❌ 对日常小改动上全镜头集（成本错配：随手自查用普通检查即可，本 skill 只用于"错一次就疼"的关口场景）

## 九、五姐妹对照

| | read 读 | search 搜 | write 写 | think 思 | verify 验（本 skill） |
|---|---|---|---|---|---|
| 对象 | 已有文档 | 文献空间 | 待产文本 | 待决议题 | 已成型交付物 |
| 视角/镜头 | 提取目的 | 关键词集合 | 写法策略 | 立场席位 | 观察方向+查法 |
| 轮次 | 重读同一文档 | 重搜同一空间 | 重写同一段落 | 重辩同一议题 | 重审同一产物 |
| 收敛 | 增量信息归零 | 增量文献归零 | 增量改动归零 | 新论点归零+立场收敛 | 空轮落盘证明 |
| 产出 | 理解+行动项 | 证据+启示 | 定稿+版本档案 | 结论+理由链 | 放行报告 |
| 强制触发语 | 全面阅读 | 全面搜索 | 全面写作 | 全面思考 | 全面检查 / 万无一失 |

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
