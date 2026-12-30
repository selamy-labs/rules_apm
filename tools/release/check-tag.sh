#!/usr/bin/env bash
set -euo pipefail

tag=${1:?pass a release tag}
version=$(buildozer 'print version' //MODULE.bazel:%module)
if [[ -z "$version" || "$version" == '(missing)' ]]; then
  echo 'MODULE.bazel must declare a module version.' >&2
  exit 1
fi
if [[ "$tag" != "v$version" ]]; then
  printf 'Release tag %s must match v%s from MODULE.bazel.\n' "$tag" "$version" >&2
  exit 1
fi
printf '%s\n' "$version"
