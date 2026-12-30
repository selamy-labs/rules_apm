# Plan for lockfile-driven APM dependencies

**Branch** `docs/6-apm-from-lock`

**Specification** [Feature specification](./spec.md)

## Design and verification

### Public integration

```starlark
# MODULE.bazel
apm = use_extension("@rules_apm//:extensions.bzl", "apm")
apm.from_lock(manifest = "//app:apm.yml", lockfile = "//app:apm.lock.yaml")
use_repo(apm, "apm_deps")
```

The proposed BUILD interface adds `locked_inputs = "@apm_deps//:locked_inputs"`
to `apm_pack`. The hub target carries the validated manifest and lock identity,
the logical stage paths and the labels that supply those files. Check that the
pack rule's manifest and lockfile match the hub's inputs. The existing `srcs`
remain the consumer's declared inputs and are checked in this mode. Give
imports the same module-qualified label identity as the original manifest.
For directory dependencies, a conventional sibling target such as
`//kiln:apm_files` exposes the files Bazel can track. Validate that target
against the package view before accepting it. Publish only the hub and its
input target as stable entry points.

### Repository setup and action inputs

1. Read the co-located inputs by label and use a pinned upstream-compatible
   YAML and APM lock reader. Check the supported schema and declaration
   semantics before scheduling fetches. Index identities using source, host,
   repository, locked commit and package scope as applicable. Preserve
   transitive row provenance and deduplicate by identity, independent of
   row order. Validate each pinned package's supported dependency declarations
   against the locked closure, without resolving versions from the network.
2. Have `extensions.bzl` instantiate the hub and per-Git-package repositories
   lazily. Fetch a GitHub commit archive with Bazel and reuse pinned APM
   package materialization and digest verification. A Git lock row supplies
   no expected archive checksum. When verification succeeds, expose only
   verified package inputs through generated BUILD targets. Keep
   archive-provided BUILD and Starlark files out of any loaded repository.
   Apply the same digest and staging rules after warm-cache retrieval.
3. Derive each local package path from the declared edge and check it
   against the lock. Resolve real paths, check the module boundary and Bazel
   package ownership, then bind those inputs in the hub. Require non-generated
   local source and manifest inputs for this first version. Keep resolved
   host filesystem paths out of generated metadata.
4. In `apm/defs.bzl` and the existing staging flow in `apm/private/`, pass a
   manifest-derived file map to the offline pack action. Produce the CLI's
   expected deployed view in an isolated action directory. A resolution-only
   lock must work without pre-existing deployment paths. A direct local row
   needs a staged manifest projection. In the release probe, pack accepted the
   staged manifest after its direct local declaration was omitted and the
   locked deployment records and files were supplied. Derive and verify these
   records using the authoritative inputs. Prove that the action preserves
   original identity and selection, includes both local and remote skills, and
   keeps absolute paths out of the bundle.
5. Update the public API reference and add one standalone, invented consumer
   module. Keep repository semantics, packaging, and fixture changes in
   focused follow-up issues.

**Proof gate.** Exercise pinned APM v1.0.2 against an actual GitHub
commit archive and an equivalent pinned APM checkout. Identify a reusable,
pinned upstream verifier and materializer, and verify the expected version-4
tree digest after Bazel extraction. Compare installed and bundled skills from
a resolution-only lock, including the valid sibling-label case, on the
existing supported platforms. Require a wrong digest and a drifted local
payload to fail before the pack action can emit outputs. Use the pinned APM
implementation for checksum semantics. If it cannot be reused with parity,
record the upstream dependency in #6 and leave the feature behind this gate.

### Precedents

