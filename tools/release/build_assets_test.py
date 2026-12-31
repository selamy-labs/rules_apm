"""Exercise the release archive with the real release script and Buildozer."""

import pathlib
import subprocess
import sys
import tarfile
import tempfile
import unittest

RELEASE_SCRIPT = pathlib.Path(__file__).resolve().with_name("build-assets.sh")
REPO_ROOT = RELEASE_SCRIPT.parents[2]


class BuildAssetsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        version = subprocess.check_output(
            ["buildozer", "print version", "//MODULE.bazel:%module"],
            cwd=REPO_ROOT,
            text=True,
        ).strip()
        outputs = pathlib.Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        cls.stem = f"rules_apm-{version}"
        cls.archives = []
        for name, umask in (("first", 0o022), ("second", 0o077)):
            output = outputs / name
            subprocess.run(
                [RELEASE_SCRIPT, f"v{version}", output],
                cwd=REPO_ROOT,
                check=True,
                umask=umask,
            )
            cls.archives.append(output / f"{cls.stem}.tar.gz")

    def test_release_archive_omits_repository_test_inputs(self):
        with tarfile.open(self.archives[0], "r:gz") as archive:
            members = [pathlib.PurePosixPath(name) for name in archive.getnames()]

        test_inputs = [
            str(member)
            for member in members
            if member.match("*_test.py")
            or member.match("*_test.bzl")
            or member.match("*_test.cjs")
            or member.is_relative_to(f"{self.stem}/apm/testdata")
        ]

        self.assertEqual(test_inputs, [])

    def test_release_archive_builds_hello_example(self):
        destination = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        with tarfile.open(self.archives[0], "r:gz") as archive:
            archive.extractall(destination, filter="data")
        # The example's local override resolves to the extracted module root.
        example = destination / self.stem / "examples" / "hello"
        bazel = ["bazelisk", f"--output_base={destination / 'bazel-output'}"]
        self.addCleanup(
            subprocess.run, [*bazel, "clean", "--expunge"], cwd=example, check=True
        )

        result = subprocess.run(
            [
                *bazel,
                "build",
                "--jobs=4",
                "--lockfile_mode=error",
                "//:plugin",
                "//:locked_dependency_files",
            ],
            cwd=example,
        )

        self.assertEqual(result.returncode, 0)

    def test_release_archive_bytes_are_reproducible(self):
        first, second = self.archives
        expected = first.read_bytes()

        archive_bytes = second.read_bytes()

        self.assertEqual(archive_bytes, expected)

    def test_release_checksum_verifies_the_archive(self):
        archive = self.archives[0]
        checksum = f"{archive.name}.sha256"

        result = subprocess.run(
            ["sha256sum", "--check", checksum], cwd=archive.parent, capture_output=True
        )

        self.assertEqual(result.returncode, 0, result.stderr)


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
