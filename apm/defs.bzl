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

ApmPackInfo = provider(
    doc = "The Agent Plugin bundle produced by `apm_pack`.",
    fields = {
        "archive": "The Agent Plugin `.tar.gz` File, also available via DefaultInfo.",
        "directory": "The unpacked plugin as a Bazel directory File.",
        "manifest_path": "The plugin manifest path relative to the directory root.",
        "packed_primitives": "The JSON packed parts inventory, also available via the packed_primitives output group.",
    },
)

_TOOLCHAIN = Label("//apm:toolchain_type")

def _project_inputs(manifest, lockfile, sources):
    files = {"apm.yml": manifest.path, "apm.lock.yaml": lockfile.path}
    prefix = manifest.short_path[:-len(manifest.basename)]
    for source in sources:
        relative = source.short_path.removeprefix(prefix)
        if not source.short_path.startswith(prefix) or relative.startswith("../"):
            fail("srcs must be under the manifest directory: {}".format(source.short_path))
        if source.is_directory or relative in files:
            fail("srcs must contain distinct files other than the manifest and lockfile: {}".format(relative))
        files[relative] = source.path
    return files

def _apm_pack_impl(ctx):
    tool = ctx.toolchains[_TOOLCHAIN]
    archive = ctx.actions.declare_file(ctx.label.name + ".tar.gz")
    directory = ctx.actions.declare_directory(ctx.label.name + ".plugin")
    packed_primitives = ctx.actions.declare_file(ctx.label.name + ".primitives.json")
    project = ctx.actions.declare_file(ctx.label.name + ".apm-inputs.json")
    ctx.actions.write(project, json.encode(_project_inputs(ctx.file.manifest, ctx.file.lockfile, ctx.files.srcs)))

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
            [ctx.file.manifest, ctx.file.lockfile, project, tool.executable] + ctx.files.srcs,
            transitive = [tool.runtime],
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
    doc = """Packs a locked APM project in Agent Plugins v1 format.

The default output is `<name>.tar.gz`. The `directory` and `packed_primitives`
output groups expose `<name>.plugin/` and `<name>.primitives.json`.

The inventory is a JSON object with integer `schema_version` (currently `1`)
and a `parts` array. Each entry has a string `kind` and a unique,
case-preserving, slash-separated `path` relative to the unpacked plugin
root. Version 1 sorts entries by path with a locale-independent,
case-sensitive comparison. It lists files under `skills/` as `skill`
and `mcp.json` as `mcp` when packed, including empty MCP configurations.
Version 1 readers ignore unknown fields and part kinds.

The manifest must declare a `dependencies` mapping, which may be empty. Declare
all local plugin files and any deployed files referenced by the lockfile in
`srcs`. APM pack uses those files directly with marketplace output disabled.
""",
    attrs = {
        "manifest": attr.label(
            doc = "Single YAML file for the APM project manifest, staged as `apm.yml`. Its directory defines the project root.",
            allow_single_file = [".yaml", ".yml"],
            mandatory = True,
        ),
        "lockfile": attr.label(
            doc = "Single YAML file for the APM project lockfile, staged as `apm.lock.yaml`.",
            allow_single_file = [".yaml", ".yml"],
            mandatory = True,
        ),
        "srcs": attr.label_list(
            doc = "Plugin sources and deployed dependency files, relative to the manifest directory.",
            allow_files = True,
        ),
    },
    toolchains = [_TOOLCHAIN],
    provides = [ApmPackInfo],
)
