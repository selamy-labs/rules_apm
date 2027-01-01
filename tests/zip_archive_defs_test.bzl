"""Analysis tests for apm_pack archive_format selection."""

load("@bazel_skylib//lib:unittest.bzl", "analysistest", "asserts")
load("//apm:defs.bzl", "ApmPackInfo")

def _zip_output_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    info = target[ApmPackInfo]

    asserts.equals(env, "zip_fixture.zip", info.archive.basename)
    asserts.equals(env, [info.archive], target[DefaultInfo].files.to_list())
    asserts.false(env, info.archive.is_directory)
    return analysistest.end(env)

zip_output_test = analysistest.make(_zip_output_test_impl)

def _default_tar_gz_output_test_impl(ctx):
    env = analysistest.begin(ctx)
    target = analysistest.target_under_test(env)
    info = target[ApmPackInfo]

    asserts.equals(env, "tar_fixture.tar.gz", info.archive.basename)
    asserts.equals(env, [info.archive], target[DefaultInfo].files.to_list())
    return analysistest.end(env)

default_tar_gz_output_test = analysistest.make(_default_tar_gz_output_test_impl)
