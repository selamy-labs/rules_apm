# rules_apm

[![CI](https://github.com/selamy-labs/rules_apm/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/selamy-labs/rules_apm/actions/workflows/ci.yml)

[Microsoft APM][apm] (Agent Package Manager) packages skills and tool configuration
as an agent plugin that an AI agent can load. `rules_apm` uses Bazel and pinned
tools to produce the same bundle bytes from the same inputs without network
access during packing, so an image build can use the bundle as an input.

## Compatibility

| Component | Support |
| --- | --- |
| Bazel | 9.0.0 or later. CI uses the version in [`.bazelversion`](.bazelversion). |
| APM | [1.0.2][apm-release], fetched and verified by Bazel. |
| Python | 3.9 or later for `apm_pack` (tested on 3.9.25, 3.10.11, 3.12, and 3.14). |
| Linux | x86-64 and Arm64 |
| macOS | x86-64 and Arm64 |
| Windows | x86-64 |

## Install

Until the Bazel Central Registry entry is published, add this to `MODULE.bazel`.
Copy the SHA-256 from the checksum file attached to the [release][release-page].

<!-- x-release-please-start-version -->
```starlark
rules_apm_version = "0.2.0"
bazel_dep(name = "rules_apm", version = rules_apm_version)
archive_override(
    module_name = "rules_apm",
    urls = ["https://github.com/selamy-labs/rules_apm/releases/download/v{0}/rules_apm-{0}.tar.gz".format(rules_apm_version)],
    sha256 = "<SHA-256 from the release checksum file>",
    strip_prefix = "rules_apm-" + rules_apm_version,
)
```
<!-- x-release-please-end -->

Once the registry entry is published, this line alone will install the module.

<!-- x-release-please-start-version -->
```starlark
bazel_dep(name = "rules_apm", version = "0.2.0")
```
<!-- x-release-please-end -->

## Quick start

In an empty directory, download the release source archive and extract
[the hello example](examples/hello), which CI builds and tests.

<!-- x-release-please-start-version -->
```sh
version=0.2.0
archive="rules_apm-$version.tar.gz"
url="https://github.com/selamy-labs/rules_apm/releases/download/v$version/$archive"
curl -fLO "$url" &&
  curl -fLO "$url.sha256" &&
  shasum -a 256 -c "$archive.sha256" &&
  tar -xzf "$archive" --strip-components=2 "rules_apm-$version/examples/hello" &&
  cd hello
```
<!-- x-release-please-end -->

Open `MODULE.bazel` in the current directory. Replace the `rules_apm`
`bazel_dep` and the `local_path_override` block with the `rules_apm`
lines from [Install](#install) for your installation method. Keep the
`rules_python` dependency for the example's tests.

The [build file](examples/hello/BUILD.bazel) calls `apm_pack` from
`@rules_apm//apm:defs.bzl` with an APM manifest, a lockfile, and skill files.
The example includes a skill from a dependency that APM has already installed.

```sh
bazel build //:plugin --output_groups=+directory,+packed_primitives
```

Bazel writes these files under `bazel-bin/`.

- `plugin.tar.gz` is the default output.
- `plugin.plugin/` is the unpacked plugin with its `plugin.json` manifest.
- `plugin.primitives.json` lists the packed parts. Each entry in the `parts`
  array has a `kind` and a `path`, and `schema_version` identifies the format.

Use `ApmPackInfo` in Starlark to read these outputs, or use the `directory`
and `packed_primitives` output groups with `filegroup`. See the
[API reference](docs/api.md) for all rule attributes and provider fields.

## Use your own project

Agent Plugins v1 can contain skills and MCP configuration. For projects with
dependencies, resolve and install them with APM first, then include the files
listed in the lockfile in `srcs`. Bazel can download tools during dependency
setup. The packing action uses only the declared files and runs APM offline.
With APM v1.0.2, a declared dependency missing from the lockfile triggers a
warning, and the build succeeds with that dependency omitted.

The module registers the pinned tools automatically. The public toolchain
type is `@rules_apm//apm:toolchain_type`, and the module extension is
`apm` at `@rules_apm//:extensions.bzl`. The
[toolchain design](docs/design.md#toolchain-design) explains how Bazel
selects and runs the tools.

The same inputs produce identical bundle bytes on all supported platforms and
across Python 3.9 or later (tested on 3.9.25, 3.10.11, 3.12, and 3.14,
including Windows Python 3.14), even with mixed-case skill paths.
Upgrading to `0.2.0` changes `plugin.tar.gz` bytes once to stored-block gzip,
so update any locked plugin archive SHA-256 checksums.

File paths, line endings, and executable permissions can affect the bundle
bytes. Plugin archive reproducibility is separate from the release source
archive checksum; see [archive reproducibility](docs/design.md#archive-reproducibility).

## Versioning

During `0.x`, a breaking change raises the middle number and resets the
patch number to zero. Compatible changes raise the patch number. See the
[changelog](CHANGELOG.md) for release notes.

## Project links

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Apache License 2.0](LICENSE)

[apm]: https://github.com/microsoft/apm
[apm-release]: https://github.com/microsoft/apm/releases/tag/v1.0.2
<!-- x-release-please-start-version -->
[release-page]: https://github.com/selamy-labs/rules_apm/releases/tag/v0.2.0
<!-- x-release-please-end -->
