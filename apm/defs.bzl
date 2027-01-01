"""Build portable Agent Plugin bundles using Microsoft APM.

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
"""

load("//apm/private:from_lock.bzl", "ApmLockHubInfo")

ApmPackInfo = provider(
    doc = "The Agent Plugin bundle produced by `apm_pack`.",
    fields = {
        "archive": "The Agent Plugin archive File (`.tar.gz` by default, or `.zip` when `archive_format = \"zip\"`), also available via DefaultInfo.",
        "directory": "The unpacked plugin as a Bazel directory File. Bazel marks every file in a directory output executable and does not preserve file modes; use `archive` when file modes matter.",
        "manifest_path": "The plugin manifest path relative to the directory root.",
        "packed_primitives": "The JSON packed parts inventory, also available via the packed_primitives output group.",
    },
)

_TOOLCHAIN = Label("//apm:toolchain_type")

def _project_inputs(manifest, lockfile, sources):
    files = {"apm.yml": manifest.path}
    if lockfile:
        files["apm.lock.yaml"] = lockfile.path
    prefix = manifest.short_path[:-len(manifest.basename)]
    for source in sources:
        relative = source.short_path.removeprefix(prefix)
        if not source.short_path.startswith(prefix) or relative.startswith("../"):
            fail("srcs must be under the manifest directory: {}".format(source.short_path))
        if source.is_directory or relative in files or relative == "apm.lock.yaml":
            fail("srcs must contain distinct files other than the manifest and lockfile: {}".format(relative))
        if source.is_symlink:
            fail("srcs must not contain symlinks: {}. Replace symlinks with regular files or remove them from srcs.".format(relative))
        files[relative] = source.path
    return files

def _lock_dependencies(ctx):
    if not ctx.attr.deps:
        return [], []
    if not ctx.attr.lockfile:
        fail("deps requires lockfile")
    if len(ctx.attr.deps) != 1:
        fail("deps accepts at most one lockfile dependency hub target")
    target = ctx.attr.deps[0]
    if ApmLockHubInfo not in target:
        fail("deps must reference a verified lockfile hub from apm.from_lock: {}".format(target.label))
    hub = target[ApmLockHubInfo]
    if Label(hub.manifest) != ctx.attr.manifest.label or Label(hub.lockfile) != ctx.attr.lockfile.label:
        fail("deps lockfile hub does not match manifest and lockfile")
    serialized = []
    transitive_files = []
    for dep in hub.dependencies:
        transitive_files.append(dep.files)
        serialized.append({
            "kind": dep.kind,
            "key": dep.key,
            "files": {entry.relative: entry.file.path for entry in dep.mappings},
        })
    return serialized, transitive_files

def _apm_pack_impl(ctx):
    tool = ctx.toolchains[_TOOLCHAIN]
    archive_format = ctx.attr.archive_format
    archive = ctx.actions.declare_file(ctx.label.name + "." + archive_format)
    directory = ctx.actions.declare_directory(ctx.label.name + ".plugin")
    packed_primitives = ctx.actions.declare_file(ctx.label.name + ".primitives.json")
    project = ctx.actions.declare_file(ctx.label.name + ".apm-inputs.json")
    files = _project_inputs(ctx.file.manifest, ctx.file.lockfile, ctx.files.srcs)
    dependencies, dep_files = _lock_dependencies(ctx)
    if dependencies or archive_format != "tar.gz":
        payload = {
            "files": files,
            "dependencies": dependencies,
            "archive_format": archive_format,
        }
    else:
        payload = files
    ctx.actions.write(project, json.encode(payload))

    direct_inputs = [ctx.file.manifest, project, tool.executable] + ctx.files.srcs
    if ctx.file.lockfile:
        direct_inputs.append(ctx.file.lockfile)

    ctx.actions.run(
        executable = tool.runner,
        arguments = [
            tool.executable.path,
            project.path,
            archive.path,
            directory.path,
            packed_primitives.path,
        ],
        inputs = depset(
            direct_inputs,
            transitive = [tool.runtime] + dep_files,
        ),
        outputs = [archive, directory, packed_primitives],
        mnemonic = "ApmPack",
        execution_requirements = {"block-network": "1"},
        toolchain = _TOOLCHAIN,
    )
    return [
        DefaultInfo(files = depset([archive])),
        OutputGroupInfo(
            directory = depset([directory]),
            packed_primitives = depset([packed_primitives]),
        ),
        ApmPackInfo(
            archive = archive,
            directory = directory,
            manifest_path = "plugin.json",
            packed_primitives = packed_primitives,
        ),
    ]

apm_pack = rule(
    implementation = _apm_pack_impl,
    doc = """Packs an APM project in Agent Plugins v1 format.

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
""",
    attrs = {
        "archive_format": attr.string(
            doc = "Archive format for the default output: `\"tar.gz\"` (default) or `\"zip\"`.",
            default = "tar.gz",
            values = ["tar.gz", "zip"],
        ),
        "deps": attr.label_list(
            doc = "Optional verified lockfile dependency hub target (such as `@my_deps//:files`) from `apm.from_lock`.",
        ),
        "manifest": attr.label(
            doc = "Single YAML file for the APM project manifest, staged as `apm.yml`. Its directory defines the project root.",
            allow_single_file = [".yaml", ".yml"],
            mandatory = True,
        ),
        "lockfile": attr.label(
            doc = "Optional single YAML file for the APM project lockfile, staged as `apm.lock.yaml`. Required when the manifest declares dependencies or when `deps` is set; may be omitted when the manifest declares no dependencies.",
            allow_single_file = [".yaml", ".yml"],
        ),
        "srcs": attr.label_list(
            doc = "Plugin sources and deployed dependency files, relative to the manifest directory. Symlinks in `srcs` fail the build (except sources under `external/`).",
            allow_files = True,
        ),
    },
    toolchains = [_TOOLCHAIN],
    provides = [ApmPackInfo],
)
