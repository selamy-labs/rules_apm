#!/usr/bin/env bash
set -euo pipefail

write_notes() {
  local version=$1 notes=$2 bazel_range apm_version
  bazel_range=$(buildozer 'print bazel_compatibility' //MODULE.bazel:%module)
  apm_version=$(sed -n 's/^APM_VERSION = "\([^"]*\)"$/\1/p' apm/private/releases.bzl)
  if [[ "$bazel_range" != \[?*\] || -z "$apm_version" ]]; then
    echo 'The module must declare Bazel compatibility and pin an APM version.' >&2
    return 1
  fi

  awk -v version="$version" '
    $0 == "## " version { entry = 1; next }
    /^###? \[[0-9]+\.[0-9]+\.[0-9]+\]\(https?:\/\/[^)]+\) \([0-9-]+\)$/ {
      heading = $0
      sub(/^#+ \[/, "", heading)
      sub(/\].*$/, "", heading)
      entry = (heading == version)
      next
    }
    /^## / { entry = 0 }
    entry
  ' CHANGELOG.md > "$notes"
  if ! grep -q '[^[:space:]]' "$notes"; then
    printf 'CHANGELOG.md must have notes for %s.\n' "$version" >&2
    return 1
  fi
  printf '\n- Supported Bazel range: `%s`.\n- Default APM version: `%s`.\n' \
    "${bazel_range:1:-1}" "$apm_version" >> "$notes"
}

write_archive() (
  local stem=$1 stage timestamp
  stage=$(mktemp -d)
  trap 'rm -rf -- "$stage"' EXIT

  git -c tar.umask=0022 archive --format=tar --prefix="$stem/" HEAD -- . \
    ':(exclude,glob)**/*_test.py' ':(exclude,glob)**/*_test.bzl' ':(exclude,glob)**/*_test.cjs' \
    ':(exclude)apm/testdata' ':(exclude)tests' ':(exclude)tools/BUILD.bazel' |
    tar --extract --file=- --same-permissions --directory="$stage"
  timestamp=$(git show -s --format=%ct HEAD)

  cd "$stage/$stem"
  sed -i '/^# Repository tests$/,$d' \
    apm/BUILD.bazel apm/private/BUILD.bazel examples/hello/BUILD.bazel
  buildozer 'fix unusedLoads' \
    //apm:__pkg__ //apm/private:__pkg__ //examples/hello:__pkg__ >&2

  LC_ALL=C tar --format=gnu --sort=name --mtime="@$timestamp" \
    --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX,go-w' \
    --directory="$stage" --create --file=- "$stem" |
    gzip -n
)

main() {
  local tag=${1:?pass a release tag} output=${2:?pass an output directory}
  local version stem archive
  version=$(tools/release/check-tag.sh "$tag")
  stem="rules_apm-$version"
  archive="$stem.tar.gz"

  mkdir -p "$output"
  write_notes "$version" "$output/notes.md"
  write_archive "$stem" > "$output/$archive"
  (
    cd "$output"
    sha256sum "$archive" > "$archive.sha256"
  )
}

main "$@"
