# Plan for the public API and first release

**Branch** `001-public-api-semver` · **Specification** [Public API and semantic versioning](./spec.md)

## API design and verification

Keep the public loaders at `apm/defs.bzl` and `extensions.bzl`. Make the public
API reference explicit about the supported attributes, provider fields, output
groups, extension usage, and toolchain registration. Apply private Starlark
load and package visibility where needed. Define the canonical type in
`apm/BUILD.bazel` and point both the rule and platform toolchain declarations
to it. Keep the public registration pattern `@rules_apm//apm/toolchains:all`.

Emit the versioned inventory from the pack runner using the extracted bundle.
Verify the provider, public loads and canonical toolchain from the example
module. Exercise the inventory on the pinned APM release and check its shape,
ordering, and ability to grow with another kind. For path ordering, verify that
permuting valid input paths produces the same order. Keep the mixed-case
investigation against the real APM CLI and use the observed results to qualify
the plugin archive guarantee.

## Release design and verification

Document the bump rule in `CONTRIBUTING.md`, add the `v0.1.0` changelog entry,
and include the supported Bazel range and default APM version in the release
notes. Read and verify those values from the supported-range declaration and
pinned release table when generating the notes.

Reuse the five-platform CI matrix on release tag pushes. Use Buildozer to read
the root version (`buildozer 'print version' //MODULE.bazel:%module`). Compare
the tag with `v` plus that value in the workflow gate. A missing version or
mismatched tag fails the gate. Use the same gate in parameterized checks with the real
`MODULE.bazel` format, a matching tag (`v0.1.0`) and a mismatched tag
(`v0.1.1`). Exercise the exact-match rule over generated valid version pairs.
Use local tag inputs for the tests so they need no publication permissions.

After the gate and five CI jobs pass, archive the tagged **commit** using
`git archive --format=tar` with a `rules_apm-0.1.0/` prefix,
a fixed tar umask, and `gzip -n` on the Ubuntu 24.04 runner. This uses the tracked tree, modes, and
commit timestamps, with no checkout metadata in the compressed header. The
first release publishes `rules_apm-0.1.0.tar.gz`, its SHA-256 checksum, and
notes from the matching changelog entry. A dry run compares archive bytes from
two independent clean checkouts and checks the archive root and module version
before the first publication. Keep the publishing job's write access scoped to release
assets. Registry publishing follows separately.

Generate a local registry entry with the official Publish to BCR tool from
the source, metadata, and presubmit templates under `.bcr/`. Validate the
generated entry with the registry validator. Use `//:plugin` as the hello
module target so registry presubmit can use the published example inputs.
Keep the maintainer identity as placeholders during the dry run.

## Constitution check

The API still takes project input from the manifest and lockfile, and pack
actions stay offline. Verify APM behavior with the pinned v1.0.2 executable and
public fixtures. Keep existing CI and add only checks needed to verify the
contract and prevent publishing mismatched or unstable releases.

## Work tracking

- [#9](https://github.com/selamy-labs/rules_apm/issues/9)
- [#16](https://github.com/selamy-labs/rules_apm/issues/16)
- [#17](https://github.com/selamy-labs/rules_apm/issues/17)
