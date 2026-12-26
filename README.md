# app-delivery-framework

自包含的端到端 App / 工具 / 游戏总开发框架 Skill，独立于具体业务仓库维护。包含完整 `人 / AI / 脚本` 流程图、范围与验收规则、Bug 复现预算、多 Agent 写域隔离，以及 2 个跨平台轻量脚本。

## 目录
- `SKILL.md`：完整流程图、Fast Path / 标准 / Bug 路由与 P0 → P4 硬门禁。
- `references/task-brief-template.md`：P0 需求简报与不变量模板。
- `references/defect-and-coordination.md`：缺陷诊断预算审计 + 多 Agent 写入隔离与交接规范。
- `scripts/compose-matrix.py`：跨平台截图判空、两两像素差异断言与网格拼图（需 Pillow）。
- `scripts/review-code-codex.sh`：无状态只读跨模型代码盲审（需 Codex CLI；支持 `--include-untracked`、Blocking/Follow-up 分级）。

## 快速挂载到任意项目
**方式 1：全局挂载（推荐）**
复制到你的全局 Skills 目录（如 `~/.gemini/config/skills/` 或 `~/.codex/skills/`）。

**方式 2：项目内挂载（不混入业务代码）**
将仓库 clone 到项目 `.gitignore` 忽略的目录（例如 `vendor/app-delivery-framework-skill`），在 `.agents/skills.json` 里登记路径即可；业务仓 `AGENTS.md` 只需保留 3 行门禁指针（`G1 → CAP → RV → CR` + 禁提交 Skill 文件）。

## 可选搭配
- 视觉与美术盲审：`art-review-skill`
