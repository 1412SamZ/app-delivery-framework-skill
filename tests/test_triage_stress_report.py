#!/usr/bin/env python3
"""Regression tests for packs/testing/jacobin-stress-test/scripts/triage_stress_report.py."""
from __future__ import annotations

import copy
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
TRIAGE_SCRIPT = REPO_ROOT / "packs" / "testing" / "jacobin-stress-test" / "scripts" / "triage_stress_report.py"
EVIDENCE_CHECK = REPO_ROOT / "scripts" / "check-evidence-table.py"


def base_result() -> dict:
    return {
        "schema_version": 1,
        "run_id": "run-test-01",
        "target_revision": "abc123",
        "harness_revision": "def456",
        "environment": {
            "layer": "loopback",
            "platform": "macos",
            "physical_devices": [],
        },
        "scenarios": [
            {
                "id": "reconnect_exactly_once",
                "workload": {"concurrency": 1, "cycles": 1000},
                "oracle": "Exactly one response per reconnect",
                "attempts": 1000,
                "passed": 999,
                "failed": 1,
                "inconclusive": 0,
                "harness_valid": True,
                "latency_ms": None,
                "resources": [],
                "evidence_path": "artifacts/reconnect.jsonl",
            }
        ],
        "findings": [
            {
                "scenario_id": "reconnect_exactly_once",
                "kind": "product",
                "owner": "business",
                "severity": "P2",
                "counterexample": "1 of 1000 reconnects emitted a duplicate frame",
                "evidence_path": "artifacts/reconnect.jsonl",
            }
        ],
    }


