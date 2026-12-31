"""Check the bundle built by the hello example as an external module."""

from __future__ import annotations

import hashlib
import pathlib
import sys
import tarfile
import unittest

from python.runfiles import runfiles

FIXTURE_SHA256 = "71e1eeb4359fc25b926ec4c0a475e8d99848468d7a19acd50cf2bb965c0a2195"


class PackTest(unittest.TestCase):
    def __init__(self, method_name: str, archive: str) -> None:
        super().__init__(method_name)
        self.archive = archive

    def test_plugin_archive_contains_declared_and_locked_content(self):
        root = "sample-sorting-0.1.0/"
        archive_path = runfiles.Create().Rlocation(self.archive)
        expected = [
            root + "apm.lock.yaml",
            root + "mcp.json",
            root + "plugin.json",
            root + "skills/Zebra/SKILL.md",
            root + "skills/rock-labels/SKILL.md",
            root + "skills/sort-samples/SKILL.md",
        ]

        with tarfile.open(archive_path, "r:gz") as archive:
            entries = sorted(member.name for member in archive if member.isfile())

        self.assertEqual(entries, expected)

    def test_plugin_archive_matches_canonical_digest(self):
        path = pathlib.Path(runfiles.Create().Rlocation(self.archive))

        with tarfile.open(path, "r:gz") as archive:
            entries = archive.getnames()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"{path.name} SHA-256 {digest}, entries {entries}", flush=True)

        self.assertEqual(
            (entries, digest),
            (sorted(entries, key=pathlib.PurePosixPath), FIXTURE_SHA256),
        )


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    (archive,) = argv
    methods = unittest.defaultTestLoader.getTestCaseNames(PackTest)
    suite = unittest.TestSuite(PackTest(method, archive) for method in methods)
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
