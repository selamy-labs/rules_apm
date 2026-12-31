"""Analysis tests for apm_pack lockfile hub validation and offline action inputs."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load("//apm/private:from_lock.bzl", "ApmLockHubInfo")

def _fake_hub_impl(ctx):
    dep_file = ctx.file.dep_file
    return [
        DefaultInfo(files = depset([dep_file])),
        ApmLockHubInfo(
            manifest = str(ctx.attr.manifest.label),
            lockfile = str(ctx.attr.lockfile.label),
            dependencies = [struct(
                kind = "remote",
                key = "example/repo#" + "1" * 40,
                files = depset([dep_file]),
                mappings = [struct(relative = "SKILL.md", file = dep_file)],
            )],
        ),
    ]

fake_hub = rule(
    implementation = _fake_hub_impl,
    attrs = {
        "dep_file": attr.label(allow_single_file = True, mandatory = True),
        "lockfile": attr.label(allow_single_file = True, mandatory = True),
        "manifest": attr.label(allow_single_file = True, mandatory = True),
    },
)

def _hub_action_inputs_test_impl(ctx):
    env = analysistest.begin(ctx)
    pack_action = [
        action
        for action in analysistest.target_actions(env)
        if action.mnemonic == "ApmPack"
    ][0]

    inputs = [file.basename for file in pack_action.inputs.to_list()]

    asserts.true(env, "SKILL.md" in inputs)
    return analysistest.end(env)

hub_action_inputs_test = analysistest.make(_hub_action_inputs_test_impl)

def _non_hub_deps_test_impl(ctx):
    env = analysistest.begin(ctx)

    asserts.expect_failure(env, "deps must reference a verified lockfile hub")
    return analysistest.end(env)

non_hub_deps_test = analysistest.make(_non_hub_deps_test_impl, expect_failure = True)

def _mismatched_hub_test_impl(ctx):
    env = analysistest.begin(ctx)

    asserts.expect_failure(env, "deps lockfile hub does not match manifest and lockfile")
    return analysistest.end(env)

mismatched_hub_test = analysistest.make(_mismatched_hub_test_impl, expect_failure = True)
