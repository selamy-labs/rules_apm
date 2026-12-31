"""Analysis tests and toolchain helper for apm_pack without a lockfile."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")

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

def _no_lockfile_action_inputs_test_impl(ctx):
    env = analysistest.begin(ctx)
    pack_action = [
        action
        for action in analysistest.target_actions(env)
        if action.mnemonic == "ApmPack"
    ][0]

    inputs = [file.basename for file in pack_action.inputs.to_list()]

    asserts.true(env, "apm.yml" in inputs)
    asserts.false(env, "apm.lock.yaml" in inputs)
    return analysistest.end(env)

no_lockfile_action_inputs_test = analysistest.make(_no_lockfile_action_inputs_test_impl)

def _lockfile_in_srcs_without_attr_test_impl(ctx):
    env = analysistest.begin(ctx)

    asserts.expect_failure(
        env,
        "srcs must contain distinct files other than the manifest and lockfile",
    )
    return analysistest.end(env)

lockfile_in_srcs_without_attr_test = analysistest.make(
    _lockfile_in_srcs_without_attr_test_impl,
    expect_failure = True,
)

def _deps_without_lockfile_test_impl(ctx):
    env = analysistest.begin(ctx)

    asserts.expect_failure(env, "deps requires lockfile")
    return analysistest.end(env)

deps_without_lockfile_test = analysistest.make(
    _deps_without_lockfile_test_impl,
    expect_failure = True,
)
