"""Verify offline apm_pack outputs built from verified lockfile hub inputs."""

from __future__ import annotations

import json
import pathlib
import sys
import tarfile
import unittest

from python.runfiles import runfiles


class SurveyPackTest(unittest.TestCase):
    def __init__(
        self, method_name: str, archive: str, directory: str, inventory: str
    ) -> None:
        super().__init__(method_name)
        self.archive = archive
        self.directory = directory
        self.inventory = inventory

    def test_archive_contains_verified_remote_and_local_skills(self):
        root = "survey-0.1.0/"
        archive_path = runfiles.Create().Rlocation(self.archive)
        expected = [
            root + "apm.lock.yaml",
            root + "mcp.json",
            root + "plugin.json",
            root + "skills/kiln-label/SKILL.md",
            root + "skills/zebra/SKILL.md",
        ]

        with tarfile.open(archive_path, "r:gz") as archive:
            entries = archive.getnames()

        self.assertEqual(entries, expected)

    def test_plugin_manifest_comes_from_authoritative_survey_manifest(self):
        archive_path = runfiles.Create().Rlocation(self.archive)

        with tarfile.open(archive_path, "r:gz") as archive:
            manifest = json.load(archive.extractfile("survey-0.1.0/plugin.json"))

        self.assertEqual((manifest["name"], manifest["version"]), ("survey", "0.1.0"))

    def test_directory_matches_archive_contents(self):
        runfiles_env = runfiles.Create()
        directory = pathlib.Path(runfiles_env.Rlocation(self.directory))
        root = "survey-0.1.0/"

        with tarfile.open(runfiles_env.Rlocation(self.archive), "r:gz") as archive:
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

    def test_inventory_lists_packed_skills_and_mcp(self):
        inventory_path = pathlib.Path(runfiles.Create().Rlocation(self.inventory))
        expected = {
            "schema_version": 1,
            "parts": [
                {"kind": "mcp", "path": "mcp.json"},
                {"kind": "skill", "path": "skills/kiln-label/SKILL.md"},
                {"kind": "skill", "path": "skills/zebra/SKILL.md"},
            ],
        }

        actual = json.loads(inventory_path.read_text(encoding="utf-8"))

        self.assertEqual(actual, expected)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    archive, directory, inventory = argv
    methods = unittest.defaultTestLoader.getTestCaseNames(SurveyPackTest)
    suite = unittest.TestSuite(
        SurveyPackTest(method, archive, directory, inventory) for method in methods
    )
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
