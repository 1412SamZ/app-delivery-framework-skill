# app-delivery-framework

一站式端到端 App / 工具 / 游戏总开发框架 Skill，独立于具体业务仓库维护。同时包含：
1. 轻量的 **P0 → P4 对话式交付主干**（含 `人 / AI / 脚本` 流程图、`compose-matrix.py` 拼图与像素差异门禁、`review-code-codex.sh` 无状态跨模型盲审）；
2. 全量并入的 **`jacobin v0.6.0`（`aa8688f`）自动化与协作套件**（`pipeline/`、`skills/`、`packs/`、`tests/`、`scripts/check_skills.py`、CI workflow）。

## 目录
- `SKILL.md`：完整流程图、快速通道 / 标准 / Bug 路由与 P0 → P4 硬门禁（含 P4 可选 PR 自动化入口）。
- `references/`：`task-brief-template.md`、`defect-and-coordination.md`。
- `scripts/`：
  - `compose-matrix.py`：跨平台截图判空、两两像素差异断言与网格拼图（需 Pillow）。
  - `review-code-codex.sh`：无状态只读跨模型代码盲审（空目录隔离防扫全仓、支持 `--include-untracked` 与阻塞项/后续备注分级）。
  - `review-plan-codex.sh`：空目录隔离、上下文瘦身的 `P0R` 方案盲审（默认 `16KB` 简报上限，按风险 1 轮触发）。
  - `check-p0-brief.py`：`P0/H1` 简报必填项守门与 `P0R`/领域包风险路由（0 Token）。
  - `check-h2-ready.py`：`H2` 交图前校验 `P1b` 报告存在、末行 `VERDICT: PASS|FAIL` 合法且不早于预览图（0 Token）。
  - `check-review-scope.sh`：`RV` 前 diff 字节预算检查与领域审查包提示（0 Token）。
  - `check-evidence-table.py`：`P4` 三层证据一致性（防 `overall` 虚标）、6 列对照表与基础敏感信息检查（0 Token）。
  - `check_skills.py`：7 个核心 Skill + 2 个扩展包的静态门禁（35KB 体积预算 / 护栏 / 链接 / golden schema）。
- `pipeline/`：`orchestrator.py`（SQLite 队列、`worktree` 隔离、`run-batch`、`poll-gh` 自动开 Draft PR、`review-diff`、`retro-check`）、`report_issue.py`、`default-reviewers.json`、`cards/`、`wrappers/`（2 Worker + 5 Reviewer）。用法见 [pipeline/README.md](pipeline/README.md)。
- `skills/`：全套 7 个核心手册（`jacobin`、`scope`、`acceptance`、`defect`、`coordination`、`methodology`、`upgrader`）。
- `packs/`：`connectivity`、`android-automotive` 扩展包。
- `tests/`：30 项单测（`test_learning.py`、`test_pipeline.py`）与 golden cases。

## 设计心法（何时用脚本卡流程）
- **大模型会忘、会飘、估不准的确定性必做项，优先强行用脚本卡住**（如简报缺项、diff 字节预算、敏感信息、三层证据一致性、拼图与像素差异），0 Token 且每次结果 100% 一致。
- **脚本只做简单有效的通用检查**：如果一个脚本覆盖不了常见例外、误报多、甚至会拖慢或误拦正常流程（起反作用），宁可删掉或降级为提示，不要为了“自动化”硬写脆脚本。
- **业务专用脚本留业务仓**：如特定 App 的 `H2` 预览图合成脚本，不混入本通用 Skill 仓。
- **异构评审严格控上下文**：`P0R` / `RV` 只喂本需求相关切片（禁扫全仓），宁可接受模型因局部视角少做全局建议；且不盲从评审结论，Worker 须逐条核实后标「采纳 / 驳回 + 理由」。

## 来源说明（如实记录）
- 2026-12-27 全量从 `1412SamZ/jacobin`（`aa8688f`，`v0.6.0`）同步 `pipeline/`、`skills/`、`packs/`、`tests/`、`scripts/check_skills.py` 与 `.github/workflows/check-skills.yml`，叠加本仓原有 P0→P4 交付主干与 `compose-matrix.py` / `review-code-codex.sh`。
- 已知上游 `pipeline/orchestrator.py` 现状（详见原仓库 Issues `#8/#9/#10`）：`review-diff` 默认不扫未跟踪新文件且默认 `reviewer_card` 指向目标业务仓；`orchestrator.py` 暂未内置多模态截图附件；无状态 `codex_reviewer.sh` 暂未内置阻塞项/后续备注分级。日常交互式开发优先用本仓 `scripts/review-code-codex.sh` + `art-review-skill`；需要后台 Issue 巡检 / 草稿 PR / `worktree` 并发时用 `pipeline/orchestrator.py`。

## 验证状态（诚实分层）
| 模块 | 当前状态 | 证据 / 说明 |
| --- | --- | --- |
| `scripts/check_skills.py` | `artifact_verified` | `G1=PASS`（`core_skills=7 packs=2 links=26 py=11 core_md=28784B/35000B`） |
| `tests/`（30 项单测） | `artifact_verified` | `python3 -B -m unittest discover -s tests -v` → `Ran 30 tests in 28.957s · OK` |
| `scripts/compose-matrix.py` | `runtime_verified` | 已用真实 Watch 46mm 四张截图实跑 `880×1140` 拼图与 `mean_diff` 断言，重复图拦截通过 |
| `scripts/review-code-codex.sh` | `artifact_verified` | `bash -n` 与空 diff 拦截通过；待下次真实需求首次直调验证 |
| 整包 `poll-gh` / Draft PR / `retro-check` 真实 GitHub 跑通 | `needs_measurement` | 单测 mock 已过；尚未对真实业务仓执行 `--execute --open-draft-pr` |

## 快速挂载到任意项目
**方式 1：全局挂载（推荐）**
复制到你的全局 Skills 目录（如 `~/.gemini/config/skills/` 或 `~/.codex/skills/`）。

**方式 2：项目内挂载（不混入业务代码）**
将仓库 clone 到项目 `.gitignore` 忽略的目录，在 `.agents/skills.json` 里登记路径即可；业务仓 `AGENTS.md` 只需保留 3 行门禁指针。

## 可选搭配
- 视觉与美术盲审：`art-review-skill`
