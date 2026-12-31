# Releasing

Release Please keeps one pull request open on `main` when there is a
release-worthy change. It updates the release manifest, the root
`MODULE.bazel`, the hello example's rules dependency, the README, and
`CHANGELOG.md`. The Bazel strategy owns the root module version. The
generic updater owns the annotated hello dependency and README versions.

The README previously had seven version-dependent lines. They were the
archive-override installation's `bazel_dep`, `urls`, and `strip_prefix`,
the registry installation's `bazel_dep`, the quick-start download and
extraction commands, and the checksum link. The release version now
feeds those lines from the annotated values. Copy the SHA-256 from the
release's checksum asset for an archive override. The quick start
downloads and checks it automatically. Keeping the checksum outside the
archive also allows it to cover the README inside the archive.

## Repository settings

The owner should configure these settings through the repository's
governance work in [#12](https://github.com/selamy-labs/rules_apm/issues/12).
Follow this order. Actions must be allowed to create pull requests before
`RELEASE_PLEASE_ENABLED` is set, or the proposal job fails.

1. Under **Settings → General → Pull Requests**, enable **Allow squash
  merging** and set **Default commit message** to **Pull request title**.
  Disable **Allow merge commits** and **Allow rebase merging** so the
  checked title supplies the release commit message. Squash-merge each
  release pull request individually so its version bump is the tip of
  the push to `main`.
2. On `main`, enable **Require status checks to pass** with
  `Conventional Commit title`, `test (ubuntu-24.04)`,
  `test (ubuntu-24.04-arm)`, `test (macos-15)`, `test (macos-15-intel)`,
  and `test (windows-2025)` so the release pull request has the same
  merge gates as any other pull request.
3. Under **Settings → Actions → General → Workflow permissions**, enable
   **Allow GitHub Actions to create and approve pull requests** so
   `GITHUB_TOKEN` can open the release pull request. Keep the default
   **Read repository contents and packages permissions**.
4. Under **Settings → Secrets and variables → Actions → Variables**, set the
   repository variable `RELEASE_PLEASE_ENABLED` to `true`. This tells the
   workflow that PR creation is enabled. Until the variable is set, the
   proposal step prints the missing setup and succeeds. The next push to
   `main` runs the planner. A writer uses **Approve workflows to run** on
   the generated pull request whenever GitHub asks.

The workflow declares **contents: write** for the release branch,
release assets, and tag, **pull-requests: write** for the release pull
request and its publication labels, and **issues: write** for Release
Please's labels. The PR
workflows have read access and use the normal `pull_request` event.
[GitHub documents the approval flow for pull requests made with the default token](https://docs.github.com/en/actions/concepts/security/github_token).

## Publication and recovery

Squash-merge the approved release pull request when its checks pass.
The push to `main` runs the five existing CI machines on the merge
commit. The reusable release workflow checks that the proposed tag
matches the module version and builds the archive, checksum, and notes
from that commit. The asset builder reads both plain and linked version
headings. GitHub CLI uploads the complete assets to a draft and publishes
it with the tag pointed at the tested commit. The workflow adds
`autorelease: tagged` and removes `autorelease: pending` on the release
pull request merged at that commit so Release Please can propose the
next version.

If CI or asset generation fails, the version commit stays on `main`
and there is no tag or public release. Fix transient failures by
rerunning the failed jobs on the original Actions run. Release Please
waits for the manifest's version to have a tag before proposing another
release. If publication succeeded but labeling failed, rerun the failed
job on the original Actions run to finish updating the labels.
If an unpublished release commit needs a code fix, open a pull request
to revert it with the title `revert: undo release <version>`. Remove
`autorelease: pending` from the original merged release pull request
before merging the revert, then merge the fix. The version downgrade
skips publication and Release Please can propose again.
Keep the version commit of a published release. Undo the faulty change in a
pull request titled `revert: <what is undone>` and release the next patch.
Lowering the version after publication makes Release Please propose the
published number again, and that publication fails because its tag exists.
If an interrupted upload leaves a draft, check it in Releases and
remove the incomplete draft before rerunning publication.

## Rehearsal

Use a clean checkout with Git tags fetched, Node.js 24 and Buildozer 8.2.1
on PATH. Install the same Release Please version used by the pinned action
in a temporary directory, then run its planner with this checkout's
history. The planner builds a candidate in memory.

```sh
release_tools=$(mktemp -d)
npm install --prefix "$release_tools" --ignore-scripts --no-audit --no-fund release-please@17.13.1
export NODE_PATH="$release_tools/node_modules"
node tools/release/release_please_test.cjs --history origin/main
node --test tools/release/release_please_test.cjs
```

At the start of #53, the planner proposed `0.1.1` from the README change
(#45). The test move (#43) generated no note, and the nonconventional #36
was already included in `v0.1.0`. The tests also pass that legacy title to
the planner and cover fix, feature, breaking, and nonshipping commits.
