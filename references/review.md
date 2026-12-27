# 异构盲审（RV / CR）规范

## RV 代码盲审（`scripts/review-code-codex.sh`）
- **第 1 轮（盲输入）**：只喂 `diff`、约束/协议、原始观测数据与 `G1` 摘要，**不传执行者的根因叙事**，防止锚定偏差。
- **第 2–3 轮（增量）**：只传增量 `diff` + 上一轮问题清单；最多 3 轮，超限交人工仲裁并记录备注。
- 预算门禁：先跑 `scripts/check-review-scope.sh`（默认 ≤40KB）。
- 判定：首行仅 `APPROVE` 或 `REQUEST_CHANGES`；区分 `Blocking`（崩/丢数据/安全/破约束）与 `Follow-up`；执行者须逐条核实「采纳 / 驳回 + 理由」。

## CR 视觉盲审
- 有 `H2` 预览图先跑 `P1b` 并用 `scripts/check.py h2` 校验报告新鲜且末行 `VERDICT: PASS|FAIL`。
- 遵守目标设备 `1:1` 两秒止损线，单轮最多 3 条修改单，同一底稿最多精修 2 轮。
- 若需多 Agent 并行，仅在写域互不重叠时拆分，协调成本超 25% 立即收敛回单 Agent。
