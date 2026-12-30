# Plan for lockfile-driven APM dependencies

**Specification** [Lockfile-driven APM dependencies](./spec.md)

## Design and verification

| Precedent | How the extension works |
| --- | --- |
| rules_python 2.5.2 `pip.parse` | `_pip_impl` turns parsed requirements into lazy `whl_library` spokes and a named hub of package aliases. [`python/private/pypi/extension.bzl`](https://github.com/bazel-contrib/rules_python/blob/2.5.2/python/private/pypi/extension.bzl) |
| rules_js v3.6.1 `npm_translate_lock` | The Bzlmod handler parses and verifies the pnpm lock and calls `npm_import` for each resolved package with its integrity and dependencies. A hub supplies the linking entry points. [`npm/extensions.bzl`](https://github.com/aspect-build/rules_js/blob/v3.6.1/npm/extensions.bzl) |
| Gazelle v1.0.0-beta.2 `go_deps.from_file` | Reads `go.mod` or `go.work` and companion sums, selects module versions across modules, and declares `go_repository` with version and sum or a local replacement. [`internal/bzlmod/go_deps.bzl`](https://github.com/bazel-contrib/bazel-gazelle/blob/v1.0.0-beta.2/internal/bzlmod/go_deps.bzl) |
| rules_rust 0.76.2 `crate.from_cargo` | Supplies manifest labels and `Cargo.lock` to `cargo-bazel` and generates a hub and per-crate repositories. It also supports a separate rendering lock. [`crate_universe/extensions.bzl`](https://github.com/bazelbuild/rules_rust/blob/0.76.2/crate_universe/extensions.bzl) |

APM resolves dependencies ahead of Bazel. Use the same extension and
toolchain names as v0.1.0.

```starlark
# MODULE.bazel
apm = use_extension("@rules_apm//:extensions.bzl", "apm")
apm.from_lock(
    name = "survey_deps",
    manifest = "//survey:apm.yml",
    lockfile = "//survey:apm.lock.yaml",
)
use_repo(apm, "survey_deps")
```

Consume `@survey_deps//:files`. A local entry such as `../kiln` resolves
to `//kiln:apm_files` in the declaring module. That target declares its
tracked inputs. Verification checks those exact inputs. The extension
names each remote repository internally with the hub name and a remote-row
index in sorted identity order, such as `survey_deps__git_0`. As with
`pip.parse(hub_name = ...)`, every call supplies a hub name. A module-specific
prefix keeps names unique across a build. Each hub preserves its own pins
and its local labels' original module identity.

APM 1.0.2 writes `resolved_commit` and, for Git refs, `resolved_ref`.
A local row carries `source: local` and `local_path`, with no Git commit.
Version 4 records a framed SHA-256 digest of selected package paths and
file contents in `content_hash`. Older versions can omit the digest and
older digest streams differ. Deployment receipts, when present, describe
installed files. The planner accepts the writer's provenance and receipts
for direct packages and uses the dependency pins to resolve inputs.
Manifest targets are compared in canonical order, including supported
legacy spellings. An empty dependency list needs no package hashes, and
APM can write it in an earlier schema version. [APM lockfile](https://github.com/microsoft/apm/blob/v1.0.2/src/apm_cli/deps/lockfile.py) · [APM hashing](https://github.com/microsoft/apm/blob/v1.0.2/src/apm_cli/utils/content_hash.py)

Use the Git commit in the archive URL, then run APM's pinned package digest
implementation on the materialized files before exposing them. Bazel's
`sha256` and `integrity` arguments check archive bytes. APM's digest
cannot fill either field. The lock therefore authenticates neither the
downloaded archive as a whole nor its relationship to the claimed Git
commit. It covers the selected path/content payload and omits metadata such
as executable bits. Keep remote BUILD files from being interpreted as Bazel
code. Reject an entry named `.apm-pin` at the package root because APM skips
it in its digest. Empty dependency lists within package manifests are valid.
[Bazel downloader](https://bazel.build/rules/lib/builtins/repository_ctx#download_and_extract)

Build the standalone hub, then exercise the same interface with a changed
digest and with a stale manifest. Use an actual commit archive and a lock
generated with the pinned CLI. Run the existing five-platform matrix. For
pack integration, derive a staged deployment view from the verified files.
APM v1.0.2's offline exporter expects deployment receipts and refuses a
manifest with a direct local path. Prove the staging approach using the
pinned executable and a resolution-only lock. [#46](https://github.com/selamy-labs/rules_apm/issues/46)

## Constitution check

The manifest and lock supply dependency identities and selections. BUILD
labels supply tracked file inputs. Reuse pinned tools and deny network
access to build actions. Keep the existing public API, use public example
contents, and keep coverage on the existing CI matrix.

## Work tracking

- [#6](https://github.com/selamy-labs/rules_apm/issues/6) · Lockfile support
- [#47](https://github.com/selamy-labs/rules_apm/issues/47) · Verified dependency hub
- [#57](https://github.com/selamy-labs/rules_apm/issues/57) · Hub review repairs
- [#46](https://github.com/selamy-labs/rules_apm/issues/46) · Offline pack integration
