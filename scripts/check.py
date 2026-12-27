#!/usr/bin/env python3
"""Unified 0-token gate for app-delivery-framework-skill.

Subcommands:
  repo (default)  Check frontmatter, links, Python compile, guardrails, byte budgets, cards, golden cases.
  brief           Check P0 brief completeness & risk-based review routing.
  h2              Check P1b visual review report freshness & verdict before H2.
  evidence        Check P4 3-tier evidence consistency, 6-column table & basic leak patterns.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

DEFAULT_MAX_TOTAL_MD_BYTES = 15872  # <= 1/10 of pre-slim 154,955B baseline
DEFAULT_MAX_CORE_MD_BYTES = 4096    # SKILL.md <= 4KB
DEFAULT_MAX_CARD_LINES = 30

GUARDRAILS = {
    "SKILL.md": [
        "L0", "L1", "L2",
        "可行性前置检查", "方法偏差记录",
        "not_applicable", "attribution_unclear", "proxy",
        "artifact_verified", "runtime_verified", "user_verified",
    ],
    "references/defect.md": ["not_reproduced", "复现率", "65s"],
    "references/review.md": ["APPROVE", "REQUEST_CHANGES"],
    "packs/stress.md": ["Result JSON v1", "peak_phase"],
    "packs/connectivity.md": ["H1", "maxLineBytes"],
}

REQUIRED_BRIEF_MARKERS = {
    "必须保留": r"(必须保留|\bMUST_KEEP\b)",
    "明确不做": r"(明确不做|\bNON_GOALS\b)",
    "默认规则/开关": r"(默认规则|默认行为|关键开关|默认值|default)",
    "不变量/反例": r"(不变量|反例|invariant|counterexample)",
    "H1 确认态": r"\bH1\s*[:：]\s*(CONFIRMED|PENDING)\b",
}

P0R_KEYWORDS = re.compile(
    r"(protocol|wire|schema|migration|socket|tls|ssl|relay|heartbeat|lease|"
    r"reconnect|backoff|state.?machine|backgroundtask|wcsession|keychain|auth|"
    r"token|permission|entitlement|跨端|协议|状态机|后台|保活|重连|鉴权|密钥)",
    re.IGNORECASE,
)

CONNECTIVITY_KEYWORDS = re.compile(
    r"(relay|tls|ssl|pin|bonjour|mdns|socket|nwconnection|wcsession|watchconnectivity|"
    r"heartbeat|reconnect|backoff|tailscale|mqtt|websocket|ble|断连|重连|保活|心跳)",
    re.IGNORECASE,
)

TIER_ORDER = {"fail": 0, "blocked": 0, "unverified": 1, "unknown": 1, "pass": 2}
TIER_KEYS = ("artifact_verified", "runtime_verified", "user_verified")
LEAK_PATTERNS = [
    ("personal_team_id", r"\bDEVELOPMENT_TEAM\s*=\s*[A-Z0-9]{10}\b"),
    ("private_key", r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ("tls_password_arg", r"--tls-password\s+(?!<redacted>)\S+"),
    ("email_literal", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
]


def estimate_tokens(byte_count: int) -> list[int]:
    return [round(byte_count / 4), round(byte_count / 2.6)]


def check_repo(
    root: Path,
    *,
    max_total_md_bytes: int = DEFAULT_MAX_TOTAL_MD_BYTES,
    max_core_md_bytes: int = DEFAULT_MAX_CORE_MD_BYTES,
    max_card_lines: int = DEFAULT_MAX_CARD_LINES,
) -> dict:
    errors: list[str] = []

    # 1. Root SKILL.md frontmatter
    sm = root / "SKILL.md"
    if not sm.is_file():
        errors.append("missing SKILL.md")
        core_bytes = 0
        core_lines = 0
    else:
        raw = sm.read_bytes()
        core_bytes = len(raw)
        txt = raw.decode("utf-8")
        core_lines = len(txt.splitlines())
        m = re.match(r"^---\n(.*?)\n---\n", txt, re.S)
        if not m:
            errors.append("invalid frontmatter: SKILL.md")
        else:
            fm = m.group(1)
            if not re.search(r"^name:\s*['\"]?app-delivery-framework['\"]?\s*$", fm, re.M):
                errors.append("frontmatter name mismatch: SKILL.md")
            if not re.search(r"^description:\s*.+", fm, re.M):
                errors.append("missing description: SKILL.md")
        if core_bytes > max_core_md_bytes:
            errors.append(f"core SKILL.md budget exceeded: {core_bytes} > {max_core_md_bytes} bytes")

    # 2. All Markdown files: total byte budget + relative links
    md_files = sorted(
        p for p in root.rglob("*.md")
        if ".git" not in p.parts and "__pycache__" not in p.parts
    )
    total_md_bytes = 0
    link_count = 0
    for md in md_files:
        raw = md.read_bytes()
        total_md_bytes += len(raw)
        txt = re.sub(r"```.*?```", "", raw.decode("utf-8"), flags=re.S)
        for target in re.findall(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)", txt):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            link_count += 1
            if not (md.parent / target).resolve().exists():
                errors.append(f"broken link in {md.relative_to(root)}: {target}")
    if total_md_bytes > max_total_md_bytes:
        errors.append(f"total markdown budget exceeded: {total_md_bytes} > {max_total_md_bytes} bytes")

    # 3. In-memory Python compile
    py_files = sorted(
        p for folder in ("scripts", "pipeline", "tests")
        if (root / folder).is_dir()
        for p in (root / folder).rglob("*.py")
        if "__pycache__" not in p.parts
    )
    for py in py_files:
        try:
            compile(py.read_text(encoding="utf-8"), str(py), "exec")
        except SyntaxError as exc:
            errors.append(f"syntax error in {py.relative_to(root)}: {exc}")

    # 4. Protected guardrails & required sections
    for rel, tokens in GUARDRAILS.items():
        fp = root / rel
        if not fp.is_file():
            errors.append(f"missing guarded file: {rel}")
            continue
        txt = fp.read_text(encoding="utf-8")
        for tok in tokens:
            if tok not in txt:
                errors.append(f"missing guardrail '{tok}' in {rel}")

    # 5. Thin role cards
    cards_dir = root / "pipeline" / "cards"
    card_count = 0
    if cards_dir.is_dir():
        for card in sorted(cards_dir.glob("*.md")):
            card_count += 1
            lines = len(card.read_text(encoding="utf-8").splitlines())
            if lines > max_card_lines:
                errors.append(f"role card too long: {card.relative_to(root)} ({lines} > {max_card_lines} lines)")

    # 6. Golden cases schema
    golden_path = root / "tests" / "golden-cases.json"
    golden_count = 0
    if not golden_path.is_file():
        errors.append("missing tests/golden-cases.json")
    else:
        try:
            data = json.loads(golden_path.read_text(encoding="utf-8"))
            cases = data.get("cases", [])
            ids = set()
            req = {"id", "category", "prompt", "expected", "forbidden", "critical"}
            for c in cases:
                if not req.issubset(c):
                    errors.append(f"golden case missing fields: {c.get('id', '?')}")
                elif c["id"] in ids:
                    errors.append(f"duplicate golden case id: {c['id']}")
                else:
                    ids.add(c["id"])
            golden_count = len(cases)
            critical_count = sum(1 for c in cases if c.get("critical"))
            if golden_count < 8:
                errors.append(f"golden cases below minimum: {golden_count} < 8")
            if critical_count < 3:
                errors.append(f"critical golden cases below minimum: {critical_count} < 3")
        except Exception as exc:
            errors.append(f"invalid golden-cases.json: {exc}")

    return {
        "ok": not errors,
        "md_files": len(md_files),
        "total_md_bytes": total_md_bytes,
        "total_md_budget_bytes": max_total_md_bytes,
        "core_md_lines": core_lines,
        "core_md_bytes": core_bytes,
        "core_md_budget_bytes": max_core_md_bytes,
        "core_md_tok_est_range": estimate_tokens(total_md_bytes),
        "links_checked": link_count,
        "py_compiled": len(py_files),
        "role_cards": card_count,
        "golden_cases": golden_count,
        "errors": errors,
    }


def cmd_repo(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Validate framework docs, guardrails, links, budgets & golden schema.")
    p.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--max-total-md-bytes", type=int, default=DEFAULT_MAX_TOTAL_MD_BYTES)
    p.add_argument("--max-core-md-bytes", type=int, default=DEFAULT_MAX_CORE_MD_BYTES)
    p.add_argument("--max-card-lines", type=int, default=DEFAULT_MAX_CARD_LINES)
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)

    res = check_repo(
        args.root.resolve(),
        max_total_md_bytes=args.max_total_md_bytes,
        max_core_md_bytes=args.max_core_md_bytes,
        max_card_lines=args.max_card_lines,
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if res["ok"] else "FAIL"
        lo, hi = res["core_md_tok_est_range"]
        print(
            f"G1={status} md={res['md_files']}f/{res['total_md_bytes']}B "
            f"(budget {res['total_md_budget_bytes']}B, est~{lo}..{hi} tok) "
            f"core={res['core_md_lines']}L/{res['core_md_bytes']}B "
            f"links={res['links_checked']} py={res['py_compiled']} "
            f"cards={res['role_cards']} golden={res['golden_cases']}"
        )
        for err in res["errors"]:
            print(f"ERROR: {err}", file=sys.stderr)
    return 0 if res["ok"] else 1


def cmd_brief(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Check P0 brief completeness & suggest P0R/domain packs.")
    p.add_argument("--brief", required=True)
    p.add_argument("--allow-pending", action="store_true")
    args = p.parse_args(argv)

    path = Path(args.brief)
    if not path.is_file():
        print(f"FAIL: brief not found: {path}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    missing = [name for name, pat in REQUIRED_BRIEF_MARKERS.items() if not re.search(pat, text, re.IGNORECASE)]
    if missing:
        print("P0_CHECK=FAIL missing=" + ",".join(missing), file=sys.stderr)
        return 1
    h1_m = re.search(r"\bH1\s*[:：]\s*(CONFIRMED|PENDING)\b", text, re.IGNORECASE)
    h1_state = h1_m.group(1).upper() if h1_m else "MISSING"
    if h1_state == "PENDING" and not args.allow_pending:
        print("P0_CHECK=FAIL reason=H1_PENDING (stop for user confirmation before P2)", file=sys.stderr)
        return 1
    p0r_hits = sorted(set(m.group(0).lower() for m in P0R_KEYWORDS.finditer(text)))
    conn_hits = sorted(set(m.group(0).lower() for m in CONNECTIVITY_KEYWORDS.finditer(text)))
    print(f"P0_CHECK=PASS h1={h1_state} bytes={len(text.encode('utf-8'))}")
    print(f"ROUTE_SUGGEST P0R={'recommended triggers=' + ','.join(p0r_hits[:8]) if p0r_hits else 'skip'}")
    if conn_hits:
        print(f"ROUTE_SUGGEST PACK=connectivity triggers={','.join(conn_hits[:8])}")
    return 0


def cmd_h2(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Verify P1b visual review report before H2 sign-off.")
    p.add_argument("--image", action="append", required=True)
    p.add_argument("--report", required=True)
    p.add_argument("--allow-fail", action="store_true")
    args = p.parse_args(argv)

    errors: list[str] = []
    max_img_mtime = 0.0
    for raw in args.image:
        img = Path(raw)
        if not img.is_file() or img.stat().st_size == 0:
            errors.append(f"missing_or_empty_image:{raw}")
            continue
        max_img_mtime = max(max_img_mtime, img.stat().st_mtime)
    rpt = Path(args.report)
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


def cmd_evidence(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Validate P4 evidence tiers, 6-column table & leak patterns.")
    p.add_argument("--report", required=True)
    args = p.parse_args(argv)

    path = Path(args.report)
    if not path.is_file():
        print(f"FAIL: report not found: {path}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    tiers: dict[str, str] = {}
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


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0].startswith("-"):
        return cmd_repo(args)
    sub, rest = args[0], args[1:]
    if sub == "repo":
        return cmd_repo(rest)
    if sub == "brief":
        return cmd_brief(rest)
    if sub == "h2":
        return cmd_h2(rest)
    if sub == "evidence":
        return cmd_evidence(rest)
    if sub in ("-h", "--help"):
        print(__doc__)
        return 0
    print(f"Unknown subcommand: {sub} (expected repo|brief|h2|evidence)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
