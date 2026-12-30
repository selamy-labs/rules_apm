"""Exercise the packed plugin and its output groups through the Bazel rule."""

import hashlib
import json
import pathlib
import sys
import tarfile
import unittest

from python.runfiles import runfiles

FIXTURE_SHA256 = "85ca8f29168d27312d40dc4861135f8f2f1ba431ec040c3a81b109b7c6395d98"


def known_part_paths_v1(inventory):
    """Read skill and MCP paths from a schema version 1 inventory."""
    return [
        part["path"] for part in inventory["parts"] if part["kind"] in {"skill", "mcp"}
    ]


class PackTest(unittest.TestCase):
    def __init__(
        self, method_name: str, archives: list[str], directory: str, inventory: str
    ) -> None:
        super().__init__(method_name)
        self.archives = archives
        self.directory = directory
        self.inventory = inventory

    def test_plugin_archive_contains_declared_and_locked_content(self):
        root = "sample-sorting-0.1.0/"
        archive_path = runfiles.Create().Rlocation(self.archives[0])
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

    def test_plugin_identity_comes_from_apm_manifest(self):
        archive_path = runfiles.Create().Rlocation(self.archives[0])
        expected_fields = (("name", "sample-sorting"), ("version", "0.1.0"))

        with tarfile.open(archive_path, "r:gz") as archive:
            manifest = archive.extractfile("sample-sorting-0.1.0/plugin.json")
            plugin = json.load(manifest)

        for field, expected in expected_fields:
            with self.subTest(field=field):
                self.assertEqual(plugin[field], expected)

    def test_directory_has_the_same_files_as_the_archive(self):
        runfiles_env = runfiles.Create()
        directory = pathlib.Path(runfiles_env.Rlocation(self.directory))
        root = "sample-sorting-0.1.0/"

        with tarfile.open(runfiles_env.Rlocation(self.archives[0]), "r:gz") as archive:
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
        inventory = pathlib.Path(runfiles_env.Rlocation(self.inventory))

        expected = {
            "schema_version": 1,
            "parts": [
                {"kind": "mcp", "path": "mcp.json"},
                {"kind": "skill", "path": "skills/Zebra/SKILL.md"},
                {"kind": "skill", "path": "skills/rock-labels/SKILL.md"},
                {"kind": "skill", "path": "skills/sort-samples/SKILL.md"},
            ],
        }

        packed = json.loads(inventory.read_text(encoding="utf-8"))

        self.assertEqual(packed, expected)

    def test_inventory_reader_ignores_unknown_kinds(self):
        runfiles_env = runfiles.Create()
        inventory = pathlib.Path(runfiles_env.Rlocation(self.inventory))
        packed = json.loads(inventory.read_text(encoding="utf-8"))
        packed["parts"].insert(0, {"kind": "future", "path": "extra.json"})
        expected = [
            "mcp.json",
            "skills/Zebra/SKILL.md",
            "skills/rock-labels/SKILL.md",
            "skills/sort-samples/SKILL.md",
        ]

        paths = known_part_paths_v1(packed)

        self.assertEqual(paths, expected)

    def test_archives_match_the_canonical_fixture(self):
        runfiles_env = runfiles.Create()
        for location in self.archives:
            with self.subTest(archive=location):
                path = pathlib.Path(runfiles_env.Rlocation(location))

                with tarfile.open(path, "r:gz") as archive:
                    entries = archive.getnames()
                with path.open("rb") as compressed:
                    digest = hashlib.file_digest(compressed, "sha256").hexdigest()
                print(f"{path.name} SHA-256 {digest}, entries {entries}", flush=True)

                self.assertEqual(
                    (entries, digest),
                    (sorted(entries, key=pathlib.PurePosixPath), FIXTURE_SHA256),
                )

    def test_identical_inputs_pack_identical_bytes_across_actions(self):
        runfiles_env = runfiles.Create()
        first, second = [
            pathlib.Path(runfiles_env.Rlocation(path)) for path in self.archives
        ]

        first_bytes, second_bytes = first.read_bytes(), second.read_bytes()

        self.assertEqual(first_bytes, second_bytes)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    archives = argv[:2]
    directory, inventory = argv[2:]
    methods = unittest.defaultTestLoader.getTestCaseNames(PackTest)
    suite = unittest.TestSuite(
        PackTest(method, archives, directory, inventory) for method in methods
    )
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
