#!/usr/bin/env bash
set -euo pipefail

main() (
  local original
  original=$(mktemp)
  cp -p -- CHANGELOG.md "$original"
  trap 'mv -- "$original" CHANGELOG.md' EXIT
  # The archive uses git archive HEAD, so the checked-in changelog retains its links.
  sed -E 's@^#{2,3} \[([0-9]+\.[0-9]+\.[0-9]+)\]\(https?://[^)]+\) \([0-9-]+\)$@## \1@' \
    "$original" > CHANGELOG.md
  tools/release/build-assets.sh "$@"
)

main "$@"
