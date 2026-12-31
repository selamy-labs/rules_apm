const assert = require("node:assert/strict");
const { execFileSync, spawnSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const { load } = require("js-yaml");
const { Manifest, setLogger } = require("release-please");

const manifestFile = ".release-please-manifest.json";
const repository = { owner: "selamy-labs", repo: "rules_apm" };
const read = (file) => fs.readFileSync(file, "utf8");

// Keep Release Please's output off the native test runner's result stream.
const logger = { trace() {}, debug() {}, info() {}, warn() {}, error() {} };
setLogger(logger);

async function planner(
  version,
  commits,
  releaseSha = "0".repeat(40),
  api = {},
) {
  const release = { tagName: `v${version}`, sha: releaseSha, name: version };
  const git = {
    ...api,
    repository,
    getFileJson: async (file) =>
      file === manifestFile ? { ".": version } : JSON.parse(read(file)),
    async *releaseIterator() {
      yield release;
    },
    async *mergeCommitIterator() {
      yield* commits;
      yield {
        sha: release.sha,
        message: `chore: release ${version}`,
        files: [],
      };
    },
  };
  return Manifest.fromManifest(git, "main", undefined, undefined, { logger });
}

async function propose(version, commits, releaseSha) {
  return (await planner(version, commits, releaseSha)).buildPullRequests();
}

function commit(message) {
  return { sha: "1".repeat(40), message, files: ["README.md"] };
}

function updateFiles(pull, originalVersion) {
  return Object.fromEntries(
    pull.updates.map(({ path: file, updater }) => [
      file,
      updater.updateContent(
        file === manifestFile
          ? JSON.stringify({ ".": originalVersion })
          : read(file),
      ),
    ]),
  );
}

function testBumps() {
  const cases = [
    ["fix: repair the bundle", (minor, patch) => `0.${minor}.${patch + 1}`],
    ["feat: add a bundle option", (minor, patch) => `0.${minor}.${patch + 1}`],
    ["fix(api)!: remove an output", (minor) => `0.${minor + 1}.0`],
    ["test: cover the bundle", () => undefined],
    [
      "Enforce Python complexity limits and script entry points (#36)",
      () => undefined,
    ],
  ];
  for (const [message, expected] of cases) {
    for (const [minor, patch] of [
      [0, 0],
      [1, 0],
      [5, 9],
      [9, 12],
    ]) {
      const current = `0.${minor}.${patch}`;
      test(`${current} with ${message}`, async () => {
        const [pull] = await propose(current, [commit(message)]);

        assert.equal(pull?.version.toString(), expected(minor, patch));
      });
    }
  }
}

function testFiles() {
  const current = JSON.parse(read(manifestFile))["."];
  const files = {
    "MODULE.bazel": ['    version = "{version}",'],
    "examples/hello/MODULE.bazel": [
      'bazel_dep(name = "rules_apm", version = "{version}")',
    ],
    "README.md": [
      'rules_apm_version = "{version}"',
      'bazel_dep(name = "rules_apm", version = "{version}")',
      "version={version}",
      "/releases/tag/v{version}",
    ],
  };
  for (const [file, markers] of Object.entries(files)) {
    test(`updates the released version in ${file}`, async () => {
      const original = read(file);
      const [pull] = await propose(current, [commit("fix: repair the bundle")]);
      const next = pull.version.toString();
      const before = markers.map((marker) =>
        marker.replace("{version}", current),
      );
      const expected = markers.reduce(
        (contents, marker, index) =>
          contents.replace(before[index], marker.replace("{version}", next)),
        original,
      );

      const actual = updateFiles(pull, current)[file];

      assert.deepEqual(
        [before.every((value) => original.includes(value)), actual],
        [true, expected],
      );
    });
  }
}

function testAssets() {
  for (const level of [2, 3]) {
    test(`packages only the proposed notes from a linked H${level} heading`, async (t) => {
      const current = JSON.parse(read(manifestFile))["."];
      const [pull] = await propose(current, [commit("fix: repair the bundle")]);
      const fixture = fs.mkdtempSync(
        path.join(os.tmpdir(), "rules-apm-release-"),
      );
      t.after(() => fs.rmSync(fixture, { recursive: true, force: true }));
      const git = (...args) => execFileSync("git", args, { cwd: fixture });
      const files = updateFiles(pull, current);
      files["CHANGELOG.md"] = files["CHANGELOG.md"]
        .replace(/^#{2,3}(?= \[)/m, "#".repeat(level))
        .replace(
          `\n## ${current}\n`,
          `\n### [${current}](https://example.org/older) (2026-01-01)\n\n- Older release notes\n`,
        );
      for (const file of [
        "apm/BUILD.bazel",
        "apm/private/BUILD.bazel",
        "apm/private/releases.bzl",
        "examples/hello/BUILD.bazel",
      ]) {
        files[file] = read(file);
      }
      for (const [file, contents] of Object.entries(files)) {
        fs.mkdirSync(path.join(fixture, path.dirname(file)), {
          recursive: true,
        });
        fs.writeFileSync(path.join(fixture, file), contents);
      }
      fs.cpSync("tools/release", path.join(fixture, "tools/release"), {
        recursive: true,
      });
      git("init", "--quiet");
      git("add", ".");
      git(
        "-c",
        "user.name=Release Test",
        "-c",
        "user.email=release@example.org",
        "commit",
        "--quiet",
        "-m",
        "fixture",
      );

      execFileSync(
        "tools/release/build-assets.sh",
        [`v${pull.version}`, "dist"],
        {
          cwd: fixture,
        },
      );

      assert.deepEqual(
        read(path.join(fixture, "dist/notes.md")).match(
          /repair the bundle|Older release notes/g,
        ),
        ["repair the bundle"],
      );
    });
  }
}

const publishJob = load(read(".github/workflows/release.yml")).jobs.publish;

function publishStep(name) {
  return publishJob.steps.find((step) => step.name === name).run;
}

function testVersionDirection() {
  test("selects only strictly increasing stable versions", (t) => {
    const fixture = fs.mkdtempSync(
      path.join(os.tmpdir(), "rules-apm-version-"),
    );
    t.after(() => fs.rmSync(fixture, { recursive: true, force: true }));
    const git = (...args) => execFileSync("git", args, { cwd: fixture });
    const output = path.join(fixture, "output");
    const select = publishStep("Select the release to publish");
    const versions = ["0.1.9", "0.1.10", "0.2.0", "0.10.0", "1.0.0"];
    git("init", "--quiet");
    git("config", "user.name", "Release Test");
    git("config", "user.email", "release@example.org");
    const recordVersion = (version) => {
      fs.writeFileSync(
        path.join(fixture, manifestFile),
        JSON.stringify({ ".": version }),
      );
      git("add", manifestFile);
      git("commit", "--quiet", "--allow-empty", "-m", version);
    };

    const selected = versions.flatMap((previous) =>
      versions.map((version) => {
        recordVersion(previous);
        recordVersion(version);
        fs.writeFileSync(output, "");
        execFileSync("bash", ["-eo", "pipefail", "-c", select], {
          cwd: fixture,
          env: { ...process.env, REF_TYPE: "branch", GITHUB_OUTPUT: output },
        });
        return read(output).trim();
      }),
    );

    assert.deepEqual(
      selected,
      versions.flatMap((_, previous) =>
        versions.map((version, index) =>
          index > previous ? `tag=v${version}` : "",
        ),
      ),
    );
  });
}

function publishedReleaseFixture(t, merged, sha, version) {
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), "rules-apm-publish-"));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  const published = {
    number: merged.number,
    merged_at: "2026-01-01",
    base: { ref: "main" },
    merge_commit_sha: sha,
    labels: merged.labels.map((name) => ({ name })),
  };
  const env = {
    PATH: process.env.PATH,
    GITHUB_SHA: sha,
    GITHUB_WORKSPACE: cwd,
    GITHUB_REPOSITORY: "example/project",
    RELEASE_TAG: `v${version}`,
    REF_TYPE: "branch",
    ISSUES_PERMISSION: publishJob.permissions.issues ?? "none",
    PR_FIXTURE: JSON.stringify([
      published,
      { ...published, number: 13, merge_commit_sha: "b".repeat(40) },
    ]),
  };
  fs.writeFileSync(path.join(cwd, "pending"), "");

  const github = String.raw`
    git() {
      case "$*" in
        "-C $GITHUB_WORKSPACE ls-remote --sort=refname origin refs/tags/$RELEASE_TAG refs/tags/$RELEASE_TAG^{}")
          printf '%s\trefs/tags/%s\n' "$GITHUB_SHA" "$RELEASE_TAG" ;;
        *) return 1 ;;
      esac
    }
    gh() {
      case "$*" in
        "release view $RELEASE_TAG --repo example/project --json isDraft --jq .isDraft")
          printf 'false\n' ;;
        "api --paginate repos/example/project/commits/$GITHUB_SHA/pulls")
          printf '%s\n' "$PR_FIXTURE" ;;
        "api --paginate repos/example/project/labels?per_page=100")
          if [[ -f repo-label ]]; then
            cat repo-label
          else
            printf '[]\n'
          fi ;;
        "label create autorelease: tagged --repo example/project --color 0e8a16")
          [[ "$ISSUES_PERMISSION" == write && ! -e repo-label ]] || return 1
          printf '%s\n' '[{"name":"autorelease: tagged"}]' > repo-label ;;
        "api --method POST repos/example/project/issues/12/labels -f labels[]=autorelease: tagged")
          [[ -f repo-label ]] || return 1
          touch tagged
          printf '%s\n' '[{"name":"autorelease: tagged"},{"name":"autorelease: pending"}]' ;;
        "api --method DELETE repos/example/project/issues/12/labels/autorelease%3A%20pending")
          [[ -f tagged ]] || return 1
          [[ "$STOP_BEFORE_DELETE" != true ]] || return 75
          rm pending ;;
        *) return 1 ;;
      esac
    }
  `;
  const run = (name, stop = false) => {
    const result = spawnSync(
      "bash",
      ["-eo", "pipefail", "-c", github + publishStep(name)],
      { cwd, env: { ...env, STOP_BEFORE_DELETE: String(stop) } },
    );
    if (result.error) throw result.error;
    return result.status;
  };
  const exists = (file) => fs.existsSync(path.join(cwd, file));
  const labels = () => [
    ...(exists("pending") ? ["autorelease: pending"] : []),
    ...(exists("tagged") ? ["autorelease: tagged"] : []),
  ];

  return { run, labels, exists };
}

