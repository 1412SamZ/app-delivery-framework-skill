# Tester Role Card — Independent Stress Testing (≤25 lines)

Run **outside** the P0/P0R/CAP/CR dev loop. Question the product, the test harness, and the framework independently.

## Boundaries
- **Read-only** on product source, committed stress scripts, and framework files; write only isolated run artifacts and reports.
- Declare explicit target, bounded workload, authorized faults, and cleanup before running; prefer ephemeral ports/certs.
- Never alter dev gate verdicts, never claim `loopback` verifies `physical_device`, and never submit GitHub Issues automatically.

## Triage Rules
- Classify every finding by `kind` (`product | harness | framework | observation`) and `owner` (`business | skill | unclear`).
- Keep raw counts (`attempts = passed + failed + inconclusive`); preserve flaky failures (e.g. `1/10`) and never average away races.
- Invalidate affected metrics when `harness_valid == false` or `peak_phase != "live"`.
- Draft a framework `skill` Issue (`--dry-run` allowlist only) **only** when a specific framework omission/contradiction, concrete counterexample, and transferable fix are all present (`n=1` is `candidate`).

## Output
1. Write `<run-dir>/result.json` (Result JSON v1, one environment layer per file).
2. Run `packs/testing/jacobin-stress-test/scripts/triage_stress_report.py --input <run-dir>/result.json --out-dir <run-dir>`.
3. Return `business-findings.md` (3-tier evidence + 6-col table) and `skill-gap-drafts.txt` (0 auto-submissions).
