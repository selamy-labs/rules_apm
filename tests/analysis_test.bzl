"""Analysis tests for the rule's output, action inputs, and path validation."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load("//apm:defs.bzl", "ApmPackInfo")

def _output_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)

    archive = target[ApmPackInfo].archive
    default_outputs = target[DefaultInfo].files.to_list()

    asserts.equals(env, ([archive], "plugin.tar.gz", False), (default_outputs, archive.basename, archive.is_directory))
    return analysistest.end(env)

output_test = analysistest.make(_output_test_impl)

def _directory_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    bundle = target[ApmPackInfo]

    outputs = target[OutputGroupInfo]

    asserts.equals(
        env,
        (
            [bundle.directory],
            [bundle.packed_primitives],
            "plugin.plugin",
            True,
            "plugin.json",
            "plugin.primitives.json",
        ),
        (
            outputs.directory.to_list(),
            outputs.packed_primitives.to_list(),
            bundle.directory.basename,
            bundle.directory.is_directory,
            bundle.manifest_path,
            bundle.packed_primitives.basename,
        ),
    )
    return analysistest.end(env)

directory_test = analysistest.make(_directory_test_impl)

def _lock_input_test_impl(ctx):
    env = analysistest.begin(ctx)
    pack_action = [action for action in analysistest.target_actions(env) if action.mnemonic == "ApmPack"][0]

    inputs = [file.basename for file in pack_action.inputs.to_list()]

    asserts.true(env, "apm.lock.yaml" in inputs)
    return analysistest.end(env)

lock_input_test = analysistest.make(_lock_input_test_impl)

def _outside_project_test_impl(ctx):
    env = analysistest.begin(ctx)

    asserts.expect_failure(env, "srcs must be under the manifest directory")
    return analysistest.end(env)

outside_project_test = analysistest.make(_outside_project_test_impl, expect_failure = True)
