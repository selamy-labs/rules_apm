"""Internal APM toolchain and registration targets."""

load("//apm/private:releases.bzl", "APM_RELEASES")

visibility("private")

def _apm_toolchain_impl(ctx):
    return [platform_common.ToolchainInfo(
        executable = ctx.file.apm,
        runtime = ctx.attr.runtime[DefaultInfo].files,
        runner = ctx.attr._runner[DefaultInfo].files_to_run,
    )]

_apm_toolchain = rule(
    implementation = _apm_toolchain_impl,
    attrs = {
        "apm": attr.label(allow_single_file = True, mandatory = True),
        "runtime": attr.label(mandatory = True),
        "_runner": attr.label(
            default = "//apm/private:pack",
            # Keep the Python runner on the platform selected for APM.
            cfg = "exec",
            executable = True,
        ),
    },
)

def declare_toolchains(name):
    """Declare one implementation per release archive.

    Args:
        name: Prefix for the registered target names.
    """
    for platform in APM_RELEASES:
        os, cpu = platform.split("-")
        platform_id = platform.replace("-", "_")
        target = name + "_" + platform_id
        repo = "@apm_{}//:".format(platform_id)
        executable = "apm.exe" if os == "windows" else "apm"
        _apm_toolchain(
            name = target + "_impl",
            apm = repo + executable,
            runtime = repo + "runtime",
        )
        native.toolchain(
            name = target,
            exec_compatible_with = [
                "@platforms//cpu:" + ("aarch64" if cpu == "arm64" else cpu),
                "@platforms//os:" + ("osx" if os == "darwin" else os),
            ],
            toolchain = ":" + target + "_impl",
            toolchain_type = Label("//apm:toolchain_type"),
        )
