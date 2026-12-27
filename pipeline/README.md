# Pipeline（可选后台流水线）

SQLite 状态机驱动 `enqueue → G1 → worktree → 异构 RV(≤3轮) → Draft PR`（绝不自动 Merge）。

- 入口：`python3 -B pipeline/orchestrator.py --help`
- 常用：`enqueue-gh <num>` / `run` / `run-batch --max-workers N` / `poll-gh --label auto` / `retro-check --sync-pr-states`
- 角色卡：`pipeline/cards/`（`worker.md` · `reviewer.md` · `tester.md`）
- 默认 G1：`python3 -B scripts/check.py`