class TriageStressReportTests(unittest.TestCase):
    def _run_triage(self, payload: dict, extra_args: list[str] | None = None) -> tuple[subprocess.CompletedProcess[str], pathlib.Path]:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out_dir = pathlib.Path(tmp.name)
        inp = out_dir / "result.json"
        inp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        cmd = [sys.executable, "-B", str(TRIAGE_SCRIPT), "--input", str(inp), "--out-dir", str(out_dir)]
        if extra_args:
            cmd.extend(extra_args)
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        return proc, out_dir

    def test_flaky_1_of_1000_fails_and_passes_evidence_checker(self):
        proc, out_dir = self._run_triage(base_result())
        self.assertEqual(proc.returncode, 0, proc.stderr)
        biz = (out_dir / "business-findings.md").read_text(encoding="utf-8")
        drafts = (out_dir / "skill-gap-drafts.txt").read_text(encoding="utf-8")
        self.assertIn("| fail |", biz)
        self.assertIn("repro=1/1000 (0.1%)", biz)
        self.assertIn("runtime_verified: `fail`", biz)
        self.assertIn("overall: `fail`", biz)
        self.assertIn("0 framework candidate drafts emitted", drafts)

        chk = subprocess.run(
            [sys.executable, "-B", str(EVIDENCE_CHECK), "--report", str(out_dir / "business-findings.md")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(chk.returncode, 0, chk.stderr)

    def test_broken_harness_invalidates_even_all_passed(self):
        p = base_result()
        p["scenarios"][0].update({"attempts": 10, "passed": 10, "failed": 0, "harness_valid": False})
        p["findings"] = []
        proc, out_dir = self._run_triage(p)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        biz = (out_dir / "business-findings.md").read_text(encoding="utf-8")
        self.assertIn("| unverified |", biz)
        self.assertIn("harness_invalid", biz)
        self.assertIn("overall: `unverified`", biz)

    def test_zero_valid_attempts_is_inconclusive(self):
        p = base_result()
        p["scenarios"][0].update({"attempts": 5, "passed": 0, "failed": 0, "inconclusive": 5})
        p["findings"] = []
        proc, out_dir = self._run_triage(p)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        biz = (out_dir / "business-findings.md").read_text(encoding="utf-8")
        self.assertIn("zero_valid_attempts", biz)
        self.assertIn("| unverified |", biz)

    def test_loopback_cannot_claim_physical_devices_or_user_verified(self):
        p = base_result()
        p["environment"]["physical_devices"] = ["watch-1"]
        proc, _ = self._run_triage(p)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("cannot claim physical_devices", proc.stderr)

        p2 = base_result()
        p2["scenarios"][0].update({"attempts": 5, "passed": 5, "failed": 0})
        p2["findings"] = []
        proc2, out_dir2 = self._run_triage(p2)
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        biz = (out_dir2 / "business-findings.md").read_text(encoding="utf-8")
        self.assertIn("user_verified: `unverified`", biz)
        self.assertIn("overall: `unverified`", biz)
        self.assertIn("不代表真机物理设备通过", biz)

    def test_post_teardown_peak_rejected_as_live_peak(self):
        p = base_result()
        p["scenarios"][0]["resources"] = [
            {"metric": "fd", "unit": "count", "baseline": 12, "peak": 12, "final": 12, "peak_phase": "post_teardown", "settle_s": 0}
        ]
        proc, out_dir = self._run_triage(p)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        biz = (out_dir / "business-findings.md").read_text(encoding="utf-8")
        self.assertIn("INVALID_POST_TEARDOWN_PEAK", biz)
        self.assertIn("peak_phase=post_teardown", biz)

    def test_duplicate_framework_gap_deduplicated_and_dry_run_only(self):
        p = base_result()
        fw_finding = {
            "scenario_id": "reconnect_exactly_once",
            "kind": "framework",
            "owner": "skill",
            "severity": "P2",
            "counterexample": "Internal business path /Users/alice/secret-app/server.swift should NOT leak",
            "evidence_path": "artifacts/reconnect.jsonl",
            "gap_slug": "missing-live-peak-sampling-check",
            "framework_ref": "jacobin-connectivity-review",
            "generic_gap_summary": "Stress guidance omitted verifying resource peaks inside live concurrency barriers.",
            "generic_counterexample": "Sampling socket counts after worker shutdown reports baseline instead of peak.",
            "transferable_fix": "Require peak_phase=live for concurrency resource measurements.",
        }
        p["findings"] = [copy.deepcopy(fw_finding), copy.deepcopy(fw_finding)]
        proc, out_dir = self._run_triage(p)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("skill_drafts=1", proc.stdout)
        drafts = (out_dir / "skill-gap-drafts.txt").read_text(encoding="utf-8")
        self.assertEqual(drafts.count("Title: [stress-candidate] missing-live-peak-sampling-check"), 1)
        self.assertIn("DRY-RUN ONLY", drafts)
        self.assertNotIn("/Users/alice", drafts)
        self.assertNotIn("secret-app", drafts)

    def test_unsafe_framework_draft_suppressed_on_path_ip_or_redact_term(self):
        for label, field_val, extra_args in [
            ("path", "See /Users/alice/app/log.txt for trace", []),
            ("ip", "Server at 192.168.1.42 stalled", []),
            ("term", "SecretApp dropped duplicate frame", ["--redact-term", "SecretApp"]),
        ]:
            with self.subTest(label=label):
                p = base_result()
                p["findings"] = [
                    {
                        "scenario_id": "reconnect_exactly_once",
                        "kind": "framework",
                        "owner": "skill",
                        "severity": "P2",
                        "counterexample": "local note",
                        "evidence_path": "artifacts/reconnect.jsonl",
                        "gap_slug": "unsafe-draft-check",
                        "framework_ref": "jacobin-connectivity-review",
                        "generic_gap_summary": field_val,
                        "generic_counterexample": "Generic counterexample.",
                        "transferable_fix": "Generic fix.",
                    }
                ]
                proc, out_dir = self._run_triage(p, extra_args=extra_args)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("skill_drafts=0", proc.stdout)
                self.assertIn("suppressed=1", proc.stdout)
                drafts = (out_dir / "skill-gap-drafts.txt").read_text(encoding="utf-8")
                self.assertNotIn(field_val, drafts)

    def test_bad_accounting_and_path_traversal_and_blame_mismatch_rejected(self):
        bad_math = base_result()
        bad_math["scenarios"][0]["attempts"] = 999
        self.assertEqual(self._run_triage(bad_math)[0].returncode, 1)

        bad_path = base_result()
        bad_path["scenarios"][0]["evidence_path"] = "../outside.log"
        self.assertEqual(self._run_triage(bad_path)[0].returncode, 1)

        bad_owner = base_result()
        bad_owner["findings"][0]["owner"] = "skill"  # kind=product cannot blame skill
        self.assertEqual(self._run_triage(bad_owner)[0].returncode, 1)

        bad_ver = base_result()
        bad_ver["schema_version"] = 99
        self.assertEqual(self._run_triage(bad_ver)[0].returncode, 1)

        bad_det = base_result()
        bad_det["findings"][0]["detectability"] = "maybe"
        self.assertEqual(self._run_triage(bad_det)[0].returncode, 1)

    def test_static_reviewable_finding_stamps_mandatory_rv_rereview(self):
        p = base_result()
        p["findings"][0]["detectability"] = "static_reviewable"
        proc, out_dir = self._run_triage(p)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        biz = (out_dir / "business-findings.md").read_text(encoding="utf-8")
        self.assertIn("REQUIRED_AFTER_FIX", biz)
        self.assertIn("cross-model `RV` re-review", biz)
        self.assertIn("detectability=`static_reviewable`", biz)


if __name__ == "__main__":
    unittest.main()
