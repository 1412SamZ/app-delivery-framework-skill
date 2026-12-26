# app-delivery-framework

自包含的端到端 App / 工具 / 游戏总开发框架 Skill，独立于具体业务仓库维护。包含完整 `人 / AI / 脚本` 流程图、范围与验收规则、Bug 复现预算、多 Agent 写域隔离，以及 2 个跨平台轻量脚本。

## 目录
- `SKILL.md`：完整流程图、Fast Path / 标准 / Bug 路由与 P0 → P4 硬门禁。
- `references/task-brief-template.md`：P0 需求简报与不变量模板。
- `references/defect-and-coordination.md`：缺陷诊断预算审计 + 多 Agent 写入隔离与交接规范。
- `scripts/compose-matrix.py`：跨平台截图判空、两两像素差异断言与网格拼图（需 Pillow）。
- `scripts/review-code-codex.sh`：无状态只读跨模型代码盲审（需 Codex CLI；支持 `--include-untracked`、Blocking/Follow-up 分级）。

## 来源说明（如实记录）
- 流程主干沉淀自一次实际 Watch/iOS/macOS App 开发与视觉交付实践；其中范围澄清、可行性预检、三层验收、Bug 复现预算、多 Agent 写域隔离等通用工程规则源自早期工程协作底座（`1412SamZ/jacobin` `v0.6.0`），移除重型 SQLite 队列/巡检调度器后整合为本仓库。
- **运行时零外部依赖**：本 Skill 不依赖、也不要求安装原底座仓库。

## 验证状态（诚实分层）
| 模块 | 当前状态 | 证据 / 说明 |
| --- | --- | --- |
| `scripts/compose-matrix.py` | `runtime_verified` | 已用真实 Watch 46mm 四张截图实跑 `880×1140` 拼图与 `mean_diff` 断言，重复图拦截测试通过 |
| `scripts/review-code-codex.sh` | `artifact_verified` | `bash -n` 与空 diff 拦截通过；待下次真实需求首次直调 Codex CLI 验证 |
| 整包 Skill（从 P0 到 P4 跑新需求） | `needs_measurement` | 各项方法已在业务实践中逐一验证，但独立打包后尚未在新项目中完整走完一轮 |

## 快速挂载到任意项目
**方式 1：全局挂载（推荐）**
复制到你的全局 Skills 目录（如 `~/.gemini/config/skills/` 或 `~/.codex/skills/`）。

**方式 2：项目内挂载（不混入业务代码）**
将仓库 clone 到项目 `.gitignore` 忽略的目录（例如 `vendor/app-delivery-framework-skill`），在 `.agents/skills.json` 里登记路径即可；业务仓 `AGENTS.md` 只需保留 3 行门禁指针（`G1 → CAP → RV → CR` + 禁提交 Skill 文件）。

## 可选搭配
- 视觉与美术盲审：`art-review-skill`
