"""Analysis tests and helpers for symlinked apm_pack sources."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")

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

def _unresolved_symlink_in_srcs_test_impl(ctx):
    env = analysistest.begin(ctx)

    asserts.expect_failure(
        env,
        "srcs must not contain symlinks: skills/quartz/unresolved.md. Replace symlinks with regular files or remove them from srcs.",
    )
    return analysistest.end(env)

unresolved_symlink_in_srcs_test = analysistest.make(
    _unresolved_symlink_in_srcs_test_impl,
    expect_failure = True,
)
