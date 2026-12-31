"""Repositories and targets for the lockfile extension."""

_APM_BUILD = Label("@apm_lock_source//:BUILD.bazel")
_YAML_BUILD = Label("@apm_lock_yaml//:BUILD.bazel")
_PYTHON_BUILD = Label("@python_3_12_host//:BUILD.bazel")
_PLAN = Label("//apm/private:lock.py")
_VERIFY = Label("//apm/private:verify_inputs.py")
_RULES = Label("//apm/private:from_lock.bzl")

ApmLockHubInfo = provider(
    doc = "Verified lockfile dependency inputs produced by `apm.from_lock`.",
    fields = {
        "dependencies": "List of structs with kind, key, files, and mappings.",
        "lockfile": "Canonical label string of the authoritative apm.lock.yaml.",
        "manifest": "Canonical label string of the authoritative apm.yml.",
    },
)

_VerifiedPackageInfo = provider(
    doc = "Internal mapping of verified package-relative paths to Bazel Files.",
    fields = {
        "files": "Depset of verified files in the package.",
        "mappings": "List of structs with relative and file fields.",
    },
)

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

def _verified_remote_impl(ctx):
    prefix = "payload/"
    if ctx.label.repo_name:
        prefix = "../" + ctx.label.repo_name + "/" + prefix
    mappings = []
    for file in ctx.files.srcs:
        if not file.short_path.startswith(prefix):
            fail("Verified remote file must live under payload/: {}".format(file.short_path))
        mappings.append(struct(
            relative = file.short_path[len(prefix):],
            file = file,
        ))
    files = depset(ctx.files.srcs)
    return [
        DefaultInfo(files = files),
        _VerifiedPackageInfo(files = files, mappings = mappings),
    ]

verified_remote = rule(
    implementation = _verified_remote_impl,
    attrs = {
        "srcs": attr.label_list(allow_files = True, mandatory = True),
    },
)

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
    ctx.file(
        "BUILD.bazel",
        """load({rules}, "verified_remote")

verified_remote(
    name = "files",
    srcs = glob(["payload/**"], allow_empty = False),
    visibility = ["//visibility:public"],
)
""".format(rules = repr(str(_RULES))),
    )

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
    mappings = []
    for file in files.to_list():
        if not file.is_source or not file.short_path.startswith(prefix):
            fail("apm_files must contain source files inside {}".format(label))
        relative = file.short_path[len(prefix):]
        output = ctx.actions.declare_file(ctx.label.name + "/" + relative)
        outputs.append(output)
        mappings.append(struct(relative = relative, file = output))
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
    output_set = depset(outputs)
    return [
        DefaultInfo(files = output_set),
        _VerifiedPackageInfo(files = output_set, mappings = mappings),
    ]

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

def _verified_hub_impl(ctx):
    entries = json.decode(ctx.attr.entries)
    all_files = []
    dependencies = []
    for entry, target in zip(entries, ctx.attr.deps):
        package = target[_VerifiedPackageInfo]
        all_files.append(package.files)
        dependencies.append(struct(
            kind = entry["kind"],
            key = entry["key"],
            files = package.files,
            mappings = package.mappings,
        ))
    return [
        DefaultInfo(files = depset(transitive = all_files)),
        ApmLockHubInfo(
            manifest = ctx.attr.manifest,
            lockfile = ctx.attr.lockfile,
            dependencies = dependencies,
        ),
    ]

verified_hub = rule(
    implementation = _verified_hub_impl,
    attrs = {
        "deps": attr.label_list(providers = [_VerifiedPackageInfo]),
        "entries": attr.string(mandatory = True),
        "lockfile": attr.string(mandatory = True),
        "manifest": attr.string(mandatory = True),
    },
)

def _hub_impl(ctx):
    content = 'load({}, "verified_hub", "verified_local")\n'.format(repr(str(_RULES)))
    targets = []
    entries = []
    local_keys = json.decode(ctx.attr.local_keys)
    remote_keys = json.decode(ctx.attr.remote_keys)
    for index, source in enumerate(ctx.attr.local):
        name = "local_{}".format(index)
        targets.append(":" + name)
        entries.append({"kind": "local", "key": local_keys[str(source)]})
        content += "verified_local(name = {}, src = {}, digest = {})\n".format(
            repr(name),
            repr(str(source)),
            repr(ctx.attr.local[source]),
        )
    for target, key in zip(ctx.attr.remote, remote_keys):
        targets.append(target)
        entries.append({"kind": "remote", "key": key})
    content += """verified_hub(
    name = "files",
    deps = {deps},
    entries = {entries},
    manifest = {manifest},
    lockfile = {lockfile},
    visibility = ["//visibility:public"],
)
""".format(
        deps = repr(targets),
        entries = repr(json.encode(entries)),
        manifest = repr(ctx.attr.manifest),
        lockfile = repr(ctx.attr.lockfile),
    )
    ctx.file("BUILD.bazel", content)
    return ctx.repo_metadata(reproducible = True)

_hub = repository_rule(
    implementation = _hub_impl,
    attrs = {
        "local": attr.label_keyed_string_dict(),
        "local_keys": attr.string(mandatory = True),
        "lockfile": attr.string(mandatory = True),
        "manifest": attr.string(mandatory = True),
        "remote": attr.string_list(),
        "remote_keys": attr.string(mandatory = True),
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
    local_keys = {}
    remote = []
    remote_keys = []
    for dependency in plan:
        if "local" in dependency:
            source = Label("@@{}//{}:apm_files".format(manifest.repo_name, dependency["local"]))
            local[source] = dependency["digest"]
            local_keys[str(source)] = dependency["local_path"]
        else:
            name = "{}__git_{}".format(tag.name, len(remote))
            _remote(name = name, **dependency)
            remote.append("@{}//:files".format(name))
            subdir = "/" + dependency["subdirectory"] if dependency["subdirectory"] else ""
            remote_keys.append("{}{}#{}".format(dependency["repo"], subdir, dependency["commit"]))
    _hub(
        name = tag.name,
        local = local,
        local_keys = json.encode(local_keys),
        manifest = str(manifest),
        lockfile = str(lockfile),
        remote = remote,
        remote_keys = json.encode(remote_keys),
    )
