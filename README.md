# rules_apm

Bazel rules for packaging a locked [Microsoft APM][apm] project as an Agent
Plugins v1 bundle. Use the archive as a package artifact or pass the directory
to a build rule that assembles an image or install tree.

```mermaid
flowchart LR
    A["apm.yml + apm.lock.yaml + skills"] --> B["apm_pack"]
    B --> C[".tar.gz archive"]
    B --> D["Plugin directory"]
    D --> E["Image or install tree"]
```

**Initial version.** Use a local checkout of `rules_apm` with Bazel 9.

## Quick start

Create a project next to your `rules_apm` checkout. Add the module in `MODULE.bazel`.

```starlark
bazel_dep(name = "rules_apm", version = "0.1.0")
local_path_override(module_name = "rules_apm", path = "../rules_apm")
```

Define the pack target in `BUILD.bazel`.

```starlark
load("@rules_apm//apm:defs.bzl", "apm_pack")

apm_pack(
    name = "plugin",
    manifest = "apm.yml",
    lockfile = "apm.lock.yaml",
    srcs = glob(["skills/**"]),
)
```

Create `apm.yml`.

```yaml
name: sample-sorting
version: 0.1.0
description: Sort an example collection of rock samples.
dependencies: {}
```

Create `apm.lock.yaml`.

```yaml
lockfile_version: "1"
apm_version: 1.0.2
dependencies: []
```

Create `skills/sort-samples/SKILL.md`.

```markdown
---
name: sort-samples
description: Sort an example collection of rock samples.
---

Group rock samples by color, then order each group by size.
```

```sh
bazel build //:plugin --output_groups=+directory,+packed_primitives
```

Look in `bazel-bin/` for `plugin.tar.gz`, the `plugin.plugin/` directory, and
`plugin.primitives.json`. In Starlark, use `ApmPackInfo` to get the archive,
directory artifact, manifest path (`plugin.json`, relative to the directory),
and the JSON packed parts inventory. The inventory contains `schema_version`
and a path-sorted `parts` array of `kind` and `path` entries. The archive is
the default output. The output groups also work with `filegroup`.

See the [API reference](docs/api.md) and the [standalone example](examples/hello)
for a fixture that includes an already deployed dependency.

## Supported inputs and platforms

- Agent Plugins v1 bundles contain skills and MCP configuration. APM rejects
  primitives that this format cannot carry, such as hooks and instructions.
- Supply `apm.yml`, `apm.lock.yaml`, and the contents to package in `srcs`.
  For a project with dependencies, run APM separately to resolve and install
  them, then include the deployed files recorded in the lockfile. With APM
  v1.0.2 a declared dependency missing from the lockfile is warned about and
  omitted.
- Toolchains pin [APM v1.0.2][apm-release] by SHA-256 for Linux and macOS
  (x86-64 and Arm64) and Windows (x86-64). The module registers them
  automatically. The public toolchain type is `@rules_apm//apm:toolchain_type`.
  The public module extension entry point is
  `use_extension("@rules_apm//:extensions.bzl", "apm")`.
- Bazel downloads the tools during dependency setup. Packing stages only
  declared inputs, uses an isolated APM home, runs APM in offline mode, and
  requests a network-blocked sandbox.

## Archive reproducibility

The plugin archive produced by `apm_pack` preserves APM's file paths, bytes,
and tar metadata. The rule orders entries by case-sensitive POSIX path
components, including on Windows. The five-platform CI matrix packs the
mixed-case example twice with each of Python 3.10.12, 3.12, and 3.14 and checks
one shared SHA-256 digest.
Inputs such as file line endings or executable permissions can affect what
APM packs and therefore the digest.

The release source archive contains the `rules_apm` module used by Bazel and
has its own reproducibility requirement.

## Toolchain design

Bazel 9 is the compatibility baseline so the module and its standalone example
can share one tested bzlmod and lockfile setup. `REPO.bazel` keeps the
standalone example out of root package discovery. CI uses the version in
`.bazelversion`. The packing runner uses the Python toolchain selected for
the Bazel execution platform and supports Python 3.10.12 or newer with
`tarfile` extraction filters. It uses only the standard library. If your
build configures no Python toolchain, `rules_python` downloads its hermetic
default (Python 3.11.14 in `rules_python` 1.9.0). Bazel can reuse a compatible
toolchain your build already uses without a separate Python download for APM.

The rule layout follows [rules_pkg][rules-pkg], with separate public rules,
examples, and generated API docs. The toolchain setup follows the bzlmod
pattern in [rules_python][rules-python]. Versioned source archives and Bazel
Central Registry entries from [rules_pkg releases][rules-pkg-releases] are the
release model.

## License

[Apache License 2.0](LICENSE)

[apm]: https://github.com/microsoft/apm
[apm-release]: https://github.com/microsoft/apm/releases/tag/v1.0.2
[rules-pkg]: https://github.com/bazelbuild/rules_pkg
[rules-pkg-releases]: https://github.com/bazelbuild/rules_pkg/releases
[rules-python]: https://github.com/bazel-contrib/rules_python/blob/main/docs/toolchains.md
