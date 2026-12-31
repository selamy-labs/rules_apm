# Lockfile-driven APM dependencies

**Branch** `docs/006-lockfile-design` · **Created** 2026-12-30 · **Status** Draft

## Scenarios

- **P1. Consume locked dependencies.** A Bazel project uses a hub target to
  consume one remote package and one sibling package. Changing a locked
  digest or a dependency declaration fails the build.
- **P2. Use several APM projects.** Each module imports a hub with a distinct explicit name. Projects
  may lock different versions of the same upstream dependency.
- **P3. Pack offline.** The pack rule stages the verified inputs and produces
  the existing plugin outputs without vendoring remote files.

## Requirements

- **FR-001.** `apm.from_lock` takes a unique hub name and the labels of
  `apm.yml` and `apm.lock.yaml`. The pair is the source of truth. Bazel rejects missing,
  extra, or mismatched direct dependencies and tells the user to run
  `apm lock` with APM 1.0.2 from the manifest directory. A digest mismatch
  is a verification failure.
- **FR-002.** Create one lazy external repository per remote lock row and
  one hub per project. Fetch GitHub commit archives with Bazel's downloader,
  verify the extracted package payload with the pinned APM implementation,
  and expose only verified files. Reject unsupported source types and
  dependency rows without a supported package digest. Reject package-root
  `.apm-pin` entries, which the APM digest excludes.
- **FR-003.** Resolve local rows to Bazel labels relative to the declaring
  manifest in its own module. Check the package digest against the tracked
  files and fail on module escapes or incomplete inputs.
- **FR-004.** Restrict network access to repository setup. Build actions
  consume declared inputs and run offline. Preserve the v0.1.0 public
  API and leave APM deployment and packing to their respective rules.

## Success criteria

- The standalone example builds a hub target with one verified remote
  dependency and one sibling package.
- A changed content hash and a stale manifest each fail through the same
  entry point with distinct diagnostics.
- The final pack integration builds with repository fetching disabled
  after prefetch and produces the expected skill inventory.

## Clarifications

The first slice exposes verified source files. It accepts direct,
GitHub packages or standalone skill directories and same-module local package
directories in a version 4 lock. APM 1.0.2's earlier schemas can represent
empty locks. Packages can declare empty dependency lists, and installed
locks can include deployment receipts. Transitive resolution, additional
source formats, and constructing APM's offline deployment view follow
separately.
