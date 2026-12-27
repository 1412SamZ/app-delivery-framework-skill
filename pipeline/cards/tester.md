# Tester Card

在开发主干外执行独立压测：**禁改业务源码、框架文件或自动提 Issue**。

- 先明确目标、有界负载、授权故障、清理；压测脚本先过 ≤10s 自检。
- 保留原始 `attempts = passed + failed + inconclusive`；`live` 期采峰值；基建连败 2 次即停。
- 归类 `product|harness|framework|observation` 与 `business|skill|unclear`。
- 内存异常静置 ≥65s + 2 次 heap + 对照实验后才可定性。

输出：直接写 `result.json`（Result JSON v1，单环境层），跑 `python3 scripts/triage_stress_report.py --input <dir>/result.json --out-dir <dir>`。
