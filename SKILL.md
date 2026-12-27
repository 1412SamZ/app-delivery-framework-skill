---
name: app-delivery-framework
description: 自包含的端到端 App / 小工具 / 游戏总开发框架 Skill：融合范围澄清、可行性预检、三层验收、Bug 复现预算与根因审计、多 Agent 写入隔离与盲审交接，自带通用拼图/像素差异门禁脚本与跨模型代码盲审脚本，编排「P0 对齐 → P1 探索精修 → P2 最小闭环 → P3 四重硬门禁（G1 → CAP → RV → CR）→ P4 分离提交与真机收口」。视觉评测可搭配 `art-review-skill`。
---

# App Delivery Framework（总 App 开发框架 Skill）

一套自包含的交付主干：把需求不跑偏、Bug 不瞎修、多 Agent 不打架、验收不作弊、业务与 Skill 不混仓，收进同一套可直接执行的流程与轻量脚本。

## 完整工作框架图（标明 人 / AI / 脚本 与返工回路）

```mermaid
flowchart TD
    H0["[人] 提出需求 / 报 Bug"] --> P0["[AI] P0 对齐需求与验收契约\n(目标 / 必须保留 / 明确不做 / 不变量 / 预检)"]
    P0 --> P0R["[AI 异构只读 · 按需] P0R 方案盲审\n(跨端协议/状态机/生命周期/契约风险 → 1轮)"]
    P0R --> H1{"[人] 高影响语义确认\n(默认规则 / 连接模式 / 发布边界)"}
    H1 -- "有歧义" --> P0
    H1 -- "确认" --> P1["[AI/工具] P1a 生成前定规格 + 出草稿\n(美术/UI先按 art-review-skill 定规格 → 候选/精修≤2轮)"]
    P1 --> P1R["[AI 异构只读] P1b 草稿看图盲审\n(art-review-skill · 仅审预览图 · ≤2轮)"]
    P1R -- "FAIL (≤2轮)" --> P1
    P1R -- "PASS / 无预览图跳过" --> H2{"[人] 选定方向/草稿定稿\n(参考锚点默认不带)"}
    H2 -- "不满意" --> P1
    H2 -- "定稿" --> P2["[AI Worker] P2 最小闭环开发\n(手术刀修改 + 独立确定性 fixture + 构造校验)"]

    P2 --> G1["[脚本 · 0 Token] G1 确定性门禁\n(构建 / 单测 / 资产断言 / 隐私扫描)"]
    G1 -- "FAIL" --> P2

    G1 -- "PASS" --> CAP["[脚本 · 0 Token] CAP 逐态截图矩阵\n(自动安装 + 闪屏重试 + scripts/compose-matrix.py 判空与像素差异)"]
    CAP -- "FAIL / 空白 / 未变化" --> P2

    CAP -- "PASS" --> RV["[AI 异构只读] RV 跨模型代码盲审\n(scripts/review-code-codex.sh · 核验前置P0/H1确认+diff+G1)"]
    RV -- "阻塞项 (打回≤2次)" --> P2
    RV -- "第3轮仍未清" --> H3["[人] 仲裁止损 / 记备注"]

    RV -- "通过" --> CR["[AI 异构只读] CR 跨模型看图盲审\n(art-review-skill · 上3问下4检 · 2秒止损)"]
    CR -- "FAIL (最多精修2轮)" --> P2

    CR -- "PASS" --> P4["[脚本+AI] P4 分离提交与推真机\n(仅 commit 业务仓 · 三层证据对照表)"]
    H3 --> P4
    P4 --> H4["[人] 真机验收 (user_verified)\n(分辨率 / 配色 / 手感 / 续航)"]
```

> 图例：`[人]` 只在方向、语义与真机体验拍板；`[脚本]` 负责确定性验证与防作弊（0 Token）；`[AI Worker]` 写代码与改图；`[AI 异构只读]` 只挑刺不改代码。

