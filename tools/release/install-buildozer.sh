#!/usr/bin/env bash
set -euo pipefail

cd "${1:?pass an existing installation directory}"
curl -fsSLo buildozer https://github.com/bazel-contrib/buildtools/releases/download/v8.2.1/buildozer-linux-amd64
echo '04454a6a89c64c603027cc3371eb1c36e48727e04558e077c20ec37c9c2f831a  buildozer' | sha256sum --check
chmod +x buildozer
