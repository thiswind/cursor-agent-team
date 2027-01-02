# 日常使用能核实什么

2027-01-02 核对已有记录。正式支持 Trae CN 和 Claude Code。Cursor 与 WorkBuddy 的适配仍属实验性。这里没有本轮真机结果。

## 已有证据和空白

| 问题 | 证据 | 尚未证实 |
|---|---|---|
| [#9 的 /workflow](https://github.com/thiswind/cursor-agent-team/issues/9) | TRAE 在 [2026-08-29](https://github.com/thiswind/cursor-agent-team/issues/9#issuecomment-5461368306) 和 [09-07](https://github.com/thiswind/cursor-agent-team/issues/9#issuecomment-5573161151) 有并行只读任务、隔离和结构化回执记录。后一次早于三路上限。 | [最后一次状态说明](https://github.com/thiswind/cursor-agent-team/issues/9#issuecomment-7515793574)仍缺 Claude Code 和 Cursor 上的命令执行记录。三路满载后的排队补位、TRAE 串行降级均待观察。 |
| 宿主原生能力 | [#3](https://github.com/thiswind/cursor-agent-team/issues/3) 有 Claude Code 2.1.150 后台任务、[Cursor 3.8.11](https://github.com/thiswind/cursor-agent-team/issues/3#issuecomment-4748504438) 和 [TRAE SOLO](https://github.com/thiswind/cursor-agent-team/issues/3#issuecomment-4748478933) 的原生工具记录。 | 这些记录早于命令发布。[#6](https://github.com/thiswind/cursor-agent-team/issues/6) 已关闭，不能据此勾掉 #9。 |
| 两层安装和冷启动 | [变更记录](../CHANGELOG.md) 的 2.6.0 记录了两层技能材料走查。3.0.0 记录了 Trae CLI 一轮真实使用，Claude Code 同轮结果未采信。提交 `1c11d46` 另有 Claude Code 2.1.358 的安装层问题。 | 不能从安装目录名推断运行宿主或模型。新文本下 Claude Code 的完整接力、当前版本跨宿主读回和跨模型交接仍待日常样本。 |
| 跨模型 | 2026-08-21 的历史协议实验批次 `run_20260821_151442` 有 gpt-5-nano、gemini-3.6-flash、deepseek-v4-flash 和 qwen3.5-flash 的逐次调用记录。2026-10-27 的历史验收纪要 `round_20261027d` 另记 Claude Code 搭配 glm-5.3，曾有声称写入却未落盘的案例。 | 前者使用统一实验程序，后者是旧版受限工具环境。原始材料未随产品分发。没有本版同项目换模型后成功接力的结论。 |
| [#17 的深度笔记](https://github.com/thiswind/cursor-agent-team/issues/17) | 原报告来自 v2.5.15 普通目录。现有网关和收尾都写主线 `ai_workspace/notes/` 或本分叉的 `notes/`。本批修正残留提示，默认保护各层笔记，旧文件保留原处。 | 这是源码核对。新装与保留旧笔记升级之后，在实际宿主上复读、确认所属仓和提交范围仍待记录。 |

## 顺手留证

正常任务恰好涉及这些路径时，沿用收尾的 `--note`。按下行选填，未知写「未知」，未发生写「未观察」，失败也留。不要为补栏位额外派活。只记脱敏指针，不放凭据、原始对话和私人路径。

```text
日期 / 产品提交 / 安装形态 / 宿主与版本 / 模型原名 / 任务或计划号 / 实际观察 / 证据路径或提交 / 未验证项
```

- **交接**。第一轮指明一项决定、一个未决问题和下一步的原文位置。下次自然换会话、模型或宿主后，记录两端、实际取到的摘要来源、与原文相符或相悖的地方、是否需要人工补充。用 `git show --name-only <提交>` 核对上一轮，区分宿主仓、子仓和仅落盘。记录旧笔记是否原位可读。
- **调度**。实际使用 `/workflow` 时，记计划、调度工具、有效上限、各任务开始和结束时刻、文件边界、返回顺序和四字段完整性，注明编排者核实过的产物。有排队时记第一个空位和补位时间。有降级时记原因和串行次序。多个回执不能单独证明同时运行。
- **判断**。把终端或宿主事件、文件和提交当证据。口头自报、离线检查和命令文件存在只说明各自看到的部分。缺少时间线、看不到上下文隔离或无权读取原文时，保留未知。
