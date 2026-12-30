# Contributing

Use Bazelisk from the repository root so it picks up the Bazel version in
`.bazelversion`. Run the analysis tests and build the API reference.

```sh
bazel test --jobs=4 --lockfile_mode=error //tests:all
bazel build --jobs=4 --lockfile_mode=error //docs:api
```

If the public API changes, copy `bazel-bin/docs/api.generated.md` to
`docs/api.md` and remove trailing blank lines. CI compares the checked-in
reference with the generated file.

The example is its own Bazel module and exercises the released APM executable.
Run it from the example directory.

```sh
cd examples/hello
bazel test --jobs=4 --lockfile_mode=error //:pack_test
```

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
