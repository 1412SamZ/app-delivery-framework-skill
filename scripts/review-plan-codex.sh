#!/usr/bin/env bash
set -euo pipefail

# Standalone context-lean cross-model read-only P0 design blind reviewer (Codex CLI).
# Feeds ONLY the scoped brief inside an isolated empty cwd so Codex cannot scan the full repo.
# Last non-empty line is strictly `VERDICT: PASS` or `VERDICT: REVISE`.

BRIEF_FILE=""
OUT_FILE=""
MODEL="${APP_FRAMEWORK_REVIEW_MODEL:-}"
MAX_BYTES="${APP_FRAMEWORK_PLAN_MAX_BYTES:-16384}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --brief-file) BRIEF_FILE="$2"; shift 2 ;;
    --out) OUT_FILE="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --max-bytes) MAX_BYTES="$2"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$BRIEF_FILE" || ! -f "$BRIEF_FILE" ]]; then
  echo "Usage: $0 --brief-file <p0-brief.md> [--out <report.txt>] [--model <model>] [--max-bytes <n>]" >&2
  exit 2
fi

command -v codex >/dev/null 2>&1 || { echo "ERROR: codex CLI not found in PATH" >&2; exit 2; }

BRIEF_BYTES=$(wc -c < "$BRIEF_FILE" | tr -d ' ')
if [[ "$BRIEF_BYTES" -gt "$MAX_BYTES" ]]; then
  echo "ERROR: brief (${BRIEF_BYTES}B) exceeds --max-bytes (${MAX_BYTES}B); trim to review-relevant facts only." >&2
  exit 2
fi

TMP_DIR="$(mktemp -d)"
EMPTY_CWD="$TMP_DIR/empty"
RAW_OUT="$TMP_DIR/out.txt"
ERR_LOG="$TMP_DIR/err.log"
mkdir -p "$EMPTY_CWD"
trap 'rm -rf "$TMP_DIR"' EXIT

MODEL_ARGS=()
if [[ -n "$MODEL" ]]; then
  MODEL_ARGS=(-m "$MODEL")
fi

{
  cat <<'EOF'
You are an independent read-only P0 design reviewer.
STRICT CONTEXT & TOKEN RULE:
- Review ONLY the brief provided below.
- Do NOT run shell commands, list directories, or scan/read any repository files.
- Accept limited repo visibility over token bloat; do not ask for the whole codebase.

Output concisely (<= 6 numbered items total):
- Blocking defects (concrete timeline counterexample + minimal fix)
- Simplifications / Follow-ups
- Your VERY LAST non-empty line MUST be strictly `VERDICT: PASS` or `VERDICT: REVISE`.

## Scoped P0 Design Brief
EOF
  cat "$BRIEF_FILE"
} | codex exec --ephemeral --color never -s read-only -C "$EMPTY_CWD" --skip-git-repo-check ${MODEL_ARGS[@]+"${MODEL_ARGS[@]}"} -o "$RAW_OUT" - >/dev/null 2>"$ERR_LOG"

if [[ -n "$OUT_FILE" ]]; then
  mkdir -p "$(dirname "$OUT_FILE")"
  cp "$RAW_OUT" "$OUT_FILE"
fi
cat "$RAW_OUT"
echo

LAST_LINE="$(grep -v '^[[:space:]]*$' "$RAW_OUT" | tail -n 1 | tr -d '\r' || true)"
if [[ "$LAST_LINE" == "VERDICT: PASS" ]]; then
  echo "PLAN_REVIEW=PASS${OUT_FILE:+ report=$OUT_FILE} bytes=$BRIEF_BYTES"
  exit 0
fi
echo "PLAN_REVIEW=REVISE${OUT_FILE:+ report=$OUT_FILE} bytes=$BRIEF_BYTES verdict=${LAST_LINE:-MISSING}" >&2
exit 1
