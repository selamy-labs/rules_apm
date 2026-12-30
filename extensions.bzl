"""Lazy repositories for the upstream APM distributions."""

load("@bazel_tools//tools/build_defs/repo:http.bzl", "http_archive")
load("//apm/private:from_lock.bzl", "declare_lock")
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
    names = {"apm_" + platform.replace("-", "_"): True for platform in APM_RELEASES}
    for mod in module_ctx.modules:
        for tag in mod.tags.from_lock:
            if tag.name in names or "__git_" in tag.name:
                fail("from_lock requires a unique hub repository name: {}".format(tag.name))
            names[tag.name] = True
            declare_lock(module_ctx, tag)
    return module_ctx.extension_metadata(reproducible = True)

apm = module_extension(
    implementation = _apm_impl,
    tag_classes = {
        "from_lock": tag_class(
            attrs = {
                "name": attr.string(default = "apm_deps"),
                "manifest": attr.label(mandatory = True),
                "lockfile": attr.label(mandatory = True),
            },
        ),
    },
)
