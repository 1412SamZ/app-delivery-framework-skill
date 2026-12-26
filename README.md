# app-delivery-framework

自包含的端到端 App / 工具 / 游戏总开发框架 Skill，独立于具体业务仓库维护。已将范围内最有用的交付约束（范围/可行性预检、三层验收、Bug 复现预算与根因审计、多 Agent 写入隔离与盲审交接）直接融为一体，零重型外部调度器依赖。

## 目录
- `SKILL.md`：Fast Path / 标准 / Bug 路由与 P0 → P4 硬门禁主干。
- `references/task-brief-template.md`：P0 需求简报与不变量模板。
- `references/defect-and-coordination.md`：缺陷诊断预算审计 + 多 Agent 写入隔离与交接规范。

## 可选搭配
- 视觉与美术盲审：`art-review-skill`
- 跨模型代码盲审（`RV`）：任意只读跨模型 CLI 审查器（如 Codex CLI）
