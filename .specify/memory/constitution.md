# rules_apm Constitution

1. **Manifest and lockfile.** `apm.yml` and `apm.lock.yaml` are the sole source
   of truth for plugin configuration and dependencies. BUILD files declare
   inputs and targets.
2. **Hermetic builds.** Verify pinned tool downloads by checksum. Build
   actions use declared inputs and run without network access.
3. **Public compatibility.** Use semantic versioning for the documented
   public API and start the changelog with the first release.
4. **Required checks.** Keep the required check set as small as possible while
   covering the supported platforms and release guarantees.
5. **Evidence for APM behavior.** Back every claim about APM behavior with a
   test against the pinned release.
6. **Public examples.** Use invented plugins and public fixtures throughout.
   Omit references to downstream users.

For each feature, specify what and why, clarify, plan, file tasks as linked
issues, implement, and converge until the spec and code agree. The architecture
overview links to feature specs. Amend these principles in a reviewed change.

**Version** 1.0.0 · **Ratified and last amended** 2026-12-30
