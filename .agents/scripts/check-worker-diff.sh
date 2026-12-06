#!/usr/bin/env bash
set -euo pipefail

PROTECTED_REGEX='^(policy-engine/src/main|product-catalog/src/main|event-relay/src/main|docs)(/|$)|(^|/)db/migration(/|$)'

if [[ $# -ge 1 && -n "${1:-}" ]]; then
  CHANGED_FILES=$(git diff --name-only "$1")
else
  if git rev-parse --verify HEAD >/dev/null 2>&1; then
    TRACKED=$(git diff --name-only HEAD)
  else
    TRACKED=$(git diff --name-only --cached)
  fi
  UNTRACKED=$(git ls-files --others --exclude-standard)
  CHANGED_FILES=$(printf '%s\n%s\n' "$TRACKED" "$UNTRACKED" | sed '/^$/d' | sort -u)
fi

if [[ -z "$CHANGED_FILES" ]]; then
  echo "OK: 소유권 보호 경로 침범 없음 (변경 파일 없음)"
  exit 0
fi

VIOLATIONS=$(printf '%s\n' "$CHANGED_FILES" | grep -E "$PROTECTED_REGEX" || true)

if [[ -n "$VIOLATIONS" ]]; then
  echo "ERROR: 소유권 보호 경로 침범 감지 (머지/커밋 중단):"
  printf '%s\n' "$VIOLATIONS" | sed 's/^/  - /'
  exit 1
fi

echo "OK: 소유권 보호 경로 침범 없음"
exit 0
