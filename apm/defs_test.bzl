"""Analysis tests for the rule's output, action inputs, and path validation."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load("//apm:defs.bzl", "ApmPackInfo")

_OUTPUT_CASES = {
    "default_output_is_archive": lambda target: (
        [target[ApmPackInfo].archive],
        target[DefaultInfo].files.to_list(),
    ),
    "archive_basename": lambda target: ("plugin.tar.gz", target[ApmPackInfo].archive.basename),
    "archive_is_file": lambda target: (False, target[ApmPackInfo].archive.is_directory),
    "directory_output_group": lambda target: (
        [target[ApmPackInfo].directory],
        target[OutputGroupInfo].directory.to_list(),
    ),
    "packed_primitives_output_group": lambda target: (
        [target[ApmPackInfo].packed_primitives],
        target[OutputGroupInfo].packed_primitives.to_list(),
    ),
    "directory_basename": lambda target: ("plugin.plugin", target[ApmPackInfo].directory.basename),
    "directory_is_tree": lambda target: (True, target[ApmPackInfo].directory.is_directory),
    "manifest_path_is_relative_to_directory": lambda target: ("plugin.json", target[ApmPackInfo].manifest_path),
    "packed_primitives_basename": lambda target: ("plugin.primitives.json", target[ApmPackInfo].packed_primitives.basename),
}

def _output_case_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    compare = _OUTPUT_CASES[ctx.attr.case]

    expected, actual = compare(target)

    asserts.equals(env, expected, actual)
    return analysistest.end(env)

_output_case_test = analysistest.make(
    _output_case_test_impl,
    attrs = {"case": attr.string(mandatory = True)},
)

def output_tests(target_under_test):
    for case in _OUTPUT_CASES:
        _output_case_test(
            name = case + "_test",
            case = case,
            target_under_test = target_under_test,
        )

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
