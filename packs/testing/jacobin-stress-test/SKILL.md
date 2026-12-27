---
name: jacobin-stress-test
description: 独立于开发主干 P0/P0R/CAP/CR 之外的压测与混沌验证包：执行授权的负载/断连/资源/真机压力场景，产出严格分层的业务证据（business）与白名单脱敏的框架反馈草稿（skill，仅 dry-run），避免把产品或脚本缺陷误报给框架。
---

# Independent Stress & Chaos Testing

定位：可选扩展包（`packs/testing/`）。独立于开发主干运行——**不走 `P0/P0R/CAP/CR` 仪式，不改业务源码，不改框架文件，不改变开发门禁状态，不自动提交 Issue**。

- **职责分离**：产品 Bug（`product`）、压测脚本缺陷（`harness`）、未确认观察（`observation`）、框架缺口（`framework`）必须分开归属。**现有门禁全过而压测仍抓到 Bug，证明独立压测有价值，本身不构成框架缺陷。**
- **仓库只读 vs 运行态副作用**：压测必然触发运行态变化，开跑前必须明确目标环境（优先隔离端口/临时证书）、有界负载、授权故障类型与清理策略。
- **不虚标范围与倍数**：`loopback` 绝不代表 `simulator` 或 `physical_device`；禁止无同口径基线宣称提速/降耗；`n=1` 框架缺口只标 `candidate`。

## 1. 压测脚本自审清单（执行前/发现异常必查）

1. **峰值采样时机**：FD / RSS 等 `peak` 必须在并发屏障**存活期间**采样（`peak_phase: "live"`），严禁等线程池退出后补采。
2. **读循环与超时**：单次 `socket.timeout` 只是分片等待，必须按单调时钟 `deadline` 循环，不得遇首次超时提前 `break`。
3. **预热与泄漏区分**：先预热再记 `baseline`，多波次观察平台期与回落，不得把冷启动或短波次涨跌直接判为内存泄漏。
4. **偶发竞态保留**：`9/10` 等非全过结果必须保留原始计数（`attempts / passed / failed / inconclusive`），严禁靠重试变绿抹掉原失败。
5. **隔离与清理**：临时证书、随机口令、动态空闲端口、子进程 `terminate/kill` 兜底；禁止接触真实生产凭证或未经授权的在跑服务。

## 2. Result JSON v1 最小契约（业务脚本独立输出，零框架依赖）

每份 `result.json` **只描述一个环境层级**（`loopback` / `simulator` / `physical_device`）：

- 顶层必填：`schema_version: 1`、`run_id`、`target_revision`、`harness_revision`、`environment: { layer, platform, physical_devices }`、`scenarios[]`、`findings[]`。
- `scenarios[]` 必填：`id`、`workload`（对象）、`oracle`（可判定不变量）、`attempts`、`passed`、`failed`、`inconclusive`（满足 **`attempts == passed + failed + inconclusive`**）、`harness_valid`（布尔）、`evidence_path`（运行目录内相对路径，禁 `..` 与绝对路径）。
  - 选填：`latency_ms`（需含 `n` 与数值统计）、`resources[]`（含 `metric`、`unit`、`baseline`、`peak`、`final`、`peak_phase: "live" | "post_teardown"`、`settle_s`）。
  - 判定铁律：`passed + failed == 0` 或 `harness_valid == false` → **`inconclusive`**；`failed > 0` → **`fail`**（即使 999/1000 通过）；仅 `harness_valid && failed == 0 && passed > 0` 才可 **`pass`**。
- `findings[]` 必填：`scenario_id`、`kind`（`product | harness | framework | observation`）、`owner`（`business | skill | unclear`）、`severity`、`counterexample`、`evidence_path`。
  - **仅当 `kind == "framework"` 且 `owner == "skill"` 时**才可生成框架反馈草稿，并必须同时提供白名单泛化字段：`gap_slug`、`framework_ref`、`generic_gap_summary`、`generic_counterexample`、`transferable_fix`（均不含业务仓库名、路径、IP、邮箱、设备号、凭证、原始日志）。
- **选填 `detectability`（`product` 强烈建议填写）**：`"static_reviewable"`（读代码即可发现的逻辑/并发/状态守卫缺陷）或 `"runtime_only"`（仅压力/真机/时钟抖动才能暴露的问题）。只要存在 `static_reviewable` 缺陷，分流报告会自动标出修后必走「同类排查 + 异构 `RV` 代码重审 + 交叉验证」。

## 3. 框架反馈准入与防噪（三条全中才进 `skill` 草稿）

1. 明确指出框架某条现有指令、契约或通用工具的**具体遗漏或矛盾**（`framework_ref`）；
2. 给出**可复现的反例**说明该遗漏如何导致错误或误导性结论（`generic_counterexample`）；
3. 修正可**脱离具体业务代码泛化表述**（`transferable_fix`）。

- 按 `(gap_slug, owner)` 报告内去重（单报告同键最多 1 份草稿），跨运行/跨项目聚类交给现有 `pipeline/orchestrator.py retro-check`。
- 跨项目阈值建议（非统计显著性）：单项目 `n=1` 标 `candidate`；≥2 个独立项目撞到同一缺口才建议人工晋升为规则。

## 4. 离线分流脚本用法

```bash
python3 packs/testing/jacobin-stress-test/scripts/triage_stress_report.py \
  --input <run-dir>/result.json \
  --out-dir <run-dir>
```

产出两份隔离文件（**零 `--submit`，仅调用 `pipeline/report_issue.py` 的 `--dry-run` 逻辑**）：
- `business-findings.md`：兼容 `scripts/check-evidence-table.py` 的三层证据与 6 列对照表（按 `environment.layer` 如实限定验证范围，`user_verified` 恒不代填）。
- `skill-gap-drafts.txt`：仅基于白名单泛化字段生成并二次脱敏；若检出路径、IP、邮箱、Token 或可选 `--redact-term` 命中，直接**抑制该草稿并保留本地记录**。

退出码（与开发门禁解耦）：`0` = 报告校验与分流成功（**即使包含产品失败**）；`1` = 输入契约非法或隐私校验拦截/处理未完；`2` = CLI 参数错误。

## 5. 压测后修 Bug 强制重审闭环（区分静态缺陷 vs 运行态缺陷）

1. **先判可检出性**：发现 `product` 缺陷先标 `static_reviewable`（如异步回调后再记账、`didSet` 漏 `oldValue !=` 护栏、状态机缺守卫、职责混用）还是 `runtime_only`（如定时器抖动、真实蓝牙/后台预算、内存分布）。
2. **`static_reviewable` 禁止只打补丁草草收口**：
   - 修根因前先扫同文件/同模块的**同类代码模式**（防止修 1 处漏 3 处）；
   - 修复后必须重跑 **`G1` + 原先挂掉的压测用例**；
   - **强制重新触发一轮独立异构模型代码盲审（`RV`）并交叉验证**（用与写代码不同的只读模型重审修复 `diff`，核实是否消除根因且未引入新竞态）；
   - 若同类静态缺陷连续多次穿透前期 `RV`，再用 `report_issue.py --dry-run` 记 `skill` 候选去强化 `pipeline/cards/reviewer.md`。

