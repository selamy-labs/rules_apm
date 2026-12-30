# APM v1.0.2 lockfile evidence

The Linux x86-64 executable printed `Agent Package Manager (APM) CLI version
1.0.2 (c4c9fcd)`. Its released archive matched the ruleset's
[pinned SHA-256](https://github.com/selamy-labs/rules_apm/blob/d9fd051cd4e0483ce6ee76307bad860e83440876/apm/private/releases.bzl).
The probes used an isolated APM home and cache, local directories, and real
bare Git repositories. Git's `insteadOf` mapped the invented
`https://git.example.invalid/fixtures/*.git` references to file URLs. The
test used Git transport with no HTTP server.

## Lock resolution and transitive dependencies

The consumer `workshop` declared `glaze` at tag `v0.1.0` and the workspace
sibling `../kiln`. The Git package `glaze` declared `clay` at its commit.
The local package `kiln` declared `../wheel`. Each package had a manifest and
one distinct skill. These are selected fields from the actual
`apm lock --target copilot --parallel-downloads 0` result.

```yaml
lockfile_version: '4'
apm_version: 1.0.2
dependencies:
- repo_url: _local/kiln
  source: local
  local_path: ../kiln
  content_hash: sha256:812226e5e3e763c13ece8e7356fa625af99d09053aeb2a7e374b0554abac8afe
- repo_url: fixtures/glaze
  host: git.example.invalid
  resolved_commit: da43747f2e4a7716996ef88d71045a6269a492eb
  resolved_ref: v0.1.0
  content_hash: sha256:03353699fb5a2254108f124575ba9597a112f3d7dcdb68c547e4d1cacd7f2048
- repo_url: _local/wheel
  depth: 2
  resolved_by: _local/kiln
  source: local
  local_path: ../wheel
  declaring_parent: ../kiln
  anchored_local_path: ../wheel
  content_hash: sha256:a441f81a14bfd8154ed93563d8299535f554944728f3300a6161e2628919122b
- repo_url: fixtures/clay
  host: git.example.invalid
  resolved_commit: 309606581a5d1fe46f2fc1452b8b3737ca2fb35b
  resolved_ref: 309606581a5d1fe46f2fc1452b8b3737ca2fb35b
  depth: 2
  resolved_by: fixtures/glaze
  content_hash: sha256:3b30d1b8e38b49c51db1ed5ffd19bb433d8df474531870ed2285b7e8ba01cc58
deployments: []
```

The two Git commits matched `git rev-parse HEAD` in the fixture repositories.
The local rows carried package hashes and had no `resolved_commit`. APM
locked both transitive packages as their own rows. `apm install --frozen`
exited 0 with this lock and deployed the four dependency skills for the chosen
personal target. The source lock then still had `deployments: []`.

## Archive checksum and package hash

The Git rows in this lock include a commit pin and a package content hash.
They carry no checksum for the downloaded archive. A `git archive` of the
locked `glaze` commit had file SHA-256
`eba9b57cc6c44120f13fbab5635d64e000d7e7744263798fc5763aa08605c262`.

| Check on the same invented package | Observed result |
| --- | --- |
| Bazel 9.3.3 `http_archive` with the archive SHA-256 | Exit 0. Bazel extracted the archive and exposed its manifest. |
| Bazel 9.3.3 `http_archive` with the hex from the genuine APM lock row | Exit 1. Bazel reported the archive SHA-256 and rejected it as a different checksum. |
| APM v1.0.2 source `compute_package_hash` with `framed=True` on the extracted directory | Returned `sha256:03353699fb5a2254108f124575ba9597a112f3d7dcdb68c547e4d1cacd7f2048`, matching the lock. |

Bazel's downloader validates archive bytes. Package integrity requires a
post-extraction check using APM's payload selection and versioned tree digest.
The archive experiment used a real Git archive through `file://`. The plan
retains a parity test for actual GitHub commit archives.
[Bazel downloader API](https://bazel.build/rules/lib/builtins/repository_ctx#download_and_extract)
· [Pinned APM package hashing](https://github.com/microsoft/apm/blob/c4c9fcdd194174e9fa0079ce7183516e1d837d62/src/apm_cli/utils/content_hash.py#L205)

## Frozen install and offline pack

With team `targets: [copilot]`, `apm install` added deployment paths and
deployed-file hashes to the lock. A resolution-only lock had no such
records. The real CLI gave the following results.

| Probe | Observed result |
| --- | --- |
| Frozen remote install with the genuine digest | Exit 0. Both deployed skills passed verification. |
| Frozen remote install with just `glaze`'s digest replaced by 64 zeros, warm and cold | Exit 1 in both runs. APM reported a content hash mismatch after retrying the locked source. The modified lock stayed byte-identical. |
| Offline Agent Plugin pack with the same wrong package digest and the deployed files present | Exit 0. The archive contained both remote skills and retained the wrong digest in its embedded lock. The extension must verify package integrity before pack. |
| Offline pack with the resolution-only lock and a populated package cache | Exit 1. APM reported installed content with no recorded deployed files. Bazel must supply a verified deployed view to the exporter. |

## Local path boundaries and packaging

From `workspace/app`, APM accepted `../kiln` in the same workspace and
locked its `../wheel` dependency. From another package under the same module
root, `apm lock` also accepted `../../outside/stone`, which crossed that
root. It recorded `source: local`, the relative `local_path`, and a package
digest. The Bazel extension will enforce the module boundary.

The offline Agent Plugin export of the original mixed manifest exited 1
with `Cannot pack -- apm.yml contains local path dependency: ../kiln`. A
staging experiment copied the installed skill files and team lock into an
isolated directory and omitted the direct local declaration from the staged
manifest only. Pack exited 0 and produced the `workshop` plugin at version
`0.1.0` with the `workshop`, `glaze`, `clay`, `kiln`, and `wheel` skills.
The embedded lock retained both local rows with their relative paths. This
probe used pre-existing team deployment records. The implementation proof
still needs to derive them from verified inputs and a resolution-only lock.

## Reproduction

Give each fixture package an `apm.yml` with its name, a version, and its
listed dependencies, and a distinct `.apm/skills/<name>/SKILL.md` with valid
front matter. Put the Git fixtures in real repositories, tag `glaze`, and
configure `url.<file-url>.insteadOf` in an isolated Git config for each
dummy HTTPS origin. Place the consumer and the local fixtures under a
common Bazel module root. Declare `targets: [copilot]` in the consumer when
testing team deployment receipts. Run these commands from the consumer
directory with the pinned executable on PATH and an isolated APM home.

```sh
apm lock --target copilot --parallel-downloads 0
apm install --target copilot --parallel-downloads 0
apm install --frozen --target copilot --parallel-downloads 0
apm pack --format agent-plugin --offline --marketplace none --archive --archive-format tar.gz --output dist
```

For the archive checksum control, archive the `glaze` commit with
`git archive --format=tar.gz --prefix=glaze/ HEAD`. Define two standard
`http_archive` repositories that read this same archive via `file://`.
Set `sha256` to the archive's `sha256sum` in the control and the hex of the
unchanged APM `content_hash` in the comparison. Build one filegroup from
each using Bazel 9.3.3. Use a fresh cache when repeating the frozen replay
with the wrong digest. Change only `glaze`'s `content_hash` and compare
against the unchanged fixture bytes.
