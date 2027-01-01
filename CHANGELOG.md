# Changelog

## [0.2.0](https://github.com/selamy-labs/rules_apm/compare/v0.1.0...v0.2.0) (2027-01-01)


### ⚠ BREAKING CHANGES

* reject symlinked source files in apm_pack ([#73](https://github.com/selamy-labs/rules_apm/issues/73))
* Upgrading to 0.2.0 changes every plugin.tar.gz archive once from zlib-compressed gzip to RFC 1952/1951 stored-block gzip, so update any locked plugin archive SHA-256 checksums.

### Features

* allow apm_pack without a lockfile when manifest has no dependencies ([#72](https://github.com/selamy-labs/rules_apm/issues/72)) ([537c196](https://github.com/selamy-labs/rules_apm/commit/537c1968135ff5390ef6fca4193d598ea151b3da)), refs [#70](https://github.com/selamy-labs/rules_apm/issues/70)
* expose verified APM lockfile dependencies ([#52](https://github.com/selamy-labs/rules_apm/issues/52)) ([bb6f213](https://github.com/selamy-labs/rules_apm/commit/bb6f2139c875cd40473bd1c710aae10a3feffa76))
* stage verified lockfile hub inputs for offline apm_pack ([#67](https://github.com/selamy-labs/rules_apm/issues/67)) ([4c6cf91](https://github.com/selamy-labs/rules_apm/commit/4c6cf91698c8e34fc6be34fd7f1c80f070cb0fec))
* support deterministic zip archive format in apm_pack ([#74](https://github.com/selamy-labs/rules_apm/issues/74)) ([644e5bf](https://github.com/selamy-labs/rules_apm/commit/644e5bfac744937bd59a44f325c6b1b986fb00ec))


### Bug fixes

* change plugin archive format to stored-block gzip; update locked checksums ([#66](https://github.com/selamy-labs/rules_apm/issues/66)) ([f2fc712](https://github.com/selamy-labs/rules_apm/commit/f2fc712f1b409bc8ebe2e2422d783bc14d74e4d5))
* exclude repository tests from release archives ([#50](https://github.com/selamy-labs/rules_apm/issues/50)) ([91263d6](https://github.com/selamy-labs/rules_apm/commit/91263d603eddddc8c9cd33a15e4cdbe26db8afce))
* reject symlinked source files in apm_pack ([#73](https://github.com/selamy-labs/rules_apm/issues/73)) ([32c8af6](https://github.com/selamy-labs/rules_apm/commit/32c8af6b26938f76b32bdf85c997cfa42d354067))


### Documentation

* specify lockfile-driven APM dependencies ([#48](https://github.com/selamy-labs/rules_apm/issues/48)) ([c1e7b73](https://github.com/selamy-labs/rules_apm/commit/c1e7b7309e09e1d731c5ee527e40ec288e68b2bc))
* verify the v0.1.0 archive checksum ([#45](https://github.com/selamy-labs/rules_apm/issues/45)) ([d800d55](https://github.com/selamy-labs/rules_apm/commit/d800d55314bee60d9c27f2be5af94fd44228db7b))

## 0.1.0

- Package locked APM projects as Agent Plugins v1 bundles with an archive
  output and an unpacked directory output.
- Register checksum-pinned APM toolchains for Linux and macOS on x86-64 and Arm64,
  and Windows on x86-64.
- Replace the prerelease toolchain label `@rules_apm//apm/toolchains:type` with
  `@rules_apm//apm:toolchain_type` wherever you reference it in Bazel files.
- Publish the documented Bazel rule, provider, and module extension for consumers.