function testNextRelease() {
  for (const scenario of ["pending", "missing label", "interrupted"]) {
    test(`next release proposal after publication with ${scenario}`, async (t) => {
      const current = "0.1.0";
      const [previous] = await propose(current, [
        commit("fix: repair the bundle"),
      ]);
      const sha = "a".repeat(40);
      const merged = {
        number: 12,
        title: previous.title.toString(),
        body: previous.body.toString(),
        labels: previous.labels,
      };
      const manifest = await planner(
        previous.version.toString(),
        [commit("fix: handle the next bundle")],
        sha,
        {
          async *pullRequestIterator(_branch, state) {
            if (state === "MERGED") yield merged;
          },
          async createPullRequest(pull) {
            return pull;
          },
        },
      );

      const fixture =
        scenario === "pending"
          ? undefined
          : publishedReleaseFixture(t, merged, sha, previous.version);
      const repair = "Mark the published release pull request as tagged";
      const markRelease = async () => {
        const status = fixture.run(repair);
        merged.labels = fixture.labels();
        return {
          status,
          labels: merged.labels,
          proposals: (await manifest.createPullRequests()).map(
            (pull) => pull.title,
          ),
        };
      };
      const expected = {
        status: 0,
        labels: ["autorelease: tagged"],
        proposals: ["chore(main): release 0.1.2"],
      };

      if (scenario === "pending") {
        const pulls = await manifest.createPullRequests();

        assert.deepEqual(pulls, []);
      } else if (scenario === "missing label") {
        const existed = fixture.exists("repo-label");
        const outcome = await markRelease();

        assert.deepEqual(
          { existed, outcome },
          { existed: false, outcome: expected },
        );
      } else {
        const stopped = fixture.run(repair, true);
        const interim = fixture.labels();
        const published = fixture.run("Publish GitHub release");
        const outcome = await markRelease();

        assert.deepEqual(
          { stopped, interim, published, outcome },
          {
            stopped: 75,
            interim: ["autorelease: pending", "autorelease: tagged"],
            published: 0,
            outcome: expected,
          },
        );
      }
    });
  }
}

async function dryRun() {
  const git = (...args) =>
    execFileSync("git", args, { encoding: "utf8" }).trim();
  const base = "v0.1.0";
  const tip = process.argv[3] ?? "origin/main";
  const commits = git("rev-list", "--first-parent", `${base}..${tip}`)
    .split("\n")
    .filter(Boolean)
    .map((sha) => ({
      sha,
      message: git("show", "-s", "--format=%B", sha),
      files: git("diff-tree", "--no-commit-id", "--name-only", "-r", sha).split(
        "\n",
      ),
    }));
  const [pull] = await propose(
    "0.1.0",
    commits,
    git("rev-parse", `${base}^{commit}`),
  );

  console.log(`Proposed version: ${pull?.version ?? "none"}`);
  if (pull) console.log(pull.body.toString());
}

async function main() {
  if (process.argv[2] === "--history") {
    await dryRun();
    return;
  }
  testBumps();
  testFiles();
  testAssets();
  testVersionDirection();
  testNextRelease();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
