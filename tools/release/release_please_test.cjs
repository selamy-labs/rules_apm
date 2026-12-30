const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const test = require("node:test");
const { Manifest } = require("release-please");

const manifestFile = ".release-please-manifest.json";
const repository = { owner: "selamy-labs", repo: "rules_apm" };
const read = (file) => fs.readFileSync(file, "utf8");

async function propose(version, commits, releaseSha = "0".repeat(40)) {
  const release = { tagName: `v${version}`, sha: releaseSha, name: version };
  const git = {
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
  const manifest = await Manifest.fromManifest(
    git,
    "main",
    undefined,
    undefined,
    {
      logger: { debug() {}, info() {}, warn() {}, error() {} },
    },
  );

  return manifest.buildPullRequests();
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
  test("packages the notes for the proposed version", async (t) => {
    const current = JSON.parse(read(manifestFile))["."];
    const [pull] = await propose(current, [commit("fix: repair the bundle")]);
    const fixture = fs.mkdtempSync(
      path.join(os.tmpdir(), "rules-apm-release-"),
    );
    t.after(() => fs.rmSync(fixture, { recursive: true, force: true }));
    const git = (...args) => execFileSync("git", args, { cwd: fixture });
    const files = updateFiles(pull, current);
    files["apm/private/releases.bzl"] = read("apm/private/releases.bzl");
    for (const [file, contents] of Object.entries(files)) {
      fs.mkdirSync(path.join(fixture, path.dirname(file)), { recursive: true });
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
      "tools/release/build-versioned-assets.sh",
      [`v${pull.version}`, "dist"],
      {
        cwd: fixture,
      },
    );

    assert.match(
      read(path.join(fixture, "dist/notes.md")),
      /repair the bundle/,
    );
  });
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
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
