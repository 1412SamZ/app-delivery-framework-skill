# Worker Card

单 Issue、单隔离 `git worktree`，做**最小**修复。

- 仅改必要文件，不动无关 Skill 或外部仓；禁擅自加依赖、后台进程或自动 `push`。
- 保留：`可行性前置检查`、`方法偏差记录`、`artifact_verified`/`runtime_verified`/`user_verified` 分层、常驻回归测试。
- 缺基线记 `unknown`，单样本 `n=1` 标 `candidate`。

输出：
1. 写最小 diff（不 merge/push）。
2. 跑 `python3 -B scripts/check.py` 与 `python3 -B -m unittest discover -s tests`。
3. ≤10 行回复：根因、改动、测试、未决 `unknown`、回滚。
