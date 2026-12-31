"""Verify offline staging of verified lockfile dependencies for apm_pack."""

import hashlib
import itertools
import pathlib
import sys
import tempfile
import unittest

import ruamel.yaml

from apm.private import stage_lock

_COMMIT = "d800d55314bee60d9c27f2be5af94fd44228db7b"


def _resolution_only_fixture(
    root: pathlib.Path,
) -> tuple[dict, dict, list[dict]]:
    kiln = root / "kiln"
    (kiln / ".apm" / "skills" / "kiln-label").mkdir(parents=True)
    kiln_manifest = kiln / "apm.yml"
    kiln_skill = kiln / ".apm" / "skills" / "kiln-label" / "SKILL.md"
    kiln_manifest.write_text("name: kiln\nversion: 0.1.0\n", encoding="utf-8")
    kiln_skill.write_text(
        "---\nname: kiln-label\ndescription: Label.\n---\nBody.\n", encoding="utf-8"
    )

    zebra = root / "zebra"
    zebra.mkdir(parents=True)
    zebra_skill = zebra / "SKILL.md"
    zebra_skill.write_text(
        "---\nname: zebra\ndescription: Stripes.\n---\nBody.\n", encoding="utf-8"
    )

    manifest = {
        "name": "survey",
        "version": "0.1.0",
        "dependencies": {
            "apm": [
                f"selamy-labs/rules_apm/apm/testdata/skills/Zebra#{_COMMIT}",
                "../kiln",
            ]
        },
    }
    lock = {
        "lockfile_version": "4",
        "apm_version": "1.0.2",
        "manifest_targets": [],
        "dependencies": [
            {
                "repo_url": "_local/kiln",
                "name": "kiln",
                "version": "0.1.0",
                "package_type": "apm_package",
                "source": "local",
                "local_path": "../kiln",
                "content_hash": "sha256:" + "1" * 64,
            },
            {
                "repo_url": "selamy-labs/rules_apm",
                "name": "zebra",
                "host": "github.com",
                "resolved_commit": _COMMIT,
                "resolved_ref": _COMMIT,
                "version": "unknown",
                "virtual_path": "apm/testdata/skills/Zebra",
                "is_virtual": True,
                "package_type": "claude_skill",
                "content_hash": "sha256:" + "2" * 64,
            },
        ],
        "deployments": [],
    }
    hub_deps = [
        {
            "kind": "local",
            "key": "../kiln",
            "files": {
                "apm.yml": str(kiln_manifest),
                ".apm/skills/kiln-label/SKILL.md": str(kiln_skill),
            },
        },
        {
            "kind": "remote",
            "key": f"selamy-labs/rules_apm/apm/testdata/skills/Zebra#{_COMMIT}",
            "files": {
                "SKILL.md": str(zebra_skill),
            },
        },
    ]
    return manifest, lock, hub_deps


def _write_project(project: pathlib.Path, manifest: dict, lock: dict) -> None:
    yaml = ruamel.yaml.YAML(typ="safe", pure=True)
    project.mkdir(parents=True, exist_ok=True)
    with (project / "apm.yml").open("w", encoding="utf-8", newline="\n") as handle:
        yaml.dump(manifest, handle)
    with (project / "apm.lock.yaml").open(
        "w", encoding="utf-8", newline="\n"
    ) as handle:
        yaml.dump(lock, handle)


