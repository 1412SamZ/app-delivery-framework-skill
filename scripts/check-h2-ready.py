#!/usr/bin/env python3
"""Deterministic 0-token gate before presenting H2 preview images to the user.

Checks:
1. Every --image exists and is non-empty.
2. --report exists and is non-empty.
3. Last non-empty line is strictly `VERDICT: PASS` or `VERDICT: FAIL`.
4. Report mtime >= latest preview image mtime (prevents reusing stale reports).
Exits 0 only when verdict is PASS and report is fresh (or FAIL if --allow-fail).
"""
import argparse
import pathlib
import sys


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify P1b visual review report before H2 sign-off.")
    ap.add_argument("--image", action="append", required=True, help="Preview image path (repeatable)")
    ap.add_argument("--report", required=True, help="P1b report output file from review-visual-codex.sh")
    ap.add_argument("--allow-fail", action="store_true", help="Exit 0 when verdict is parseable FAIL (e.g. escalating after 2 rounds)")
    args = ap.parse_args()

    errors: list[str] = []
    max_img_mtime = 0.0
    for raw in args.image:
        p = pathlib.Path(raw)
        if not p.is_file() or p.stat().st_size == 0:
            errors.append(f"missing_or_empty_image:{raw}")
            continue
        max_img_mtime = max(max_img_mtime, p.stat().st_mtime)

    rpt = pathlib.Path(args.report)
    if not rpt.is_file() or rpt.stat().st_size == 0:
        errors.append(f"missing_or_empty_report:{args.report}")
        print("H2_READY=FAIL " + " ".join(errors), file=sys.stderr)
        return 1

    lines = [ln.strip() for ln in rpt.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    last = lines[-1] if lines else ""
    if last not in ("VERDICT: PASS", "VERDICT: FAIL"):
        errors.append(f"invalid_verdict:{last or 'MISSING'}")

    if max_img_mtime > 0 and rpt.stat().st_mtime < max_img_mtime:
        errors.append("stale_report_older_than_image")

    if errors:
        print("H2_READY=FAIL " + " ".join(errors), file=sys.stderr)
        return 1

    verdict = last.split(":", 1)[1].strip()
    if verdict == "FAIL" and not args.allow_fail:
        print(f"H2_READY=FAIL verdict=FAIL report={args.report}", file=sys.stderr)
        return 1

    print(f"H2_READY=PASS verdict={verdict} images={len(args.image)} report={args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
