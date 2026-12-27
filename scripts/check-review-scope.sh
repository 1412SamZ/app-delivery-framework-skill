#!/usr/bin/env bash
set -euo pipefail

# Deterministic pre-RV context-size gate and domain-pack router (0 AI tokens).
REPO_DIR="."
BASE_REF="HEAD"
DIFF_FILE=""
INCLUDE_UNTRACKED=0
MAX_BYTES="${APP_FRAMEWORK_DIFF_MAX_BYTES:-40960}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo) REPO_DIR="$2"; shift 2 ;;
    --base-ref) BASE_REF="$2"; shift 2 ;;
    --diff-file) DIFF_FILE="$2"; shift 2 ;;
    --include-untracked) INCLUDE_UNTRACKED=1; shift ;;
    --max-bytes) MAX_BYTES="$2"; shift 2 ;;
    *) echo "Usage: $0 [--repo <dir>] [--base-ref <ref>] [--diff-file <path>] [--include-untracked] [--max-bytes <n>]" >&2; exit 2 ;;
  esac
done

if [[ -n "$DIFF_FILE" ]]; then
  if [[ ! -f "$DIFF_FILE" ]]; then
    echo "SCOPE_CHECK=FAIL reason=diff_file_not_found ($DIFF_FILE)" >&2
    exit 2
  fi
  DIFF_BYTES="$(wc -c < "$DIFF_FILE" | tr -d ' ')"
  FILES="$(awk '/^\+\+\+ b\//{sub(/^\+\+\+ b\//,""); if ($0 != "/dev/null") print} /^diff --git a\/.* b\//{sub(/^diff --git a\/.* b\//,""); print}' "$DIFF_FILE" || true)"
else
  FILES="$(git -C "$REPO_DIR" diff --name-only "$BASE_REF" -- .)"
  DIFF_BYTES="$(git -C "$REPO_DIR" diff "$BASE_REF" -- . | wc -c | tr -d ' ')"
  if [[ "$INCLUDE_UNTRACKED" -eq 1 ]]; then
    UNTRACKED="$(git -C "$REPO_DIR" ls-files --others --exclude-standard)"
    if [[ -n "$UNTRACKED" ]]; then
      FILES="${FILES}"$'\n'"${UNTRACKED}"
      while IFS= read -r uf; do
        [[ -n "$uf" && -f "$REPO_DIR/$uf" ]] || continue
        UB="$(wc -c < "$REPO_DIR/$uf" | tr -d ' ')"
        DIFF_BYTES=$((DIFF_BYTES + UB))
      done <<< "$UNTRACKED"
    fi
  fi
fi

FILES="$(printf '%s\n' "$FILES" | sed '/^$/d' | sort -u)"
FILE_COUNT="$(printf '%s\n' "$FILES" | sed '/^$/d' | wc -l | tr -d ' ')"

echo "REVIEW_SCOPE files=${FILE_COUNT} bytes=${DIFF_BYTES} budget=${MAX_BYTES}"
if [[ "$FILE_COUNT" -eq 0 ]]; then
  echo "SCOPE_CHECK=FAIL reason=empty_diff" >&2
  exit 1
fi

if printf '%s\n' "$FILES" | grep -qiE '(relay|tls|ssl|socket|protocol|bonjour|mdns|wcsession|watchconnectivity|network|server/main\.swift)'; then
  echo "ROUTE_SUGGEST PACK=connectivity (attach packs/connectivity/jacobin-connectivity-review/SKILL.md checklist)"
fi
if printf '%s\n' "$FILES" | grep -qiE '(automotive|carapp|aaos|vhal)'; then
  echo "ROUTE_SUGGEST PACK=android-automotive"
fi

if [[ "$DIFF_BYTES" -gt "$MAX_BYTES" ]]; then
  echo "SCOPE_CHECK=FAIL reason=diff_over_budget (${DIFF_BYTES}B > ${MAX_BYTES}B; split or pass scoped --diff-file)" >&2
  exit 1
fi
echo "SCOPE_CHECK=PASS"
