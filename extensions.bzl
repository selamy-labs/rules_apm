"""Lazy repositories for the upstream APM distributions."""

load("@bazel_tools//tools/build_defs/repo:http.bzl", "http_archive")
load("//apm/private:releases.bzl", "APM_RELEASES", "APM_VERSION")

def _apm_impl(module_ctx):
    for platform, sha256 in APM_RELEASES.items():
        stem = "apm-" + platform
        windows = platform.startswith("windows-")
        extension = "zip" if windows else "tar.gz"
        executable = "apm.exe" if windows else "apm"
        http_archive(
            name = stem.replace("-", "_"),
            urls = ["https://github.com/microsoft/apm/releases/download/v{}/{}.{}".format(APM_VERSION, stem, extension)],
            sha256 = sha256,
            strip_prefix = stem,
            build_file_content = """
exports_files(["{executable}"])
filegroup(
    name = "runtime",
    srcs = glob(["_internal/**"], allow_empty = False),
    visibility = ["//visibility:public"],
)
""".format(executable = executable),
        )
    return module_ctx.extension_metadata(reproducible = True)

apm = module_extension(implementation = _apm_impl)
