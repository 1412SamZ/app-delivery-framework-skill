---
name: app-delivery-framework
description: 精简版端到端 App 开发框架：按 L0/L1/L2 风险分级，覆盖 P0 简报、证据纪律、压测自检、异构盲审与三层验收。
---

# App Delivery Framework

## 风险分级（取代全量跑满）
- **L0 文案/纯 UI 微调**：仅 `G1`（有预览图时加 `P1b → H2`）。
- **L1 单模块逻辑**：`G1` + 受影响测试 + `RV` 1 轮。
- **L2 协议/状态机/生命周期/安全**：`P0R`（≤16KB 简报，空目录盲审）+ `H1` + `G1` + 压测 + `RV` ≤3 轮 + `CR`。

## 流程与门禁
`P0 对齐`（[brief.md](references/brief.md)）→ 高影响默认值停 `H1` → 视觉草稿走 `P1b → H2` → `P2` 最小实现（附确定性调试快照，禁后台竞态）→ `P3`：`G1`（编译/单测/隐私）→ `CAP`（`compose-matrix.py`）→ `RV`（[review.md](references/review.md)）→ `CR` → `P4` 分离提交与真机收口。

领域按需加载：[defect.md](references/defect.md) · [stress.md](packs/stress.md) · [connectivity.md](packs/connectivity.md)。

## 铁律
1. **先查证再定性**：资源异常至少观察 65s、2 次 heap 采样、1 组对照实验后再定为缺陷并改业务代码。
2. **撤回要彻底**：结论推翻时同轮将旧报告/JSON 标失效，禁只口头更正。
3. **先验证测试工具**：压测脚本先过 ≤10s 自检；基础设施连续失败 2 次即停全量重跑。
4. **常驻回归测试**：每个确认的产品缺陷至少补 1 个入仓测试，禁留 scratch。
5. **同版本终验**：中间轮仅跑受影响测试；终验在同一二进制上跑 `G1` 与原压测用例。
6. **状态三段推演**：涉上限/计数器先列「输入 → 存储 → 递增」边界。

## P0 与证据约束
- 必含：`可行性前置检查`、`方法偏差记录`（指定→实际→原因→是否改变验收）、`confirmed/proposed/assumed/unknown/not_applicable` 与 `attribution_unclear` 标注；缺基线记 `unknown`，`proxy` 指标禁充高层通过。
- 三层证据（`overall` 取最低层）：`artifact_verified`（代码/构建/单测）｜`runtime_verified`（设备/模拟器/集成）｜`user_verified`（真机核心任务）。
- 新会话启动默认只读 ≤12KB，`AI_DEV_LOG` 活跃区 ≤8KB（超限归档），单任务 1 份权威摘要，`.test-artifacts/` 按任务建子目录 7 天归档。
- 业务仓 commit 严禁混入 `AGENTS.md`、Skill、Team ID/UDID/密钥；未获指令禁自动 `push/merge`。
