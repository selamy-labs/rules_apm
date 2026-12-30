# Contributing

Use Bazelisk from the repository root so it picks up the Bazel version in
`.bazelversion`. Run the repository tests and build the API reference.

```sh
bazel test --jobs=4 --lockfile_mode=error //...
bazel build --jobs=4 --lockfile_mode=error //docs:api
```

If the public API changes, copy `bazel-bin/docs/api.generated.md` to
`docs/api.md` and remove trailing blank lines. CI compares the checked-in
reference with the generated file.

The example is its own Bazel module. Run its bundle test from the
example directory to exercise the released APM executable.

```sh
cd examples/hello
bazel test --jobs=4 --lockfile_mode=error //...
```

A test lives beside the code it tests, in the same Bazel package.

Lay out each test as arrange, act, assert. Give each case one behavior and
name it for that behavior. Parameterize cases that share the same test steps.

Format Bazel files with Buildifier 8.2.1 and YAML with Prettier 3.8.1. Include
a small example or test for behavior changes. Use invented plugin names and
fixture contents that can be shared publicly.

## Feature specifications

Use [Spec Kit v1.5.1](https://github.com/github/spec-kit/releases/tag/v1.5.1).
Run the following from the repository root. Replace `none` with your agent's
integration key to install its commands or skills locally. Confirm the
interactive merge to preserve the checked-in constitution and templates.

```sh
uvx --from git+https://github.com/github/spec-kit.git@v1.5.1 specify init --here --integration none --script py
```

Use your agent's Spec Kit steps to specify, clarify, plan, turn tasks into
linked GitHub issues, implement, and converge. Feature records live in
`specs/`. Keep any working `tasks.md`, generated agent commands and skills,
and other generated setup files local. Stage only project records under
`.specify/memory/`, `.specify/templates/`, and `specs/`.

If your integration uses a different output path, add the path to your local
Git exclude file (`git rev-parse --git-path info/exclude`).

## Versioning and releases

The public API covers the documented rules and load paths, rule attributes
(including types, defaults and requiredness), outputs and output groups,
providers and their fields, toolchain types, and the module extension and
its documented interface. Everything under `private/` is internal.

Release tags use `v<version>` and must match `MODULE.bazel`. The first
release is `v0.1.0`. During `0.x`, use the Conventional Commit titles of the
included pull requests to select the bump. A breaking-change title
(`type!:` or `type(scope)!:`) takes precedence and raises the minor version
with the patch reset to zero. Compatible changes, including compatible
features and fixes, raise the patch. Publish `1.0.0` once APM version
selection (#5), the lockfile extension (#6), and the public API (#9) have
settled.

Update `MODULE.bazel` and add a matching `## <version>` entry to
`CHANGELOG.md` before tagging. With Buildozer 8.2.1 on PATH, use
`tools/release/check-tag.sh v0.1.0` from the repository root to verify the
first tag. After the tag check and all five CI machines pass, the release
workflow publishes the source archive, its SHA-256 checksum, and the
changelog notes with the supported Bazel range and default APM version.

For a dry run from a clean Linux checkout, run
`tools/release/build-assets.sh v0.1.0 /path/to/output` to build the same
assets locally. Release archives retain the hello example inputs and omit
repository test sources and fixtures. In shared BUILD files, put the
repository-only declarations below `# Repository tests` so the release script
can omit them from the archived copy.

## Registry dry run

The [Publish to BCR templates](https://github.com/bazel-contrib/publish-to-bcr/tree/main/templates)
in [`.bcr/`](.bcr/) use the tagged release archive and its versioned directory.
The presubmit resolves the public toolchain type and builds the hello plugin
from the archive on the supported platforms.

Use Publish to BCR's `create-entry` command with a disposable local clone of
the registry. Pass `.bcr` as `--templates-dir` and the directory containing the
release archive as `--local-artifact-path`. Set `--github-repository` to
`selamy-labs/rules_apm` and pass the release's tag and module version using
`--tag` and `--module-version`. From the local registry, run
`bazel run --jobs=4 //tools:bcr_validation -- --check=rules_apm@0.1.0`
with the version from the dry run.

The checked-in maintainer display name, GitHub login, and ID are intentionally
invalid placeholders. Maintainer validation requires an approved public
identity before a registry submission.

## Python checks

Format Python files with Black 26.12.0 and sort imports in the Google style with
Ruff 0.17.8 (`pyproject.toml`). Only modules and packages may be imported,
except from `typing`, `collections.abc`, and `typing_extensions`.

```sh
ruff check --fix . && black .
```

Every Python script defines a `main()` function. End the script with
`if __name__ == "__main__":` followed by a single call, such as
`sys.exit(main())`. Run `python3 tools/check_imports.py` to check imports and
entry points.

Ruff limits each function to cyclomatic complexity 10, 5 arguments, 10 branches,
6 return statements, and 50 statements. complexipy 8.0.1 limits cognitive
complexity to 10.

```sh
git ls-files -z '*.py' | xargs -0 complexipy --max-complexity-allowed 10 --failed
python3 -m unittest complexity_test
```