class StageLockTest(unittest.TestCase):
    def test_resolution_only_lock_stages_verified_skills_regardless_of_order(self):
        yaml = ruamel.yaml.YAML(typ="safe", pure=True)
        with tempfile.TemporaryDirectory() as temp_dir:
            sources = pathlib.Path(temp_dir) / "sources"
            manifest, lock, hub_deps = _resolution_only_fixture(sources)
            expected_kiln = (
                "sha256:"
                + hashlib.sha256(
                    (sources / "kiln/.apm/skills/kiln-label/SKILL.md").read_bytes()
                ).hexdigest()
            )
            expected_zebra = (
                "sha256:"
                + hashlib.sha256((sources / "zebra/SKILL.md").read_bytes()).hexdigest()
            )

            for row_order, dep_order in itertools.product(
                itertools.permutations(lock["dependencies"]),
                itertools.permutations(hub_deps),
            ):
                with (
                    self.subTest(
                        rows=[row["name"] for row in row_order],
                        deps=[dep["key"] for dep in dep_order],
                    ),
                    tempfile.TemporaryDirectory() as work_dir,
                ):
                    project = pathlib.Path(work_dir) / "project"
                    _write_project(
                        project, manifest, lock | {"dependencies": list(row_order)}
                    )

                    stage_lock.stage_dependencies(project, list(dep_order))

                    staged_manifest = yaml.load(project / "apm.yml")
                    staged_lock = yaml.load(project / "apm.lock.yaml")
                    by_name = {row["name"]: row for row in staged_lock["dependencies"]}
                    self.assertEqual(staged_manifest["dependencies"]["apm"], [])
                    self.assertEqual(
                        by_name["kiln"]["deployed_file_hashes"],
                        {".agents/skills/kiln-label/SKILL.md": expected_kiln},
                    )
                    self.assertEqual(
                        by_name["zebra"]["deployed_file_hashes"],
                        {".agents/skills/zebra/SKILL.md": expected_zebra},
                    )
                    self.assertTrue(
                        (project / ".agents/skills/kiln-label/SKILL.md").is_file()
                    )
                    self.assertTrue(
                        (project / ".agents/skills/zebra/SKILL.md").is_file()
                    )

    def test_colliding_deployed_skill_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            manifest, lock, hub_deps = _resolution_only_fixture(root / "sources")
            kiln_copy = root / "sources/kiln/.apm/skills/zebra/SKILL.md"
            kiln_copy.parent.mkdir(parents=True)
            kiln_copy.write_text("---\nname: zebra\n---\nDup.\n", encoding="utf-8")
            hub_deps[0]["files"][".apm/skills/zebra/SKILL.md"] = str(kiln_copy)
            project = root / "project"
            _write_project(project, manifest, lock)

            with self.assertRaisesRegex(ValueError, "Colliding staged path"):
                stage_lock.stage_dependencies(project, hub_deps)

    def test_dependency_skill_clashing_with_project_skill_is_rejected(self):
        remote_key = f"selamy-labs/rules_apm/apm/testdata/skills/Zebra#{_COMMIT}"
        cases = [
            ("skills", "zebra", "zebra", remote_key),
            ("skills", "Zebra", "zebra", remote_key),
            (".apm/skills", "zebra", "zebra", remote_key),
            (".apm/skills", "Zebra", "zebra", remote_key),
            (".agents/skills", "Zebra", "zebra", remote_key),
            ("skills", "Kiln-Label", "kiln-label", "../kiln"),
            (".apm/skills", "kiln-label", "kiln-label", "../kiln"),
        ]
        for folder, project_skill, dep_skill, dep_origin in cases:
            with (
                self.subTest(
                    folder=folder,
                    project_skill=project_skill,
                    dep_skill=dep_skill,
                ),
                tempfile.TemporaryDirectory() as temp_dir,
            ):
                root = pathlib.Path(temp_dir)
                manifest, lock, hub_deps = _resolution_only_fixture(root / "sources")
                project = root / "project"
                _write_project(project, manifest, lock)
                project_skill_file = project / folder / project_skill / "SKILL.md"
                project_skill_file.parent.mkdir(parents=True)
                project_skill_file.write_text("OWN\n", encoding="utf-8")

                with self.assertRaises(ValueError) as raised:
                    stage_lock.stage_dependencies(project, hub_deps)

                message = str(raised.exception)
                self.assertIn("Colliding", message)
                self.assertIn(repr(dep_skill), message)
                self.assertIn(dep_origin, message)
                self.assertIn(repr(project_skill), message)
                self.assertIn(f"{folder}/{project_skill}", message)
                self.assertEqual(
                    project_skill_file.read_text(encoding="utf-8"), "OWN\n"
                )

    def test_case_colliding_dependency_skills_are_rejected(self):
        remote_key = f"selamy-labs/rules_apm/apm/testdata/skills/Zebra#{_COMMIT}"
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            manifest, lock, hub_deps = _resolution_only_fixture(root / "sources")
            kiln_copy = root / "sources/kiln/.apm/skills/Zebra/SKILL.md"
            kiln_copy.parent.mkdir(parents=True)
            kiln_copy.write_text("---\nname: Zebra\n---\nDup.\n", encoding="utf-8")
            hub_deps[0]["files"][".apm/skills/Zebra/SKILL.md"] = str(kiln_copy)
            project = root / "project"
            _write_project(project, manifest, lock)

            with self.assertRaises(ValueError) as raised:
                stage_lock.stage_dependencies(project, hub_deps)

            message = str(raised.exception)
            self.assertIn("Colliding", message)
            self.assertIn("'zebra'", message)
            self.assertIn(remote_key, message)
            self.assertIn("'Zebra'", message)
            self.assertIn("../kiln", message)

    def test_non_clashing_project_skill_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            manifest, lock, hub_deps = _resolution_only_fixture(root / "sources")
            project = root / "project"
            _write_project(project, manifest, lock)
            own_skill = project / "skills/local-own/SKILL.md"
            own_skill.parent.mkdir(parents=True)
            own_skill.write_text("OWN\n", encoding="utf-8")

            stage_lock.stage_dependencies(project, hub_deps)

            self.assertEqual(own_skill.read_text(encoding="utf-8"), "OWN\n")
            self.assertTrue((project / ".agents/skills/zebra/SKILL.md").is_file())
            self.assertTrue((project / ".agents/skills/kiln-label/SKILL.md").is_file())

    def test_missing_verified_dependency_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            manifest, lock, hub_deps = _resolution_only_fixture(root / "sources")
            project = root / "project"
            _write_project(project, manifest, lock)

            with self.assertRaisesRegex(ValueError, "do not match apm.lock.yaml"):
                stage_lock.stage_dependencies(project, hub_deps[:1])

    def test_root_skills_directory_takes_precedence_over_dot_apm_skills(self):
        yaml = ruamel.yaml.YAML(typ="safe", pure=True)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            manifest, lock, hub_deps = _resolution_only_fixture(root / "sources")
            root_skill = root / "sources/kiln/skills/root-only/SKILL.md"
            root_skill.parent.mkdir(parents=True)
            root_skill.write_text(
                "---\nname: root-only\n---\nRoot.\n", encoding="utf-8"
            )
            hub_deps[0]["files"]["skills/root-only/SKILL.md"] = str(root_skill)
            project = root / "project"
            _write_project(project, manifest, lock)

            stage_lock.stage_dependencies(project, hub_deps)

            staged_lock = yaml.load(project / "apm.lock.yaml")
            kiln_row = next(
                row for row in staged_lock["dependencies"] if row["name"] == "kiln"
            )
            self.assertEqual(
                kiln_row["deployed_files"],
                [".agents/skills/root-only/SKILL.md"],
            )

    def test_non_portable_primitives_are_forwarded_for_apm_admission(self):
        yaml = ruamel.yaml.YAML(typ="safe", pure=True)
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            manifest, lock, hub_deps = _resolution_only_fixture(root / "sources")
            agent_file = root / "sources/kiln/.apm/agents/reviewer.agent.md"
            agent_file.parent.mkdir(parents=True)
            agent_file.write_text("Agent prompt.\n", encoding="utf-8")
            hub_deps[0]["files"][".apm/agents/reviewer.agent.md"] = str(agent_file)
            project = root / "project"
            _write_project(project, manifest, lock)

            stage_lock.stage_dependencies(project, hub_deps)

            staged_lock = yaml.load(project / "apm.lock.yaml")
            kiln_row = next(
                row for row in staged_lock["dependencies"] if row["name"] == "kiln"
            )
            self.assertIn(
                ".agents/agents/reviewer.agent.md", kiln_row["deployed_files"]
            )


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
