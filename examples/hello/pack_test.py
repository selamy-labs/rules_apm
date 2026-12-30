"""Check the bundle built by the hello example as an external module."""

import sys
import tarfile
import unittest

from python.runfiles import runfiles


class PackTest(unittest.TestCase):
    def test_plugin_archive_contains_declared_and_locked_content(self):
        root = "sample-sorting-0.1.0/"
        archive_path = runfiles.Create().Rlocation(ARCHIVE)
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


if __name__ == "__main__":
    (ARCHIVE,) = sys.argv[1:]
    unittest.main(argv=[sys.argv[0]])
