"""Verify apm_pack without a lockfile for empty and declared dependencies."""

from __future__ import annotations

import dataclasses
import os
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import unittest

from python.runfiles import runfiles

from apm.private import pack


def _read_tar_files(archive: pathlib.Path) -> dict[str, bytes]:
    with tarfile.open(archive, "r:gz") as packed:
        return {
            member.name: packed.extractfile(member).read()
            for member in packed.getmembers()
            if member.isfile()
        }


def _run_direct_apm_pack(
    executable: pathlib.Path, manifest: pathlib.Path, skill: pathlib.Path
) -> dict[str, bytes]:
    with tempfile.TemporaryDirectory(prefix="rules-apm-direct-") as temp_dir:
        root = pathlib.Path(temp_dir)
        project = root / "project"
        dist = root / "dist"
        home = root / "home"
        home.mkdir()
        (project / "skills" / "polish").mkdir(parents=True)
        (project / "apm.yml").write_bytes(manifest.read_bytes())
        (project / "skills" / "polish" / "SKILL.md").write_bytes(skill.read_bytes())
        env = {
            "APM_HOME": str(home / ".apm"),
            "HOME": str(home),
            "USERPROFILE": str(home),
            "TEMP": str(root),
            "TMP": str(root),
            "TMPDIR": str(root),
            "PATH": "",
            "PROXY_REGISTRY_ONLY": "1",
        }
        if os.name == "nt" and "SystemRoot" in os.environ:
            system_root = os.environ["SystemRoot"]
            drive = os.path.splitdrive(system_root)[0]
            env["SystemRoot"] = system_root
            env["SystemDrive"] = drive
            env["ALLUSERSPROFILE"] = env["ProgramData"] = drive + "\\ProgramData"
        subprocess.run(
            [
                str(executable),
                "pack",
                "--format",
                "agent-plugin",
                "--offline",
                "--marketplace",
                "none",
                "--archive",
                "--archive-format",
                "tar.gz",
                "--output",
                str(dist),
            ],
            cwd=project,
            env=env,
            check=True,
        )
        (archive,) = list(dist.glob("*.tar.gz"))
        return _read_tar_files(archive)


@dataclasses.dataclass(frozen=True)
class _TestPaths:
    archive: str
    executable: str
    manifest: str
    skill: str


class NoLockfilePackTest(unittest.TestCase):
    def __init__(self, method_name: str, paths: _TestPaths) -> None:
        super().__init__(method_name)
        self.paths = paths

    def test_no_lockfile_bundle_matches_direct_apm_pack(self):
        env = runfiles.Create()
        packed_archive = pathlib.Path(env.Rlocation(self.paths.archive))
        executable = pathlib.Path(env.Rlocation(self.paths.executable)).absolute()
        manifest = pathlib.Path(env.Rlocation(self.paths.manifest))
        skill = pathlib.Path(env.Rlocation(self.paths.skill))

        actual = _read_tar_files(packed_archive)
        expected = _run_direct_apm_pack(executable, manifest, skill)

        self.assertEqual(actual, expected)

    def test_declared_dependencies_without_lockfile_fail_with_clear_message(self):
        env = runfiles.Create()
        executable = pathlib.Path(env.Rlocation(self.paths.executable)).absolute()
        cases = (
            (
                "apm dependency",
                "name: pebble-notes\nversion: 0.1.0\ndependencies:\n  apm:\n"
                "    - example.invalid/field-kit/rock-labels\n",
            ),
            (
                "mcp dependency",
                "name: pebble-notes\nversion: 0.1.0\ndependencies:\n  mcp:\n"
                "    - example.invalid/mcp-server\n",
            ),
            (
                "lsp dependency",
                "name: pebble-notes\nversion: 0.1.0\ndependencies:\n  lsp:\n"
                "    - example.invalid/lsp-server\n",
            ),
            (
                "dev dependency",
                "name: pebble-notes\nversion: 0.1.0\ndependencies: {}\n"
                "devDependencies:\n  apm:\n    - example.invalid/field-kit/dev\n",
            ),
        )
        for label, manifest_text in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as temp_dir:
                root = pathlib.Path(temp_dir)
                manifest = root / "apm.yml"
                manifest.write_text(manifest_text, encoding="utf-8")

                with self.assertRaisesRegex(ValueError, "lockfile.*dependencies"):
                    pack.pack(
                        executable,
                        {"apm.yml": str(manifest)},
                        root / "out.tar.gz",
                        root / "out.plugin",
                        root / "out.primitives.json",
                    )

    def test_empty_dependency_manifests_pack_without_lockfile(self):
        env = runfiles.Create()
        executable = pathlib.Path(env.Rlocation(self.paths.executable)).absolute()
        skill_bytes = pathlib.Path(env.Rlocation(self.paths.skill)).read_bytes()
        cases = (
            (
                "empty lists",
                "name: pebble-notes\nversion: 0.1.0\ndependencies:\n"
                "  apm: []\n  mcp: []\n",
            ),
            (
                "empty mapping",
                "name: pebble-notes\nversion: 0.1.0\ndependencies: {}\n",
            ),
            (
                "empty devDependencies",
                "name: pebble-notes\nversion: 0.1.0\ndependencies:\n  apm: []\n"
                "devDependencies:\n  apm: []\n",
            ),
        )
        for label, manifest_text in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as temp_dir:
                root = pathlib.Path(temp_dir)
                manifest = root / "apm.yml"
                manifest.write_text(manifest_text, encoding="utf-8")
                skill = root / "SKILL.md"
                skill.write_bytes(skill_bytes)
                archive = root / "out.tar.gz"

                pack.pack(
                    executable,
                    {"apm.yml": str(manifest), "skills/polish/SKILL.md": str(skill)},
                    archive,
                    root / "out.plugin",
                    root / "out.primitives.json",
                )

                members = _read_tar_files(archive)
                self.assertIn("pebble-notes-0.1.0/skills/polish/SKILL.md", members)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    paths = _TestPaths(*argv)
    methods = unittest.defaultTestLoader.getTestCaseNames(NoLockfilePackTest)
    suite = unittest.TestSuite(NoLockfilePackTest(method, paths) for method in methods)
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
