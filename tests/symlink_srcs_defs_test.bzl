"""Test helpers for symlinked apm_pack sources."""

_TOOLCHAIN = Label("//apm:toolchain_type")

def _apm_tool_impl(ctx):
    tool = ctx.toolchains[_TOOLCHAIN]
    runfiles = ctx.runfiles(files = [tool.executable], transitive_files = tool.runtime)
    return [
        DefaultInfo(
            files = depset([tool.executable]),
            runfiles = runfiles,
        ),
    ]

apm_tool = rule(
    implementation = _apm_tool_impl,
    toolchains = [_TOOLCHAIN],
)

def _symlink_file_impl(ctx):
    output = ctx.actions.declare_file(ctx.attr.out)
    ctx.actions.symlink(output = output, target_file = ctx.file.target)
    return [DefaultInfo(files = depset([output]))]

symlink_file = rule(
    implementation = _symlink_file_impl,
    attrs = {
        "out": attr.string(mandatory = True),
        "target": attr.label(allow_single_file = True, mandatory = True),
    },
)

def _unresolved_symlink_file_impl(ctx):
    output = ctx.actions.declare_symlink(ctx.attr.out)
    ctx.actions.symlink(output = output, target_path = ctx.attr.target_path)
    return [DefaultInfo(files = depset([output]))]

unresolved_symlink_file = rule(
    implementation = _unresolved_symlink_file_impl,
    attrs = {
        "out": attr.string(mandatory = True),
        "target_path": attr.string(mandatory = True),
    },
)
