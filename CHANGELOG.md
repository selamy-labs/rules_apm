# Changelog

## Unreleased

- Add `apm.from_lock` and a dependency hub for direct GitHub packages and
  same-module local APM packages pinned by APM 1.0.2.

## 0.1.0

- Package locked APM projects as Agent Plugins v1 bundles with an archive
  output and an unpacked directory output.
- Register checksum-pinned APM toolchains for Linux and macOS on x86-64 and Arm64,
  and Windows on x86-64.
- Replace the prerelease toolchain label `@rules_apm//apm/toolchains:type` with
  `@rules_apm//apm:toolchain_type` wherever you reference it in Bazel files.
- Publish the documented Bazel rule, provider, and module extension for consumers.
