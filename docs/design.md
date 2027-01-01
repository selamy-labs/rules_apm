# Packaging design

```mermaid
flowchart LR
    A["apm.yml + apm.lock.yaml + skills"] --> B["apm_pack"]
    B --> C[".tar.gz archive"]
    B --> D["Plugin directory"]
    D --> E["Image or install tree"]
```

## Toolchain design

Bazel 9 lets the module and its standalone example share one tested module
and lockfile setup. `REPO.bazel` keeps the standalone example out of root
package discovery. CI uses the version in `.bazelversion`.

The module registers its platform toolchains automatically. The public
toolchain type is `@rules_apm//apm:toolchain_type`, and the public module
extension is `use_extension("@rules_apm//:extensions.bzl", "apm")`. See the
[API reference](api.md) for the repositories the extension creates.

Bazel fetches the pinned APM CLI and runs the packing program with the
selected Python toolchain. Because the wrapper writes RFC 1952/1951 stored
DEFLATE blocks over a case-sensitively sorted GNU tar stream, it produces the
same archive bytes from the same inputs on every supported machine and Python
version.
The Python standard library handles temporary workspaces, subprocesses, and
tar extraction across the supported platforms.
The packing action stages only declared files, uses an isolated APM home,
runs APM offline, and requests a network-blocked sandbox.

The rule layout follows [rules_pkg][rules-pkg], with separate public rules,
examples, and generated API docs. The toolchain setup follows the Bazel module
pattern in [rules_python][rules-python]. The release model follows
[rules_pkg releases][rules-pkg-releases], with versioned source archives and
Bazel Central Registry entries.

## Archive reproducibility

`apm_pack` preserves APM's file paths, bytes, and tar metadata. It orders
archive entries by case-sensitive POSIX path components and wraps the GNU tar
stream in RFC 1952/1951 stored DEFLATE blocks, avoiding platform- and
runtime-specific zlib/zlib-ng compression differences (including Windows
Python 3.14) at the cost of uncompressed archive size. The five-platform CI
matrix packs the mixed-case fixture in `apm/testdata/` twice per runner and
packs `examples/hello` on Python 3.9.25, 3.10.11, 3.12, and 3.14, asserting the
same canonical SHA-256 digest on every machine and runtime. Because switching
to stored DEFLATE blocks changes archive bytes once in `0.2.0`, consumers who
lock `plugin.tar.gz` SHA-256 checksums must update those values. Selecting
`archive_format = "zip"` writes the same sorted regular files as stored ZIP
entries with a fixed timestamp and Unix file modes, giving identical `.zip`
bytes across supported platforms and Python versions. File line
endings and executable permissions can affect what APM packs and therefore
change the digest.

The release source archive that Bazel downloads has its own checksum. See
[versioning and releases](../CONTRIBUTING.md#versioning-and-releases) for how
the source archive is built.

[rules-pkg]: https://github.com/bazelbuild/rules_pkg
[rules-pkg-releases]: https://github.com/bazelbuild/rules_pkg/releases
[rules-python]: https://github.com/bazel-contrib/rules_python/blob/main/docs/toolchains.md

## Lockfile dependencies

The [lockfile specification](../specs/006-apm-from-lock/spec.md) and
[implementation plan](../specs/006-apm-from-lock/plan.md) describe the Bzlmod
interface, package verification, and offline staging.
