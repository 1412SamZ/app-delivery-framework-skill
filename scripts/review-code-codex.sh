#!/usr/bin/env bash
set -euo pipefail

# Standalone stateless cross-model read-only code blind reviewer (Codex CLI).
# Accepts either --diff-file <patch> or computes git diff against --base-ref (with optional untracked files).
# First non-empty line of output is strictly `APPROVE` or `REQUEST_CHANGES`.

TITLE=""
BODY_FILE=""
G1_FILE=""
DIFF_FILE=""
BASE_REF=""
INCLUDE_UNTRACKED=0
REPO_DIR="."
ROUND_NUM=1
PREV_FILE=""
OUT_FILE=""
MODEL="${APP_FRAMEWORK_REVIEW_MODEL:-}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --title) TITLE="$2"; shift 2 ;;
    --body-file) BODY_FILE="$2"; shift 2 ;;
    --g1-file) G1_FILE="$2"; shift 2 ;;
    --diff-file) DIFF_FILE="$2"; shift 2 ;;
    --base-ref) BASE_REF="$2"; shift 2 ;;
    --include-untracked) INCLUDE_UNTRACKED=1; shift ;;
    --repo) REPO_DIR="$2"; shift 2 ;;
    --round) ROUND_NUM="$2"; shift 2 ;;
    --prev-findings-file) PREV_FILE="$2"; shift 2 ;;
    --out) OUT_FILE="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$TITLE" ]]; then
  echo "Usage: $0 --title '<title>' (--diff-file <patch> | --base-ref <ref> [--include-untracked]) [--repo <dir>] [--body-file <file>] [--g1-file <file>] [--round <n>] [--prev-findings-file <file>] [--out <report.txt>] [--model <model>]" >&2
  exit 2
fi
if ! command -v codex >/dev/null 2>&1; then
  echo "FAIL: codex CLI not found in PATH" >&2
  exit 1
fi

TMP_DIFF="$(mktemp)"
RAW_OUT="$(mktemp)"
trap 'rm -f "$TMP_DIFF" "$RAW_OUT"' EXIT

if [[ -n "$DIFF_FILE" ]]; then
  [[ -f "$DIFF_FILE" ]] || { echo "FAIL: diff file not found: $DIFF_FILE" >&2; exit 2; }
  cp "$DIFF_FILE" "$TMP_DIFF"
elif [[ -n "$BASE_REF" ]]; then
  git -C "$REPO_DIR" diff "$BASE_REF" -- . > "$TMP_DIFF"
  if [[ "$INCLUDE_UNTRACKED" -eq 1 ]]; then
    while IFS= read -r uf; do
      [[ -n "$uf" ]] || continue
      git -C "$REPO_DIR" diff --no-index /dev/null "$REPO_DIR/$uf" >> "$TMP_DIFF" || true
    done < <(git -C "$REPO_DIR" ls-files --others --exclude-standard)
  fi
else
  echo "FAIL: provide either --diff-file or --base-ref" >&2
  exit 2
fi

if [[ ! -s "$TMP_DIFF" ]]; then
  echo "FAIL: empty diff (nothing to review)" >&2
  exit 2
fi

BODY_TEXT=""
[[ -n "$BODY_FILE" && -f "$BODY_FILE" ]] && BODY_TEXT="$(cat "$BODY_FILE")"
G1_TEXT="none"
[[ -n "$G1_FILE" && -f "$G1_FILE" ]] && G1_TEXT="$(cat "$G1_FILE")"
PREV_TEXT=""
[[ -n "$PREV_FILE" && -f "$PREV_FILE" ]] && PREV_TEXT="$(cat "$PREV_FILE")"

MODEL_ARGS=()
[[ -n "$MODEL" ]] && MODEL_ARGS=(-m "$MODEL")

EMPTY_CWD="$(mktemp -d)"
trap 'rm -rf "$TMP_DIFF" "$RAW_OUT" "$EMPTY_CWD"' EXIT
{
  if [[ "$ROUND_NUM" -eq 1 ]]; then
    cat <<EOF
You are a strict, independent, read-only Code Reviewer (Round 1 of max 3).
Do NOT modify files, run commands, or scan/read the repository. Judge the code, constraints, G1 output, and raw observations independently — do NOT anchor on author explanations if unsupported by the diff.
EOF
  else
    cat <<EOF
You are a strict, independent, read-only Code Reviewer (Round $ROUND_NUM of max 3).
Do NOT modify files, run commands, or scan/read the repository. Focus on verifying closure of previous findings and reviewing the delta introduced since the prior round.
EOF
  fi
  cat <<'EOF'

## Verdict Contract
- Your VERY FIRST non-empty line MUST be strictly `APPROVE` or `REQUEST_CHANGES` (no markdown, no preamble).
- Separate findings clearly into:
  - **Blocking** (violates requirements/MUST_KEEP, reachable crash/data loss/security flaw) — triggers `REQUEST_CHANGES`.
  - **Follow-up** (hypothetical future expansion, extreme defensive polish, style nit) — do NOT block `APPROVE` solely for Follow-up items.
- List at most 5 items: `[Blocking|Follow-up] severity | file:line | issue | counterexample | minimal fix`.
EOF
  printf '\n## Change\nTitle: %s\n%s\n' "$TITLE" "$BODY_TEXT"
  if [[ -n "$PREV_TEXT" ]]; then
    printf '\n## Previous Round Findings (verify closure first)\n%s\n' "$PREV_TEXT"
  fi
  printf '\n## G1 Gate Output\n%s\n' "$G1_TEXT"
  printf '\n## Git Diff\n'
  cat "$TMP_DIFF"
} | codex exec --ephemeral --color never -s read-only -C "$EMPTY_CWD" --skip-git-repo-check ${MODEL_ARGS[@]+"${MODEL_ARGS[@]}"} -o "$RAW_OUT" - >/dev/null 2>&1

if [[ -n "$OUT_FILE" ]]; then
  mkdir -p "$(dirname "$OUT_FILE")"
  cp "$RAW_OUT" "$OUT_FILE"
fi
cat "$RAW_OUT"
echo

FIRST_LINE="$(grep -v '^[[:space:]]*$' "$RAW_OUT" | head -n 1 | tr -d '\r' || true)"
if [[ "$FIRST_LINE" == "APPROVE" ]]; then
  echo "CODE_REVIEW=PASS${OUT_FILE:+ report=$OUT_FILE}"
  exit 0
fi
echo "CODE_REVIEW=FAIL${OUT_FILE:+ report=$OUT_FILE} verdict=${FIRST_LINE:-MISSING}" >&2
exit 1
