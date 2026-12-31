"""Prove that the release archive suite rejects an archive that lost a target."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
MARKER = "# Repository tests\n"


class BrokenArchiveTest(unittest.TestCase):
    def test_misplaced_marker_fails_the_archive_build(self):
        cases = (
            (
                "examples/hello/BUILD.bazel",
                'apm_pack(\n    name = "plugin"',
                "(plugin|locked_dependency_files)",
            ),
            (
                "apm/private/BUILD.bazel",
                'py_binary(\n    name = "verify_inputs"',
                "verify_inputs",
            ),
        )
        # Bazel names either target first when both are gone.
        for build_file, declaration, missing_target in cases:
            with (
                self.subTest(missing_target=missing_target),
                tempfile.TemporaryDirectory() as checkout,
            ):
                self.commit_misplaced_marker(checkout, build_file, declaration)

                result = subprocess.run(
                    [
                        sys.executable,
                        "tools/release/build_assets_test.py",
                        "BuildAssetsTest.test_release_archive_builds_hello_example",
                    ],
                    cwd=checkout,
                    capture_output=True,
                    text=True,
                )

                self.assertRegex(
                    result.stderr,
                    rf"(?s)target '{missing_target}' not declared.*FAILED \(failures=1\)",
                )

    def commit_misplaced_marker(self, checkout, build_file, declaration):
        subprocess.run(
            ["git", "clone", "--quiet", REPO_ROOT, checkout],
            check=True,
            stderr=subprocess.DEVNULL,
        )
        path = pathlib.Path(checkout, build_file)
        contents = path.read_text(encoding="utf-8").replace(MARKER, "")
        before, after = contents.split(declaration)
        path.write_text(before + MARKER + declaration + after, encoding="utf-8")
        identity = ("-c", "user.name=Release Test", "-c", "user.email=r@example.org")
        subprocess.run(
            ["git", *identity, "commit", "--quiet", "--all", "--message=fixture"],
            cwd=checkout,
            check=True,
        )


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
