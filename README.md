# app-delivery-framework

端到端的 App / 工具 / 游戏总开发框架 Skill，独立于具体业务仓库维护。

## 依赖关系（外部引入，不复制源码）
- **工程协作与代码盲审底座**：`1412SamZ/jacobin`（`scope` / `acceptance` / `defect` + `codex_reviewer.sh`）
- **美术与视觉盲审 Skill**：`art-review-skill`（`art-rubric.md` + `review-visual-codex.sh`）

## 目录
- `SKILL.md`：P0 → P4 总流程与四重硬门禁编排。
- `references/task-brief-template.md`：P0 需求简报模板。

## 原则
- 业务仓只留业务代码、资产与平台专用 `CAP` 适配器；本 Skill、`jacobin`、`art-review-skill` 各自独立版本化与提交。
- 对上游底座的能力缺口通过提 Issue 反馈，不强行在业务仓里耦合魔改。
