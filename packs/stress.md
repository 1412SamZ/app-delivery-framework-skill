# 独立压测与混沌验证包

独立于开发主干运行：**禁改业务源码、禁改框架文件、禁自动提 Issue**。

## 脚本自检（开跑前）
1. 隔离端口（避开 `EADDRINUSE` TOCTOU 重试后同步 `srv.port`）、临时自签证书与随机口令、退出必清理。
2. ≤10s 自检：确认目标进程/schema/权限真实生效，严禁用优化构建会剥离的 `assert` 做副作用。
3. `FD/RSS` 峰值须在并发屏障存活期采样（`peak_phase: "live"`）；读循环按单调时钟 `deadline`；基础设施连续失败 2 次即停全量重跑。

## 输出与分流
- 压测脚本**直接产出 `Result JSON v1`**（每份仅 1 个环境层：`loopback | simulator | physical_device`），禁再写手工转换器。
- 必填：`schema_version:1`、`run_id`、`target_revision`、`environment`、`scenarios[]`（`attempts = passed + failed + inconclusive`、`harness_valid`）、`findings[]`（`kind: product|harness|framework|observation`、`owner: business|skill|unclear`、`detectability`）。
- 判定：`harness_valid==false` 或 `passed+failed==0` → `inconclusive`；`failed>0` → `fail`；仅 `failed==0 && passed>0` → `pass`。
- 离线分流：`python3 scripts/triage_stress_report.py --input <dir>/result.json --out-dir <dir>`（仅 `--dry-run`）。`framework+skill` 草稿须同时含 `gap_slug`、`framework_ref`、`generic_gap_summary`、`generic_counterexample`、`transferable_fix`（零路径/IP/邮箱/凭证）；`n=1` 标 `candidate`。
- 发现 `static_reviewable` 产品缺陷后按 [defect.md](../references/defect.md) 执行同类扫描、常驻回归与异构 `RV` 复审。
