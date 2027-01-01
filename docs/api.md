<!-- Generated with Stardoc: http://skydoc.bazel.build -->

Build portable Agent Plugin bundles using Microsoft APM.

Implementation files under `private/` are internal.

## Toolchain and module extension

The public toolchain type is `@rules_apm//apm:toolchain_type`. The module
registers its platform toolchains through `@rules_apm//apm/toolchains:all`.

The module uses `use_extension("@rules_apm//:extensions.bzl", "apm")` to fetch
the pinned APM distributions. It generates
`apm_darwin_arm64`, `apm_darwin_x86_64`, `apm_linux_arm64`,
`apm_linux_x86_64`, and `apm_windows_x86_64`. Use `use_repo` to import any
of these repositories you reference directly.

Use `apm.from_lock(name = "my_module_deps", manifest = "//app:apm.yml", lockfile = "//app:apm.lock.yaml")`
and `use_repo(apm, "my_module_deps")` to import the dependency hub. Choose a
name unique across modules using the extension. Prefixing it with your
module name helps avoid collisions. `@my_module_deps//:files` exposes the
verified dependency inputs.

The hub reads APM 1.0.2 locks. Dependencies require a version 4 lock with
package digests. Empty dependency lists also work with the earlier schema
versions that APM 1.0.2 writes. The hub uses package inputs and ignores
license metadata and install receipts. Use `owner/repo#commit` for a GitHub
APM package, or `owner/repo/path/to/skill#commit` for a skill directory. Use a
full Git commit. Local package paths such as `../kiln` bind to a same-module
`//kiln:apm_files` target including its manifest and package files. Allow the
hub to see that target. The build verifies those files against the lock.

When declarations change, run APM 1.0.2's `apm lock` from the directory
containing `apm.yml`. Repository setup downloads GitHub archives and verifies
their package payloads. Package-root `.apm-pin` entries are rejected because
APM excludes them from its hash. Empty `apm`, `mcp`, and `lsp` lists are
allowed in a dependency package. Build actions use declared files offline.

<a id="apm_pack"></a>

## apm_pack

<pre>
load("@rules_apm//apm:defs.bzl", "apm_pack")

apm_pack(<a href="#apm_pack-name">name</a>, <a href="#apm_pack-deps">deps</a>, <a href="#apm_pack-srcs">srcs</a>, <a href="#apm_pack-archive_format">archive_format</a>, <a href="#apm_pack-lockfile">lockfile</a>, <a href="#apm_pack-manifest">manifest</a>)
</pre>

Packs an APM project in Agent Plugins v1 format.

The default output is `<name>.tar.gz`, or `<name>.zip` when
`archive_format = "zip"`. Both archive formats contain the same paths, file
contents, and executable bits. The `directory` and `packed_primitives` output
groups expose `<name>.plugin/` and `<name>.primitives.json`. The `directory`
output does not keep file modes because Bazel marks every file in a directory
output executable; use the archive output (`.tar.gz` or `.zip`) when file modes
matter, while `packed_primitives` stays a path-and-kind inventory without file
modes.

The inventory is a JSON object with integer `schema_version` (currently `1`)
and a `parts` array. Each entry has a string `kind` and a unique,
case-preserving, slash-separated `path` relative to the unpacked plugin
root. Version 1 sorts entries by path with a locale-independent,
case-sensitive comparison. It lists files under `skills/` as `skill`
and `mcp.json` as `mcp` when packed, including empty MCP configurations.
Version 1 readers ignore unknown fields and part kinds.

The manifest must declare a `dependencies` mapping, which may be empty. When
the manifest declares no dependencies, `lockfile` may be omitted and `apm_pack`
runs APM without a lockfile. When the manifest declares dependencies (or `deps`
is set), `lockfile` is required; omitting it fails the build. Declare all local
plugin files and any deployed files referenced by the lockfile in `srcs`, or
pass the verified hub target from `apm.from_lock` in `deps` to stage an offline
deployment view from a resolution-only lock. Symlinked files in `srcs` fail the
build because `apm pack` skips symlinks; replace a symlink with a regular file
or remove it from `srcs` to build the bundle. Sources under `external/` are not
checked because Bazel repository rules may materialize regular files as
symlinks. APM pack uses those files directly with marketplace output disabled.

**ATTRIBUTES**


| Name  | Description | Type | Mandatory | Default |
| :------------- | :------------- | :------------- | :------------- | :------------- |
| <a id="apm_pack-name"></a>name |  A unique name for this target.   | <a href="https://bazel.build/concepts/labels#target-names">Name</a> | required |  |
| <a id="apm_pack-deps"></a>deps |  Optional verified lockfile dependency hub target (such as `@my_deps//:files`) from `apm.from_lock`.   | <a href="https://bazel.build/concepts/labels">List of labels</a> | optional |  `[]`  |
| <a id="apm_pack-srcs"></a>srcs |  Plugin sources and deployed dependency files, relative to the manifest directory. Symlinks in `srcs` fail the build (except sources under `external/`).   | <a href="https://bazel.build/concepts/labels">List of labels</a> | optional |  `[]`  |
| <a id="apm_pack-archive_format"></a>archive_format |  Archive format for the default output: `"tar.gz"` (default) or `"zip"`.   | String | optional |  `"tar.gz"`  |
| <a id="apm_pack-lockfile"></a>lockfile |  Optional single YAML file for the APM project lockfile, staged as `apm.lock.yaml`. Required when the manifest declares dependencies or when `deps` is set; may be omitted when the manifest declares no dependencies.   | <a href="https://bazel.build/concepts/labels">Label</a> | optional |  `None`  |
| <a id="apm_pack-manifest"></a>manifest |  Single YAML file for the APM project manifest, staged as `apm.yml`. Its directory defines the project root.   | <a href="https://bazel.build/concepts/labels">Label</a> | required |  |


<a id="ApmPackInfo"></a>

## ApmPackInfo

<pre>
load("@rules_apm//apm:defs.bzl", "ApmPackInfo")

ApmPackInfo(<a href="#ApmPackInfo-archive">archive</a>, <a href="#ApmPackInfo-directory">directory</a>, <a href="#ApmPackInfo-manifest_path">manifest_path</a>, <a href="#ApmPackInfo-packed_primitives">packed_primitives</a>)
</pre>

The Agent Plugin bundle produced by `apm_pack`.

**FIELDS**

| Name  | Description |
| :------------- | :------------- |
| <a id="ApmPackInfo-archive"></a>archive |  The Agent Plugin archive File (`.tar.gz` by default, or `.zip` when `archive_format = "zip"`), also available via DefaultInfo.    |
| <a id="ApmPackInfo-directory"></a>directory |  The unpacked plugin as a Bazel directory File. Bazel marks every file in a directory output executable and does not preserve file modes; use `archive` when file modes matter.    |
| <a id="ApmPackInfo-manifest_path"></a>manifest_path |  The plugin manifest path relative to the directory root.    |
| <a id="ApmPackInfo-packed_primitives"></a>packed_primitives |  The JSON packed parts inventory, also available via the packed_primitives output group.    |
