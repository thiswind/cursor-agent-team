# 灵感卡（inspiration_capital）

这里是灵感卡：看到有意思的东西就记一张，没主意的时候随机抽几张。本文件的路径都相对 `ai_workspace/inspiration_capital/`。

- 建卡：`python3 cursor-agent-team/ai_workspace/inspiration_capital/scripts/create_card.py --source <来源> --trigger <触发点>`
- 抽卡：`python3 cursor-agent-team/ai_workspace/inspiration_capital/scripts/draw_cards.py --count <张数>`（不给时是 3）

两个脚本都从自己所在的位置去找 `cards/`，在哪个目录运行都一样；也可以用 `--cards-dir` 另指一个目录。

一张卡一个文件，放在 `cards/`，文件名是 `<YYYYMMDD>_<HHMMSS>_<序号>.md`。脚本只写好头部和两处留白，内容要自己填。新装的宿主里只有一张示例卡，所以第一次抽只会抽到它。`cards/` 不入库。

**Last Updated**: 2027-01-01
