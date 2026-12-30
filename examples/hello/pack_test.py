"""Exercise the released CLI through Bazel's external-module consumer path."""

import json
import sys
import tarfile
import unittest
from pathlib import Path

from python.runfiles import runfiles


class PackTest(unittest.TestCase):
    def test_plugin_archive_contains_declared_and_locked_content(self):
        root = "sample-sorting-0.1.0/"
        runfiles_env = runfiles.Create()
        with tarfile.open(runfiles_env.Rlocation(ARCHIVES[0]), "r:gz") as archive:
            entries = sorted(member.name for member in archive if member.isfile())

        self.assertEqual(
            entries,
            [
                root + "apm.lock.yaml",
                root + "mcp.json",
                root + "plugin.json",
                root + "skills/rock-labels/SKILL.md",
                root + "skills/sort-samples/SKILL.md",
            ],
        )

    def test_plugin_identity_comes_from_apm_manifest(self):
        runfiles_env = runfiles.Create()
        with tarfile.open(runfiles_env.Rlocation(ARCHIVES[0]), "r:gz") as archive:
            manifest = archive.extractfile("sample-sorting-0.1.0/plugin.json")
            plugin = json.load(manifest)

        self.assertEqual(
            (plugin["name"], plugin["version"]), ("sample-sorting", "0.1.0")
        )

    def test_directory_has_the_same_files_as_the_archive(self):
        runfiles_env = runfiles.Create()
        directory = Path(runfiles_env.Rlocation(DIRECTORY))
        root = "sample-sorting-0.1.0/"

        with tarfile.open(runfiles_env.Rlocation(ARCHIVES[0]), "r:gz") as archive:
            archived = {
                member.name.removeprefix(root): archive.extractfile(member).read()
                for member in archive
                if member.isfile()
            }
        unpacked = {
            path.relative_to(directory).as_posix(): path.read_bytes()
            for path in directory.rglob("*")
            if path.is_file()
        }

        self.assertEqual(unpacked, archived)

    def test_inventory_lists_the_packed_primitives(self):
        runfiles_env = runfiles.Create()
        inventory = Path(runfiles_env.Rlocation(INVENTORY))

        paths = json.loads(inventory.read_text(encoding="utf-8"))

        self.assertEqual(
            paths,
            ["mcp.json", "skills/rock-labels/SKILL.md", "skills/sort-samples/SKILL.md"],
        )

    def test_identical_inputs_pack_identical_bytes_across_actions(self):
        runfiles_env = runfiles.Create()
        first, second = [Path(runfiles_env.Rlocation(path)) for path in ARCHIVES]

        first_bytes, second_bytes = first.read_bytes(), second.read_bytes()

        self.assertEqual(first_bytes, second_bytes)


if __name__ == "__main__":
    ARCHIVES = sys.argv[1:3]
    DIRECTORY, INVENTORY = sys.argv[3:]
    unittest.main(argv=[sys.argv[0]])
