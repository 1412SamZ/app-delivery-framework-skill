#!/usr/bin/env python3
"""Deterministic P4 closure report checker: 3-tier evidence, 6-column table & leak scan (0 AI tokens)."""
import argparse
import pathlib
import re
import sys

TIER_ORDER = {"fail": 0, "blocked": 0, "unverified": 1, "unknown": 1, "pass": 2}
TIER_KEYS = ("artifact_verified", "runtime_verified", "user_verified")

LEAK_PATTERNS = [
    ("personal_team_id", r"\bDEVELOPMENT_TEAM\s*=\s*[A-Z0-9]{10}\b"),
    ("private_key", r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ("tls_password_arg", r"--tls-password\s+(?!<redacted>)\S+"),
    ("email_literal", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate P4 evidence tiers, 6-column table, and basic leak patterns.")
    parser.add_argument("--report", required=True, help="Path to markdown closure report")
    args = parser.parse_args()

    path = pathlib.Path(args.report)
    if not path.is_file():
        print(f"FAIL: report not found: {path}", file=sys.stderr)
        return 2

    text = path.read_text(encoding="utf-8")
    errors = []

    tiers = {}
    for key in TIER_KEYS:
        m = re.search(rf"\b{key}\s*[:=]\s*`?(pass|fail|unverified|unknown|blocked)`?", text, re.IGNORECASE)
        if not m:
            errors.append(f"missing_tier:{key}")
        else:
            tiers[key] = m.group(1).lower()

    overall_m = re.search(r"\boverall\s*[:=]\s*`?(pass|fail|unverified|unknown|blocked)`?", text, re.IGNORECASE)
    if not overall_m:
        errors.append("missing_tier:overall")
    elif len(tiers) == 3:
        overall = overall_m.group(1).lower()
        lowest = min(TIER_ORDER[v] for v in tiers.values())
        if TIER_ORDER[overall] > lowest:
            errors.append(f"overall_inflated:{overall}>{min(tiers.items(), key=lambda kv: TIER_ORDER[kv[1]])[1]}")

    # Require at least one 6-column markdown table header row + separator row.
    has_6col = False
    lines = text.splitlines()
    for i in range(len(lines) - 1):
        if lines[i].count("|") >= 7 and re.fullmatch(r"\s*\|(\s*:?-{3,}:?\s*\|){6,}\s*", lines[i + 1]):
            has_6col = True
            break
    if not has_6col:
        errors.append("missing_6col_table")

    for name, pat in LEAK_PATTERNS:
        if re.search(pat, text):
            errors.append(f"leak:{name}")

    if errors:
        print("EVIDENCE_CHECK=FAIL issues=" + ",".join(errors), file=sys.stderr)
        return 1
    print(f"EVIDENCE_CHECK=PASS overall={overall_m.group(1).lower()} tiers={tiers}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
