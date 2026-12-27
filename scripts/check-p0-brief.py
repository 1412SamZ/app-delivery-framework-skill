#!/usr/bin/env python3
"""Deterministic P0/H1 brief checker and risk-based review router (0 AI tokens)."""
import argparse
import pathlib
import re
import sys

REQUIRED_MARKERS = {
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Check P0 brief completeness & suggest P0R/domain packs.")
    parser.add_argument("--brief", required=True, help="Path to P0 brief markdown file")
    parser.add_argument("--allow-pending", action="store_true", help="Warn instead of fail when H1: PENDING")
    args = parser.parse_args()

    path = pathlib.Path(args.brief)
    if not path.is_file():
        print(f"FAIL: brief not found: {path}", file=sys.stderr)
        return 2

    text = path.read_text(encoding="utf-8")
    missing = [name for name, pat in REQUIRED_MARKERS.items() if not re.search(pat, text, re.IGNORECASE)]
    if missing:
        print("P0_CHECK=FAIL missing=" + ",".join(missing), file=sys.stderr)
        return 1

    h1_match = re.search(r"\bH1\s*[:：]\s*(CONFIRMED|PENDING)\b", text, re.IGNORECASE)
    h1_state = h1_match.group(1).upper() if h1_match else "MISSING"
    if h1_state == "PENDING" and not args.allow_pending:
        print("P0_CHECK=FAIL reason=H1_PENDING (stop for user confirmation before P2)", file=sys.stderr)
        return 1

    p0r_hits = sorted(set(m.group(0).lower() for m in P0R_KEYWORDS.finditer(text)))
    conn_hits = sorted(set(m.group(0).lower() for m in CONNECTIVITY_KEYWORDS.finditer(text)))

    print(f"P0_CHECK=PASS h1={h1_state} bytes={len(text.encode('utf-8'))}")
    if p0r_hits:
        print(f"ROUTE_SUGGEST P0R=recommended triggers={','.join(p0r_hits[:8])}")
    else:
        print("ROUTE_SUGGEST P0R=skip")
    if conn_hits:
        print(f"ROUTE_SUGGEST PACK=connectivity triggers={','.join(conn_hits[:8])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
