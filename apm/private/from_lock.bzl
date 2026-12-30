"""Repositories and targets for the lockfile extension."""

_APM_BUILD = Label("@apm_lock_source//:BUILD.bazel")
_YAML_BUILD = Label("@apm_lock_yaml//:BUILD.bazel")
_PYTHON_BUILD = Label("@python_3_12_host//:BUILD.bazel")
_PLAN = Label("//apm/private:lock.py")
_VERIFY = Label("//apm/private:verify_inputs.py")
_RULES = Label("//apm/private:from_lock.bzl")

def _execute(ctx, script, args):
    python = "python.exe" if ctx.os.name.startswith("windows") else "python"
    script_path = ctx.path(script)
    ctx.watch(script_path)
    result = ctx.execute(
        [
            ctx.path(_PYTHON_BUILD).dirname.get_child(python),
            "-IB",
            "-c",
            "import runpy, sys; sys.path[:0] = sys.argv[1:3]; sys.argv = sys.argv[3:]; runpy.run_path(sys.argv[0], run_name='__main__')",
            ctx.path(_APM_BUILD).dirname.get_child("src"),
            ctx.path(_YAML_BUILD).dirname,
            script_path,
        ] + args,
        quiet = True,
    )
    if result.return_code:
        fail(result.stderr)
    return result.stdout

def _remote_impl(ctx):
    parent = ctx.attr.repo.split("/")[-1] + "-" + ctx.attr.commit
    prefix = parent + ("/" + ctx.attr.subdirectory if ctx.attr.subdirectory else "")
    ctx.download_and_extract(
        url = "https://codeload.github.com/{}/tar.gz/{}".format(ctx.attr.repo, ctx.attr.commit),
        output = "payload",
        stripPrefix = prefix,
        type = "tar.gz",
    )
    _execute(ctx, _VERIFY, [ctx.attr.digest, ctx.path("payload")])
    ctx.file("BUILD.bazel", """
filegroup(
    name = "files",
    srcs = glob(["payload/**"], allow_empty = False),
    visibility = ["//visibility:public"],
)
""")

_remote = repository_rule(
    implementation = _remote_impl,
    attrs = {
        "commit": attr.string(mandatory = True),
        "digest": attr.string(mandatory = True),
        "repo": attr.string(mandatory = True),
        "subdirectory": attr.string(),
    },
)

def _local_impl(ctx):
    files = ctx.attr.src.files
    label = ctx.attr.src.label
    prefix = label.package + "/" if label.package else ""
    if label.repo_name:
        prefix = "../" + label.repo_name + "/" + prefix
    paths = {}
    outputs = []
    for file in files.to_list():
        if not file.is_source or not file.short_path.startswith(prefix):
            fail("apm_files must contain source files inside {}".format(label))
        relative = file.short_path[len(prefix):]
        output = ctx.actions.declare_file(ctx.label.name + "/" + relative)
        outputs.append(output)
        paths[relative] = [file.path, output.path]
    if "apm.yml" not in paths:
        fail("apm_files must include apm.yml in {}".format(label))

    mapping = ctx.actions.declare_file(ctx.label.name + ".json")
    ctx.actions.write(mapping, json.encode(paths))
    ctx.actions.run(
        executable = ctx.attr._verify[DefaultInfo].files_to_run,
        arguments = [ctx.attr.digest, mapping.path, "--local"],
        inputs = depset([mapping], transitive = [files]),
        outputs = outputs,
        mnemonic = "VerifyApmLocalPackage",
        execution_requirements = {"block-network": "1"},
    )
    return [DefaultInfo(files = depset(outputs))]

verified_local = rule(
    implementation = _local_impl,
    attrs = {
        "digest": attr.string(mandatory = True),
        "src": attr.label(mandatory = True),
        "_verify": attr.label(
            default = Label("//apm/private:verify_inputs"),
            cfg = "exec",
            executable = True,
        ),
    },
)

def _hub_impl(ctx):
    content = 'load({}, "verified_local")\n'.format(repr(str(_RULES)))
    targets = []
    for index, source in enumerate(ctx.attr.local):
        name = "local_{}".format(index)
        targets.append(":" + name)
        content += "verified_local(name = {}, src = {}, digest = {})\n".format(
            repr(name),
            repr(str(source)),
            repr(ctx.attr.local[source]),
        )
    content += 'filegroup(name = "files", srcs = {}, visibility = ["//visibility:public"])\n'.format(
        repr(targets + ctx.attr.remote),
    )
    ctx.file("BUILD.bazel", content)
    return ctx.repo_metadata(reproducible = True)

_hub = repository_rule(
    implementation = _hub_impl,
    attrs = {
        "local": attr.label_keyed_string_dict(),
        "remote": attr.string_list(),
    },
)

def declare_lock(module_ctx, tag):
    manifest = tag.manifest
    lockfile = tag.lockfile
    if (manifest.repo_name, manifest.package, manifest.name) != (lockfile.repo_name, lockfile.package, "apm.yml") or lockfile.name != "apm.lock.yaml":
        fail("from_lock needs co-located apm.yml and apm.lock.yaml labels")
    manifest_path = module_ctx.path(manifest)
    lock_path = module_ctx.path(lockfile)
    module_ctx.watch(manifest_path)
    module_ctx.watch(lock_path)
    plan = json.decode(_execute(module_ctx, _PLAN, [
        manifest_path,
        lock_path,
        manifest.package,
    ]))
    local = {}
    remote = []
    for dependency in plan:
        if "local" in dependency:
            source = Label("@@{}//{}:apm_files".format(manifest.repo_name, dependency["local"]))
            local[source] = dependency["digest"]
        else:
            name = "{}__git_{}".format(tag.name, len(remote))
            _remote(name = name, **dependency)
            remote.append("@{}//:files".format(name))
    _hub(name = tag.name, local = local, remote = remote)
