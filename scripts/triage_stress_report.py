#!/usr/bin/env python3
"""
Offline Result JSON v1 validator & dual-track triage for `jacobin-stress-test`.

Zero third-party dependencies. Runs strictly offline:
  - Validates scenario accounting, harness validity, live-peak claims, and path containment.
  - Emits `business-findings.md` (3-tier evidence + 6-col table compatible with `scripts/check.py evidence`).
  - Emits `skill-gap-drafts.txt` ONLY from allowlisted generic fields via `report_issue.py` (--dry-run ONLY).
    Never passes `--submit` and never touches GitHub or business/framework source files.

Exit codes:
  0  Valid report processed (even when product failures are present).
  1  Invalid input schema/invariants or unsafe/suppressed framework draft error.
  2  Invalid CLI usage.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import pathlib
import re
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
PIPELINE_DIR = REPO_ROOT / "pipeline"

VALID_LAYERS = {"loopback", "simulator", "physical_device"}
VALID_KINDS = {"product", "harness", "framework", "observation"}
VALID_OWNERS = {"business", "skill", "unclear"}
VALID_DETECTABILITY = {"static_reviewable", "runtime_only"}
VALID_PEAK_PHASES = {"live", "post_teardown"}
VALID_TIERS = {"pass", "fail", "unverified", "unknown", "blocked"}

GAP_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+){1,8}$")

# Secondary safety checks applied to allowlisted framework draft text.
UNSAFE_PATTERNS = [
    ("unix_abs_path", re.compile(r"(?:^|[\s\"'(:])/(?:Users|home|var|tmp|opt|etc|private|Volumes)/[^\s\"')]+")),
    ("home_tilde_path", re.compile(r"(?:^|[\s\"'(:])~/[^\s\"')]+")),
    ("file_uri", re.compile(r"file://", re.IGNORECASE)),
    ("windows_path", re.compile(r"\b[A-Za-z]:\\[^\s\"')]+")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("token_or_key", re.compile(r"(?:gh[pousr]_[A-Za-z0-9_]{16,}|sk-[A-Za-z0-9_-]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|DEVELOPMENT_TEAM\s*=\s*[A-Z0-9]{10})")),
    ("tls_password", re.compile(r"--tls-password\s+\S+")),
]
IPV4_CANDIDATE_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IPV6_CANDIDATE_RE = re.compile(r"\b(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{0,4}\b")


def _load_report_issue_module():
    if str(PIPELINE_DIR) not in sys.path:
        sys.path.insert(0, str(PIPELINE_DIR))
    import report_issue  # type: ignore
    return report_issue


def _is_safe_rel_path(raw: Any) -> bool:
    if not isinstance(raw, str) or not raw.strip():
        return False
    p = pathlib.PurePosixPath(raw)
    if p.is_absolute() or raw.startswith("~") or "\\" in raw or ":" in p.parts[0]:
        return False
    if ".." in p.parts:
        return False
    return True


def _contains_ip_literal(text: str) -> bool:
    for m in IPV4_CANDIDATE_RE.finditer(text):
        try:
            ipaddress.ip_address(m.group(0))
            return True
        except ValueError:
            continue
    for m in IPV6_CANDIDATE_RE.finditer(text):
        cand = m.group(0)
        if "::" not in cand and cand.count(":") < 3:
            continue
        try:
            ipaddress.ip_address(cand)
            return True
        except ValueError:
            continue
    return False


def find_unsafe_reason(text: str, extra_redact_terms: list[str]) -> str | None:
    for name, pat in UNSAFE_PATTERNS:
        if pat.search(text):
            return name
    if _contains_ip_literal(text):
        return "ip_literal"
    lowered = text.lower()
    for term in extra_redact_terms:
        t = term.strip().lower()
        if t and t in lowered:
            return f"blocked_term:{t}"
    return None


def _is_nonneg_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool) and val >= 0


def _scenario_outcome(sc: dict[str, Any]) -> tuple[str, list[str]]:
    notes: list[str] = []
    if not sc["harness_valid"]:
        notes.append("harness_invalid")
        return "inconclusive", notes
    valid_n = sc["passed"] + sc["failed"]
    if valid_n == 0:
        notes.append("zero_valid_attempts")
        return "inconclusive", notes
    if sc["failed"] > 0:
        rate = sc["failed"] / valid_n
        notes.append(f"repro={sc['failed']}/{valid_n} ({rate:.1%})")
        return "fail", notes
    return "pass", notes


def validate_result(data: Any) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(data, dict):
        return ["root must be a JSON object"], warnings

    if data.get("schema_version") != 1:
        errors.append(f"unsupported schema_version: {data.get('schema_version')!r} (expected 1)")

    for key in ("run_id", "target_revision", "harness_revision"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"missing or empty top-level string: {key}")

    env = data.get("environment")
    if not isinstance(env, dict):
        errors.append("missing object: environment")
    else:
        layer = env.get("layer")
        if layer not in VALID_LAYERS:
            errors.append(f"invalid environment.layer: {layer!r} (expected one of {sorted(VALID_LAYERS)})")
        if not isinstance(env.get("platform"), str) or not env["platform"].strip():
            errors.append("missing environment.platform")
        devs = env.get("physical_devices")
        if not isinstance(devs, list):
            errors.append("environment.physical_devices must be a list")
        elif layer == "loopback" and len(devs) > 0:
            errors.append("environment.layer=loopback cannot claim physical_devices")
        elif layer == "physical_device" and len(devs) == 0:
            errors.append("environment.layer=physical_device requires non-empty physical_devices")

    scenarios = data.get("scenarios")
    scenario_ids: set[str] = set()
    if not isinstance(scenarios, list) or not scenarios:
        errors.append("scenarios must be a non-empty list")
        scenarios = []

    for idx, sc in enumerate(scenarios):
        tag = f"scenarios[{idx}]"
        if not isinstance(sc, dict):
            errors.append(f"{tag} must be an object")
            continue
        sid = sc.get("id")
        if not isinstance(sid, str) or not sid.strip():
            errors.append(f"{tag}.id required")
            continue
        if sid in scenario_ids:
            errors.append(f"duplicate scenario id: {sid}")
        scenario_ids.add(sid)

        if not isinstance(sc.get("workload"), dict):
            errors.append(f"{tag}.workload must be an object")
        if not isinstance(sc.get("oracle"), str) or not sc["oracle"].strip():
            errors.append(f"{tag}.oracle required")
        if not isinstance(sc.get("harness_valid"), bool):
            errors.append(f"{tag}.harness_valid must be a boolean")
        if not _is_safe_rel_path(sc.get("evidence_path")):
            errors.append(f"{tag}.evidence_path must be a safe relative path within run dir")

        for field in ("attempts", "passed", "failed", "inconclusive"):
            if not _is_nonneg_int(sc.get(field)):
                errors.append(f"{tag}.{field} must be a non-negative integer")
        if all(_is_nonneg_int(sc.get(f)) for f in ("attempts", "passed", "failed", "inconclusive")):
            total = sc["passed"] + sc["failed"] + sc["inconclusive"]
            if sc["attempts"] != total:
                errors.append(f"{tag} ({sid}): attempts={sc['attempts']} != passed+failed+inconclusive ({total})")

        lat = sc.get("latency_ms")
        if lat is not None:
            if not isinstance(lat, dict) or not _is_nonneg_int(lat.get("n")):
                errors.append(f"{tag}.latency_ms must be null or object with non-negative int 'n'")

        res_list = sc.get("resources", [])
        if res_list is None:
            res_list = []
        if not isinstance(res_list, list):
            errors.append(f"{tag}.resources must be a list")
        else:
            for r_idx, r in enumerate(res_list):
                rtag = f"{tag}.resources[{r_idx}]"
                if not isinstance(r, dict):
                    errors.append(f"{rtag} must be an object")
                    continue
                for req_k in ("metric", "unit"):
                    if not isinstance(r.get(req_k), str) or not r[req_k].strip():
                        errors.append(f"{rtag}.{req_k} required")
                phase = r.get("peak_phase")
                if phase not in VALID_PEAK_PHASES:
                    errors.append(f"{rtag}.peak_phase must be 'live' or 'post_teardown'")
                elif phase == "post_teardown":
                    warnings.append(f"{sid}: resource '{r.get('metric')}' peak_phase=post_teardown (live-peak claim rejected)")

    findings = data.get("findings")
    if not isinstance(findings, list):
        errors.append("findings must be a list")
        findings = []

    for idx, f in enumerate(findings):
        tag = f"findings[{idx}]"
        if not isinstance(f, dict):
            errors.append(f"{tag} must be an object")
            continue
        fsid = f.get("scenario_id")
        if fsid not in scenario_ids:
            errors.append(f"{tag}.scenario_id={fsid!r} does not match any scenario id")
        kind = f.get("kind")
        owner = f.get("owner")
        if kind not in VALID_KINDS:
            errors.append(f"{tag}.kind invalid: {kind!r}")
        if owner not in VALID_OWNERS:
            errors.append(f"{tag}.owner invalid: {owner!r}")
        if kind == "framework" and owner != "skill":
            errors.append(f"{tag}: kind='framework' requires owner='skill'")
        if kind in {"product", "harness"} and owner == "skill":
            errors.append(f"{tag}: kind={kind!r} cannot be attributed to owner='skill'")
        det = f.get("detectability")
        if det is not None and det not in VALID_DETECTABILITY:
            errors.append(f"{tag}.detectability invalid: {det!r} (expected one of {sorted(VALID_DETECTABILITY)})")
        for req_k in ("severity", "counterexample"):
            if not isinstance(f.get(req_k), str) or not f[req_k].strip():
                errors.append(f"{tag}.{req_k} required")
        if not _is_safe_rel_path(f.get("evidence_path")):
            errors.append(f"{tag}.evidence_path must be a safe relative path within run dir")
        if kind == "framework":
            slug = f.get("gap_slug")
            if not isinstance(slug, str) or not GAP_SLUG_RE.match(slug):
                errors.append(f"{tag}.gap_slug must match kebab-case (e.g. 'read-timeout-loop')")
            for fk in ("framework_ref", "generic_gap_summary", "generic_counterexample", "transferable_fix"):
                if not isinstance(f.get(fk), str) or not f[fk].strip():
                    errors.append(f"{tag}.{fk} required for framework candidate")

    return errors, warnings


def _escape_cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _sanitize_business_cell(text: str) -> str:
    # Keep business report compatible with basic secret checks.
    out = re.sub(r"--tls-password\s+\S+", "--tls-password <redacted>", text)
    out = re.sub(r"\bDEVELOPMENT_TEAM\s*=\s*[A-Z0-9]{10}\b", "DEVELOPMENT_TEAM=<redacted>", out)
    out = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", "<redacted-email>", out)
    return _escape_cell(out)


def _derive_tiers(data: dict[str, Any], outcomes: list[tuple[dict[str, Any], str, list[str]]]) -> dict[str, str]:
    layer = data["environment"]["layer"]
    any_fail = any(o == "fail" for _, o, _ in outcomes)
    any_pass = any(o == "pass" for _, o, _ in outcomes)
    artifact_tier = "pass"
    if any_fail:
        runtime_tier = "fail"
    elif any_pass and all(o == "pass" for _, o, _ in outcomes):
        runtime_tier = "pass"
    else:
        runtime_tier = "unverified"
    user_tier = "unverified"
    if layer != "physical_device":
        # Non-device runs must clearly never be treated as user_verified pass.
        user_tier = "unverified"
    order = {"fail": 0, "blocked": 0, "unverified": 1, "unknown": 1, "pass": 2}
    tiers = {
        "artifact_verified": artifact_tier,
        "runtime_verified": runtime_tier,
        "user_verified": user_tier,
    }
    lowest = min(tiers.values(), key=lambda v: order[v])
    tiers["overall"] = lowest
    return tiers


def render_business_markdown(
    data: dict[str, Any],
    outcomes: list[tuple[dict[str, Any], str, list[str]]],
    warnings: list[str],
    suppressed_drafts: list[str],
    emitted_draft_count: int,
) -> str:
    env = data["environment"]
    layer = env["layer"]
    tiers = _derive_tiers(data, outcomes)
    scope_note = (
        f"仅覆盖 `{layer}`（`{env['platform']}`）"
        + ("" if layer == "physical_device" else "；**不代表真机物理设备通过**")
    )

    static_count = sum(1 for f in data["findings"] if f.get("detectability") == "static_reviewable")
    lines = [
        f"# Independent Stress Report — `{data['run_id']}`",
        "",
        f"- **Target revision**: `{data['target_revision']}` | **Harness revision**: `{data['harness_revision']}`",
        f"- **Environment scope**: {scope_note}",
        f"- **Evidence tiers**: artifact_verified: `{tiers['artifact_verified']}` | runtime_verified: `{tiers['runtime_verified']}` | user_verified: `{tiers['user_verified']}` | overall: `{tiers['overall']}`",
        f"- **Framework draft candidates emitted (dry-run only)**: `{emitted_draft_count}` (suppressed: `{len(suppressed_drafts)}`)",
    ]
    if static_count > 0:
        lines.append(
            f"- **REQUIRED_AFTER_FIX**: `{static_count}` `static_reviewable` finding(s) detected -> sibling-pattern scan + `G1` + original stress rerun + **cross-model `RV` re-review** required after patching."
        )
    lines.extend([
        "",
        "## Scenario Matrix",
        "",
        "| 规则 | 实测值与单位 | 条件与样本 | 证据位置 | pass/fail/unverified | 剩余不确定与最便宜下一步 |",
        "| --- | --- | --- | --- | --- | --- |",
    ])
    for sc, outcome, notes in outcomes:
        table_status = "unverified" if outcome == "inconclusive" else outcome
        metrics = f"passed={sc['passed']} failed={sc['failed']} inconcl={sc['inconclusive']}"
        lat = sc.get("latency_ms")
        if isinstance(lat, dict):
            p50 = lat.get("p50_ms")
            p95 = lat.get("p95_ms")
            metrics += f" (lat n={lat['n']}"
            if p50 is not None:
                metrics += f" p50={p50}ms"
            if p95 is not None:
                metrics += f" p95={p95}ms"
            metrics += ")"
        res_notes = []
        for r in sc.get("resources") or []:
            phase = r.get("peak_phase")
            if phase == "post_teardown":
                res_notes.append(f"{r['metric']}:INVALID_POST_TEARDOWN_PEAK")
            else:
                res_notes.append(f"{r['metric']}:{r.get('baseline')}->{r.get('peak')}->{r.get('final')}{r['unit']}(live)")
        if res_notes:
            metrics += "; " + ", ".join(res_notes)
        cond = f"layer={layer}; attempts={sc['attempts']}; harness_valid={sc['harness_valid']}; oracle={sc['oracle']}"
        next_step = "; ".join(notes) if notes else "无异常"
        if outcome == "fail":
            next_step += "；复现确认后转缺陷流程"
        elif outcome == "inconclusive":
            next_step += "；修正脚本或补足有效样本后重跑"
        elif layer != "physical_device":
            next_step += "；需补真机层验证"
        lines.append(
            "| " + " | ".join([
                _sanitize_business_cell(sc["id"]),
                _sanitize_business_cell(metrics),
                _sanitize_business_cell(cond),
                _sanitize_business_cell(sc["evidence_path"]),
                table_status,
                _sanitize_business_cell(next_step),
            ]) + " |"
        )

    lines.extend(["", "## Findings", ""])
    if not data["findings"]:
        lines.append("- None")
    else:
        for f in data["findings"]:
            extra = ""
            if f.get("detectability"):
                extra += f" | detectability=`{f['detectability']}`"
            if f["kind"] == "framework":
                extra += f" | gap=`{f['gap_slug']}`"
            lines.append(
                f"- **[{f['severity']}]** `{f['kind']}` / `owner={f['owner']}` | `{f['scenario_id']}`{extra}: "
                f"{_sanitize_business_cell(f['counterexample'])} (`{f['evidence_path']}`)"
            )

    if warnings or suppressed_drafts:
        lines.extend(["", "## Warnings & Suppressed Drafts", ""])
        for w in warnings:
            lines.append(f"- WARNING: {_sanitize_business_cell(w)}")
        for s in suppressed_drafts:
            lines.append(f"- SUPPRESSED: {_sanitize_business_cell(s)}")

    return "\n".join(lines).rstrip() + "\n"


def render_skill_drafts(
    data: dict[str, Any],
    extra_redact_terms: list[str],
) -> tuple[str, int, list[str]]:
    report_issue = _load_report_issue_module()
    layer = data["environment"]["layer"]
    seen_keys: set[tuple[str, str]] = set()
    drafts: list[str] = []
    suppressed: list[str] = []

    for f in data["findings"]:
        if f["kind"] != "framework" or f["owner"] != "skill":
            continue
        key = (f["gap_slug"], f["owner"])
        if key in seen_keys:
            continue
        seen_keys.add(key)

        # Allowlisted projection ONLY: never forward business counterexample, scenario id,
        # repo name, raw logs, paths, or device identifiers.
        title = f"[stress-candidate] {f['gap_slug']}"
        gap = f["generic_gap_summary"].strip()
        evidence = (
            f"Observed in independent stress run under layer={layer} "
            f"(framework_ref={f['framework_ref'].strip()}). "
            f"Transferable fix: {f['transferable_fix'].strip()}"
        )
        counterexample = f["generic_counterexample"].strip()
        sample_count = str(f.get("sample_count") or "n=1 (candidate)")
        scope_note = f"independent stress triage ({layer}); requires >=2 independent projects before global promotion"

        combined = "\n".join([title, gap, evidence, counterexample, sample_count, scope_note])
        reason = find_unsafe_reason(combined, extra_redact_terms)
        if reason is not None:
            suppressed.append(f"{f['gap_slug']} (unsafe:{reason})")
            continue

        body = report_issue.build_issue_body(
            skill=f["framework_ref"].strip(),
            gap=gap,
            evidence=evidence,
            counterexample=counterexample,
            sample_count=sample_count,
            scope_note=scope_note,
        )
        # Re-check rendered output as defense in depth.
        post_reason = find_unsafe_reason(body, extra_redact_terms)
        if post_reason is not None:
            suppressed.append(f"{f['gap_slug']} (post_render_unsafe:{post_reason})")
            continue

        drafts.append(
            "\n".join([
                "# DRY-RUN ONLY (never submitted automatically; human review required)",
                f"Title: {title}",
                f"GapKey: ({f['gap_slug']}, skill)",
                "Label: needs-triage",
                "",
                body.rstrip(),
            ])
        )

    if not drafts:
        header = "# DRY-RUN ONLY — 0 framework candidate drafts emitted.\n"
        if suppressed:
            header += "# Suppressed unsafe drafts: " + ", ".join(suppressed) + "\n"
        return header, 0, suppressed

    return ("\n\n" + ("=" * 60) + "\n\n").join(drafts) + "\n", len(drafts), suppressed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Validate & triage Result JSON v1 from independent stress tests.")
    ap.add_argument("--input", required=True, type=pathlib.Path, help="Path to Result JSON v1 file")
    ap.add_argument("--out-dir", required=True, type=pathlib.Path, help="Output directory for triage reports")
    ap.add_argument("--redact-term", action="append", default=[], help="Extra business-specific term forbidden in skill drafts")
    args = ap.parse_args(argv)

    if not args.input.is_file():
        print(f"ERROR: input not found: {args.input}", file=sys.stderr)
        return 2

    try:
        data = json.loads(args.input.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: invalid JSON: {exc}", file=sys.stderr)
        return 1

    errors, warnings = validate_result(data)
    if errors:
        print("STRESS_TRIAGE=FAIL", file=sys.stderr)
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    outcomes = [(sc, *_scenario_outcome(sc)) for sc in data["scenarios"]]
    draft_text, emitted_count, suppressed = render_skill_drafts(data, args.redact_term)
    md_text = render_business_markdown(data, outcomes, warnings, suppressed, emitted_count)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    biz_path = args.out_dir / "business-findings.md"
    draft_path = args.out_dir / "skill-gap-drafts.txt"
    biz_path.write_text(md_text, encoding="utf-8")
    draft_path.write_text(draft_text, encoding="utf-8")

    print(
        f"STRESS_TRIAGE=OK scenarios={len(outcomes)} findings={len(data['findings'])} "
        f"skill_drafts={emitted_count} suppressed={len(suppressed)} warnings={len(warnings)}"
    )
    print(f"BUSINESS_REPORT={biz_path}")
    print(f"SKILL_DRAFTS={draft_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
