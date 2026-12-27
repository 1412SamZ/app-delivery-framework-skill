# app-delivery-framework-skill

精简版端到端 App 开发框架（总文档 ≤15.5KB）。入口：[SKILL.md](SKILL.md)。

## 目录
- `references/`：`brief.md` · `defect.md` · `review.md`
- `packs/`：`stress.md` · `connectivity.md`
- `pipeline/`：可选队列与自动 PR 流水线，详见 [pipeline/README.md](pipeline/README.md)

## 脚本
- `scripts/check.py`：统一 0-token 门禁（`repo` 默认 ｜ `brief` ｜ `h2` ｜ `evidence`）
- `scripts/check-review-scope.sh`：`RV` diff 字节预算与领域路由
- `scripts/review-code-codex.sh` / `review-plan-codex.sh`：异构只读盲审
- `scripts/compose-matrix.py`：截图矩阵判空、像素差异与拼图
- `scripts/triage_stress_report.py`：压测 `Result JSON v1` 离线分流
