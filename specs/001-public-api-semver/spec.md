# Public API and semantic versioning

**Branch** `001-public-api-semver` · **Created** 2026-12-30 · **Status** Draft

## Scenarios

### US1 · Build against a stable public interface (P1)

A project can load the published rules and extension, use the documented toolchain,
and process packed parts it understands when new kinds are added.

### US2 · Select the next version (P2)

A contributor can determine the next version from the public compatibility
impact and the merged pull request titles.

### US3 · Verify and publish the first release (P3)

A maintainer can identify the released source and verify that a tag for a
different module version blocks publication.

## Requirements

- **FR-001** The public contract covers the documented rules and load paths, rule attributes (including types, defaults and requiredness), providers and their fields, and the module extension and its documented interface. Everything under `private/` is internal.
- **FR-002** Publish one canonical toolchain type name and an inventory format that supports adding kinds of packed parts without requiring readers to understand every kind.
- **FR-003** Tag releases as `v<version>`. Start with `v0.1.0`, matching the version already declared by the module. For subsequent `0.x` releases, breaking changes raise the minor and reset the patch to zero. Compatible changes raise the patch. Publish `1.0.0` once APM version selection, the lockfile extension, and the public API have settled. [#5](https://github.com/selamy-labs/rules_apm/issues/5), [#6](https://github.com/selamy-labs/rules_apm/issues/6), [#9](https://github.com/selamy-labs/rules_apm/issues/9)
- **FR-004** Use Conventional Commit pull request titles to determine bumps. A breaking-change marker (`type!:` or `type(scope)!:`) on any included title takes precedence. Compatible changes, including compatible features and fixes, raise the patch during `0.x`. Start `CHANGELOG.md` with the first release and list the supported Bazel range and default APM version in every release's notes.
- **FR-005** Reject a release tag unless it exactly matches the module version with the required prefix. Publish a stable source archive and checksum for the first release.

- **FR-006** Provide registry templates for the release archive and an external hello build. Require an approved public maintainer identity before submission. [#14](https://github.com/selamy-labs/rules_apm/issues/14)

## Success criteria

- The public reference and a build from a separate example module agree on the documented interface.
- Adding an unknown part kind leaves readers of the previously documented kinds working.
- With module version `0.1.0`, a check of `v0.1.0` passes and a check of `v0.1.1` fails through the same gate.
- Independent builds of the source archive from the same commit using the release tooling yield the same checksum. This requirement concerns the source archive. The pinned APM plugin archive can have a different digest on two machines for mixed-case paths, as reported in the review of #2. The comparison and resulting documentation are tracked in [#17](https://github.com/selamy-labs/rules_apm/issues/17).

## Clarifications

| Public surface | First release contract |
| --- | --- |
| Rule | `apm_pack` at `@rules_apm//apm:defs.bzl`. The attributes are `name`, required single-file labels `manifest` and `lockfile`, and the optional list of file labels `srcs` (default `[]`). |
| Outputs | Default archive and the `directory` and `packed_primitives` output groups. |
| Provider | `ApmPackInfo` at `@rules_apm//apm:defs.bzl`. Its fields are `archive`, `directory`, `manifest_path` (bundle-relative), and `packed_primitives`. |
| Extension | `apm` at `@rules_apm//:extensions.bzl`, including documented tags and generated repositories where they are exposed as part of the interface. Version selection and lockfile configuration have separate specs. |
| Toolchain | `@rules_apm//apm:toolchain_type`. The release notes explain how to migrate from the pre-release spelling `//apm/toolchains:type`. |

- **Packed parts.** Keep the `packed_primitives` output group and provider field. The file is a JSON object with integer `schema_version` (initially `1`) and a `parts` array. Each part has a string `kind` and a unique, case-preserving, slash-separated `path` relative to the unpacked plugin root. Version 1 orders parts by path, with a locale-independent, case-sensitive comparison. Initial kinds are `skill` for files under `skills/` and `mcp` for `mcp.json` when included in the bundle. Presence in the inventory signals that the file was packed, including an empty MCP configuration. Readers that support version 1 ignore unknown fields and part kinds. Raise the schema version for incompatible shape or meaning changes and treat them as public breaking changes.
- **Release scope.** The first tag and publication follow the reviewed implementation and passing checks. The [versioning decision on #14](https://github.com/selamy-labs/rules_apm/issues/14#issuecomment-8208614178) leaves registry submission in that issue. The architecture overview is tracked in [#15](https://github.com/selamy-labs/rules_apm/issues/15).
