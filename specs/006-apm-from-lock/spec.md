# Lockfile-driven APM dependencies

**Branch** `docs/6-apm-from-lock`

**Created** 2026-12-30

**Status** Draft for 0.2.0

**Issue** [#6](https://github.com/selamy-labs/rules_apm/issues/6)

## Scenarios

1. **P1. Build with locked remote skills.** A consumer commits an APM manifest
   and lockfile, imports the hub with `apm.from_lock`, and builds the existing
   pack target. From a clean checkout, the bundle contains the consumer's skill,
   a remote package's skill, and its locked transitive dependency's skill.
   No APM installation or deployed remote files are needed in the consumer tree.
2. **P1. Share skills between workspace packages.** A consumer and a sibling
   package have their own BUILD files. A manifest entry such as `../kiln`
   resolves to declared inputs in the sibling Bazel package. Its local
   transitive dependencies also use workspace inputs. A path outside the
   Bazel module root fails with a diagnostic.
3. **P1. Detect stale or tampered inputs.** A valid-looking but wrong package
   hash, missing transitive lock row, stale declaration, or missing or extra
   BUILD input fails before a bundle is produced. Repeating the build with
   a warm cache yields the same integrity verdict.

## Requirements

- **FR-001.** The existing `apm` module extension accepts
  `apm.from_lock(lockfile = "//app:apm.lock.yaml", manifest = "//app:apm.yml")`.
  In 0.2.0 one pair of checked-in, co-located files in the root module
  produces a hub imported with `use_repo(apm, "apm_deps")`. A second pair
  or a declaration from a non-root module fails with a diagnostic. Builds
  that use the existing vendored-input interface continue to work.
- **FR-002.** The manifest defines package configuration and direct
  dependencies. The lockfile supplies resolved identities and the transitive
  closure. Generate stable repository names from normalized locked identities
  and create one external repository per distinct remote identity in that
  closure. Reject missing, orphaned, conflicting, or ambiguous rows. The
  extension uses only locked refs and fails on pin conflicts.
- **FR-003.** For the initial remote scope, accept whole-repository APM
  packages with skills from public GitHub over HTTPS. Request the archive by
  the full locked `resolved_commit` using Bazel's downloader and verify the
  supported package payload against its version-4 `content_hash` before
  exposing any inputs. Reject a missing, invalid, or mismatching digest.
  Reject other remote sources, package subpaths, source-tree symlinks, and
  unsupported package types or selection modes with actionable diagnostics. The request
  for a commit and the package digest check are distinct parts of verification.
- **FR-004.** Resolve `source: local` directory rows from their declaring
  manifest, using the recorded anchor for transitive rows. Accept sibling
  packages within the same root module and bind them to workspace labels.
  Reject missing directories or labels, an inconsistent anchor, absolute paths,
  and paths that leave the module root, including by following symlinks.
  Validate the declared local payload against the recorded hash and stage
  only declared Bazel inputs. Local rows create no external repositories.
- **FR-005.** The hub supplies inputs to `apm_pack` by label. Use the original
  manifest and lockfile as the configuration and dependency authority. Derive
  the pack inputs or validate BUILD declarations against the APM package
  view, including both omitted and unexpected primitive files. Report the
  package, path, or declaration responsible for a mismatch. Existing pack
  outputs and `ApmPackInfo` remain compatible. The packer must preserve
  manifest-derived identity and include every supported locked skill.
- **FR-006.** Only Bazel repository fetching may access the network. The
  staging and packaging actions use declared inputs, an isolated APM
  environment, and network blocking. They leave the source checkout and
  checked-in manifest and lockfile byte-identical.
- **FR-007.** Support the tested version-4 schema emitted by pinned APM
  v1.0.2, including resolution-only `apm lock` output for the supported
  subset. Fail closed on malformed or unsupported lock data and on
  dependencies whose selected contents cannot be reproduced. APM lock
  regeneration is an explicit user operation outside the build.

## Success criteria

- **SC-001.** One clean consumer fixture with a direct remote and its
  transitive leaf creates a hub and two distinct remote repositories. Its
  bundle contains the expected three skills. Moving the fixture's upstream ref
  does not alter the selected commits or the resulting archive.
- **SC-002.** A fixture with a sibling and a transitive sibling puts both
  skills in the bundle without adding remote repositories. A second fixture
  rejects a path outside the module and a path that escapes by symlink.
- **SC-003.** A legitimate pin succeeds. A table of isolated mutations rejects
  a tampered remote hash, a changed local payload, a missing transitive row,
  a manifest dependency mismatch, and missing or extra BUILD inputs. The
  tampered remote test fails after a valid build has populated the cache and
  also with a cold cache.
- **SC-004.** After Bazel has fetched tools and archives, the end-to-end
  fixture packages with fetching disabled and build network denied. Two
  executions from the same declared inputs produce identical archive bytes.
  The source tree has no committed deployed remote files.

## Clarifications

- **Authority.** BUILD labels describe where Bazel gets inputs. APM's manifest
  and lockfile decide what belongs in the bundle. This adds an input path to
  the current pack rule and keeps composition in APM.
- **Local boundary.** The module root is the boundary. A dependency can leave
  the consumer package's directory while remaining in the same root module.
  The extension applies this boundary even where the standalone APM CLI allows
  a wider path.
- **Integrity.** The APM Git package hash covers the package payload, so
  Bazel's archive checksum parameter alone cannot establish that the package
  matches the lock. APM v1.0.2 also refuses direct local declarations when
  packing an Agent Plugin. Both behaviors are covered by the [release
  evidence](./evidence.md).
- **Open question.** Which pinned upstream verification and materialization
  entry point can reproduce APM's package view offline, across supported
  platforms, from just the fetched archive or declared sibling inputs and
  the lock? The proof in the [plan](./plan.md) gates implementation.
