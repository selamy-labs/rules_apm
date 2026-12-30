"""Exercise the release gate with the real Buildozer executable."""

import itertools
import pathlib
import subprocess
import sys
import tempfile
import unittest

GATE = pathlib.Path(__file__).resolve().with_name("check-tag.sh")


class CheckTagTest(unittest.TestCase):
    def test_release_tag_matches_module_version(self):
        for tag, expected_exit in (("v0.1.0", 0), ("v0.1.1", 1), ("0.1.0", 1)):
            with self.subTest(tag=tag), tempfile.TemporaryDirectory() as checkout:
                pathlib.Path(checkout, "MODULE.bazel").write_text(
                    'module(\n    name = "rules_apm",\n    version = "0.1.0",\n)\n',
                    encoding="utf-8",
                )

                result = subprocess.run([GATE, tag], cwd=checkout, capture_output=True)

                self.assertEqual(result.returncode, expected_exit)

    def test_only_exact_match_passes_for_generated_versions(self):
        for major, minor, patch in itertools.product((0, 3), (0, 12), (0, 5)):
            version = f"{major}.{minor}.{patch}"
            for tag in (f"v{version}", f"v{major}.{minor}.{patch + 1}"):
                with (
                    self.subTest(version=version, tag=tag),
                    tempfile.TemporaryDirectory() as checkout,
                ):
                    pathlib.Path(checkout, "MODULE.bazel").write_text(
                        f'module(name = "rules_apm", version = "{version}")\n'
                        'bazel_dep(name = "platforms", version = "1.0.0")\n',
                        encoding="utf-8",
                    )

                    result = subprocess.run(
                        [GATE, tag], cwd=checkout, capture_output=True
                    )

                    self.assertEqual(result.returncode == 0, tag == f"v{version}")

    def test_missing_module_version_fails(self):
        for declaration, tag in (("", "v(missing)"), (', version = ""', "v")):
            with self.subTest(tag=tag), tempfile.TemporaryDirectory() as checkout:
                pathlib.Path(checkout, "MODULE.bazel").write_text(
                    f'module(name = "rules_apm"{declaration})\n', encoding="utf-8"
                )

                result = subprocess.run([GATE, tag], cwd=checkout, capture_output=True)

                self.assertEqual(result.returncode, 1)


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