| Extension | Pattern used here | APM-specific choice |
| --- | --- | --- |
| [`pip.parse`](https://rules-python.readthedocs.io/en/latest/pypi/download.html) | A hub imported with `use_repo` hides the lazy per-package repositories and their generated BUILD labels. | The hub exposes one project's pack inputs. APM determines the pinned closure. |
| [`npm_translate_lock`](https://github.com/aspect-build/rules_js/blob/main/docs/pnpm.md) | Translate an ecosystem lock into Bazel package inputs and preserve the package manager's locked transitive selection. | Resolve nothing in Bazel. APM's Git digest needs verification of the materialized payload. |
| [`go_deps.from_file`](https://github.com/bazel-contrib/bazel-gazelle/blob/master/extensions.md) | Ingest ecosystem metadata, keep root-local paths under root-module control, and bind remote fetches to version and integrity data. | Use workspace labels for APM local paths. Match the APM payload hash with APM verification semantics. |
| [`crate.from_cargo`](https://bazelbuild.github.io/rules_rust/crate_universe_bzlmod.html#from_cargo) | Take a manifest and lockfile as labels, then generate Bazel targets from the native dependency data. | Keep one authoritative pair. Integrate with the current pack rule. |

### Verification

Use the [release probes](./evidence.md) as the pinned APM reference. Extend the
standalone fixture with the direct Git package, its transitive leaf, and
two same-workspace sibling packages. Use real Git fixtures, local archives
for offline integrity coverage, and a public invented Git fixture for the
GitHub archive parity check. Use no HTTP fakes. Arrange one fixture per
behavior, act once, and compare the resulting labels, bundle contents, or
diagnostic as one result. Parameterize malformed locks and drift cases.
Use property tests for equivalent path spellings within the workspace,
rejection of escapes, and repository-name stability under row permutations.
Use the repository's configured complexity and mutation checks where
available.

With the fixture's repositories already fetched and build network denied by
its environment, run the replay build with `--nofetch`. Check the expected
contents across two action executions using the same fetched repositories. Test the public
interface through its external consumer entry point. The planned integration
targets are:

```sh
cd examples/from_lock
bazel test --jobs=4 --lockfile_mode=error //:from_lock_test
bazel build --jobs=4 --lockfile_mode=error --nofetch //app:plugin
```

## Constitution check

- **Manifest and lockfile.** The pair is authoritative. BUILD supplies or
  verifies tracked input labels, including local bindings.
- **Hermetic builds.** Keep pinned tool archive checksums. Verify package
  payloads after Bazel fetches archives. Stage and pack with network denied.
- **Public compatibility.** Target the additive 0.2.0 API. Keep the documented
  0.1.0 input path and pack outputs working.
- **Required checks.** Extend the focused test surface and reuse the supported
  platform matrix.
- **Pinned evidence and public fixtures.** Use APM v1.0.2 and invented
  package contents. See [release evidence](./evidence.md).

## Work tracking

Parent [#6](https://github.com/selamy-labs/rules_apm/issues/6). These are the
proposed follow-up issue scopes in dependency order. Track each against this
specification when filed.

| Task | Scope | Depends on | Acceptance |
| --- | --- | --- | --- |
| T001 | Prove offline verification and staging with pinned APM in `examples/from_lock/`. | — | Reproduce the locked digest after extracting the actual GitHub archive. A wrong digest fails. Demonstrate a complete bundle from a resolution-only lock and a workspace sibling. |
| T002 | Add `from_lock` input validation and repository planning in `extensions.bzl` and `apm/private/`. | T001 | The hub and distinct transitive repository identities are stable. Unsupported, stale or incomplete declarations fail. |
| T003 | Wire verified Git archive fetching in `apm/private/`. | T001, T002 | Direct and transitive commits match the lock. Tampered pins fail on cold and warm caches. |
| T004 | Bind local rows to declared workspace labels in the hub and fixture. | T001, T002 | A sibling and its transitive sibling require no remote fetch. Escapes and BUILD drift fail. |
| T005 | Stage hub inputs in the existing offline pack path and update the public API docs. | T003, T004 | The non-vendored bundle matches the APM fixture, with existing outputs and the vendored path covered. |
