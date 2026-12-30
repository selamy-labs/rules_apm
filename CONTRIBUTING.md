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
