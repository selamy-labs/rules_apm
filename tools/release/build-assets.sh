#!/usr/bin/env bash
set -euo pipefail

tag=${1:?pass a release tag}
output=${2:?pass an output directory}
version=$(tools/release/check-tag.sh "$tag")
bazel_range=$(buildozer 'print bazel_compatibility' //MODULE.bazel:%module)
apm_version=$(sed -n 's/^APM_VERSION = "\([^"]*\)"$/\1/p' apm/private/releases.bzl)
if [[ "$bazel_range" != \[?*\] || -z "$apm_version" ]]; then
  echo 'The module must declare Bazel compatibility and pin an APM version.' >&2
  exit 1
fi

mkdir -p "$output"
awk -v heading="## $version" '
  $0 == heading { entry = 1; next }
  /^## / { entry = 0 }
  entry
' CHANGELOG.md > "$output/notes.md"
if ! grep -q '[^[:space:]]' "$output/notes.md"; then
  printf 'CHANGELOG.md must have notes for %s.\n' "$version" >&2
  exit 1
fi
printf '\n- Supported Bazel range: `%s`.\n- Default APM version: `%s`.\n' \
  "${bazel_range:1:-1}" "$apm_version" >> "$output/notes.md"

stem="rules_apm-$version"
archive="$stem.tar.gz"
git -c tar.umask=0022 archive --format=tar --prefix="$stem/" HEAD |
  gzip -n > "$output/$archive"
(
  cd "$output"
  sha256sum "$archive" > "$archive.sha256"
)