## 路由（先选轻重）
- **快速通道（单人 / 0→1 / 小而可逆 / 非 Bug / 无密钥或外部发布）**：填一页 [P0 简报](references/task-brief-template.md) → 最多 1 轮（≤3 个阻塞问）→ 直接实现 → 分层验收。**仍不可跳过**：可行性预检、方法偏差记录、三层证据分层。
- **标准需求**：`P0 → P1 → P2 → P3 → P4`。
- **Bug / 回归 / 偶现**：`P0` 定影响范围 → 读 [缺陷与多 Agent 规范](references/defect-and-coordination.md#1-bug--回归--偶现硬规则)（先冻复现预算与停止线，未复现不得称已修）→ 修复 → 直接验证 + 回归 + 新问题护栏。

## 各阶段关键护栏

### P0 · 对齐需求与验收契约
- 使用 [references/task-brief-template.md](references/task-brief-template.md) 写清：`目标原文` / `必须保留` / `明确不做` / `关键开关与默认规则` / `不变量与反例` / `参考锚点（默认留空）` / `必跑门禁`。
- **高影响默认值必停 `H1`（禁止先斩后奏）**：凡涉及连接生命周期（单次拉取 vs 持续流式推送）、后台保活窗口、断开时机、权限/发布边界等默认行为，**动工前必须停下经用户确认（`H1`）**，不得在收尾总结里补贴 `P0`。
- **`P0R` 异构方案盲审（按改动风险触发，1 轮只读，严格瘦身上下文）**：小改/纯 UI/纯文案跳过；涉及**跨端协议、状态机、后台生命周期、数据契约或安全边界**时，调用 **[scripts/review-plan-codex.sh](scripts/review-plan-codex.sh)**（空目录隔离 + `16KB` 简报上限 + `--ephemeral -s read-only`，仅传本需求相关简报，**禁扫全仓**），重点查死锁/写盘/节拍冲突/OS 边界误判；修正后再交 `H1` 拍板。
- **异构评审上下文瘦身与独立判断红线（`P0R` / `RV` / `CR` 通用）**：优先控 Token，只喂评审直接相关的小切片（精简简报 / 目标 `diff` / `G1` 摘要），**允许盲审模型因未读全仓而少做全局建议，严禁让其每次通读整个仓库**；**不得盲从异构模型建议**——Worker 须逐条核实事实与性价比，明确标「采纳 / 驳回 + 理由」。
- **问题/修复/评审汇报标题**：每次输出评审结论、修改或修复汇报时，开头先写一条**中等长度的周报式标题**（点明对象 + 动作 + 解决的问题或结果），让团队同事一眼看懂。
- **可行性前置检查**：涉及平台/硬件/外部服务/许可证时先核查工具链、权限、依赖与许可证（`available / blocked / unknown`）。
- **方法偏差记录**：偏离用户点名方案时，写清 `指定 → 实际 → 原因 → 是否改变验收`，不得偷换。
- **事实与假设标清楚**：显式标 `confirmed / proposed / assumed / unknown / not_applicable`；缺基线/分母记 `unknown`（不是 `0`）。

### P1 · 设计与资产（美术/UI 双段调用 `art-review-skill`）
- 两条路线选一：① 复用合规开源资产（保留原 License）；② AI 生图/自绘草稿探索（先 1 张试能力 → 再出候选选型 → 最多精修 2 轮）。
- **参考锚点默认不带**：只有用户本次明确指定参考图才传入。
- **`P1a` 生成前（定规格）**：凡会产出 `H2` 预览图（像素画、角色、图标、UI/HUD 或新子页面），动笔前先读 `art-review-skill` 的 `references/art-rubric.md`，写出规格与负面约束清单（纯 UI 布局/状态草稿明确跳过不适用的像素 §2.1 条款，聚焦分组误读、对比度、拥挤度和安全区）。
- **`P1b` 生成后（草稿盲审，早于 `H2` 与 `P2`）**：**只要产出了给用户 `H2` 拍板的预览图，一律必跑 `review-visual-codex.sh`**（`--matrix <预览图> --requirements '<P1a 规格>' --out <p1b.txt>`，≤2 轮精修），可用 `scripts/check-h2-ready.py` 校验报告新鲜且末行可解析，并逐条核实建议（「采纳 / 驳回 + 理由」）后再交 `H2`；**不出预览图的小改（文案/标准开关/微调）跳过 `P1b`，统一留到 `P3` `CR` 审真截帧**。*(注：当前脚本仅直连 `Codex CLI`，暂不扩展多看图后端；若当前 `Worker` 与 `Codex` 异构则直接可用。)*

### P2 · 开发、最小闭环与多 Agent 协作
- 最简实现优先，手术刀式修改，不动无关代码；默认新增依赖为 `0`（例外须说明原因、影响与回滚方式并获确认）。
- **凡涉及 UI/状态验收，必须内置独立的确定性调试快照（fixture）**，并在该模式下关闭实时推送/网络竞态（防后台消息覆盖截图现场）。
- 用强校验/构造器保护不变量（网格尺寸校验、类型隔离、空底包回退），不靠口头约定。
- 需要拆多个 Agent 并行时，严格遵守 [references/defect-and-coordination.md](references/defect-and-coordination.md#2-多-agent-协作与交接边界)（默认单 Agent、写域互不重叠、盲审交接、25% 协调止损线）。

### P3 · 四重硬门禁（顺序执行，修完必重跑受影响门禁）
1. **`G1` 确定性门禁（0 AI 成本）**：构建、单测、资产/契约硬断言、敏感信息检查。**编不过直接停，不烧盲审 Token。**
2. **`CAP` 逐态截图矩阵（0 AI 成本）**：
   - 项目自备平台抓图脚本（自动探测设备、仅删本脚本已知文件、预检依赖与必需资产、按 ID 查索引、闪屏自动重试）；
   - 后半段直接调用自带通用工具 **[scripts/compose-matrix.py](scripts/compose-matrix.py)** 完成判空、两两像素差异断言与带标题网格拼图：
     ```bash
     python3 scripts/compose-matrix.py --spec ui-matrix-spec.json
     ```
3. **`RV` 跨模型只读代码盲审**：
   - 直接调用自带脚本 **[scripts/review-code-codex.sh](scripts/review-code-codex.sh)**（支持 `--base-ref HEAD --include-untracked` 或 `--diff-file`，区分 `阻塞项` 与 `后续备注`，支持 `--round` / `--prev-findings-file`）：
     ```bash
     ./scripts/review-code-codex.sh --title "<标题>" --base-ref HEAD --include-untracked --g1-file g1.txt
     ```
   - Worker 改代码，Reviewer 不改代码；**硬上限 3 轮**（最多打回 2 次），止损后把未改备注诚实列出。
4. **`CR` 跨模型看图盲审（接入 `art-review-skill`）**：
   - 传截图矩阵 + `必须保留`，严格校验末行 `VERDICT: PASS|FAIL`；
   - 遵守目标设备 `1:1` 两秒止损线、最多 3 条修改单、同一底稿最多精修 2 轮。

### P4 · 三层验收、分离提交、可选 PR 自动化与真机收口
- **三层证据门槛（`overall` 取最低层，严禁拿低层或代理指标冒充高层 `passed`）**：
  - `artifact_verified`：源码、单测、构建或静态契约已验证；
  - `runtime_verified`：目标设备/模拟器、真实部署或集成链路已运行；
  - `user_verified`：用户在约定场景完成核心任务确认。
- **问题归属分流**：业务代码/UI/配置缺陷 → 只进业务仓；流程/规则/门禁缺口 → 只进对应 Skill 仓；归属不清先最小取证，仍不清标 `blocked`。
- **仓分离提交红线**：业务 commit 只 stage 产品代码、资源、工程和平台 `CAP` 脚本；严禁把 `AGENTS.md`、Skill 文件、个人 Team ID / UDID / 邮箱 / 密钥提交进业务仓（真机签名用构建参数覆盖，不污染工程文件）。
- **可选 PR 自动化流水线（`pipeline/`）**：需要后台队列、多 Worker `git worktree` 并行、Issue 巡检自动提 Draft PR 或阈值复盘时，直接调用 [pipeline/orchestrator.py](pipeline/orchestrator.py)（详见 [pipeline/README.md](pipeline/README.md)）：
  - `enqueue-gh <num>` / `run` / `run-batch --max-workers N`（SQLite 状态机 + 查重 + WIP 上限 + 最多打回 2 轮）；
  - `poll-gh --repo <dir> --worktree-root <tmp> --label auto`（默认 dry-run，加 `--execute --open-draft-pr` 才自动开 Draft PR，**绝不自动 Merge**）；
  - `retro-check --sync-pr-states`（纯 SQL 门槛检查，达标才唤醒复盘）。
- **收尾对照表**：`规则 | 实测值与单位 | 条件与样本 | 证据位置 | pass/fail/unverified | 剩余不确定与最便宜下一步`。
- 推真机确认真实分辨率、配色与交互手感；**未经明确指令不自动 `git push` 或自动 merge**。

## 配套资产
- [references/task-brief-template.md](references/task-brief-template.md)：P0 任务简报与不变量模板。
- [references/defect-and-coordination.md](references/defect-and-coordination.md)：Bug 复现预算/根因审计 + 多 Agent 协作与交接边界。
- [scripts/compose-matrix.py](scripts/compose-matrix.py)：通用 UI 截图矩阵拼图 + 判空 + 像素差异断言脚本。
- [scripts/review-code-codex.sh](scripts/review-code-codex.sh)：通用跨模型只读代码盲审脚本（含未提交/新增文件支持与阻塞项/后续备注分级）。
- [scripts/review-plan-codex.sh](scripts/review-plan-codex.sh)：空目录隔离、上下文瘦身的 `P0R` 方案盲审脚本（默认上限 `16KB`，禁扫全仓）。
- [scripts/check-p0-brief.py](scripts/check-p0-brief.py)：`P0/H1` 简报必填项守门与 `P0R`/领域包风险路由脚本（0 Token）。
- [scripts/check-h2-ready.py](scripts/check-h2-ready.py)：`H2` 交图前 0 Token 校验（确认 `P1b` 报告存在、末行合法且不早于预览图）。
- [scripts/check-review-scope.sh](scripts/check-review-scope.sh)：`RV` 前 diff 字节预算检查与领域审查包提示脚本（0 Token）。
- [scripts/check-evidence-table.py](scripts/check-evidence-table.py)：`P4` 三层证据一致性（防 `overall` 虚标）、6 列对照表与基础敏感信息检查脚本（0 Token）。
- [pipeline/](pipeline/README.md)：完整自动化流水线（SQLite 队列、`poll-gh`、Draft PR、`worktree` 并行、`retro-check`、多模型 wrappers）。
- `skills/`（7 个核心手册）& `packs/`（`connectivity`、`android-automotive` 扩展包）& `scripts/check_skills.py`（核心 35KB 体积与护栏门禁）。
