"""Verify that apm_pack skips symlinked sources to match apm pack."""

from __future__ import annotations

import dataclasses
import io
import os
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

from python.runfiles import runfiles

from apm.private import pack


@dataclasses.dataclass(frozen=True)
class _TestPaths:
    archive: str
    unresolved_archive: str
    executable: str
    manifest: str
    lockfile: str
    skill: str


def _read_tar_files(archive: pathlib.Path) -> dict[str, bytes]:
    with tarfile.open(archive, "r:gz") as packed:
        return {
            member.name: packed.extractfile(member).read()
            for member in packed.getmembers()
            if member.isfile()
        }


def _create_symlink_or_skip(
    test: unittest.TestCase, target: str, link_path: pathlib.Path, **kwargs
) -> None:
    try:
        os.symlink(target, link_path, **kwargs)
    except OSError as exc:
        test.skipTest(f"Symlink creation is unavailable on this host: {exc}")


def _run_direct_apm_pack(
    executable: pathlib.Path, project: pathlib.Path
) -> dict[str, bytes]:
    root = project.parent
    dist = root / "direct-dist"
    home = root / "direct-home"
    home.mkdir()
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


class SymlinkSrcsTest(unittest.TestCase):
    def __init__(self, method_name: str, paths: _TestPaths) -> None:
        super().__init__(method_name)
        self.paths = paths

    def test_bazel_unresolved_symlink_in_srcs_is_skipped(self):
        env = runfiles.Create()
        archive = pathlib.Path(env.Rlocation(self.paths.unresolved_archive))

        members = _read_tar_files(archive)

        self.assertIn("symlink-sample-0.1.0/skills/quartz/SKILL.md", members)
        self.assertNotIn("symlink-sample-0.1.0/skills/quartz/unresolved.md", members)

    def test_bazel_symlink_in_srcs_is_skipped_on_posix(self):
        if os.name == "nt":
            self.skipTest("Bazel actions.symlink copies files by default on Windows")
        env = runfiles.Create()
        archive = pathlib.Path(env.Rlocation(self.paths.archive))

        members = _read_tar_files(archive)

        self.assertIn("symlink-sample-0.1.0/skills/quartz/SKILL.md", members)
        self.assertNotIn("symlink-sample-0.1.0/skills/quartz/alias.md", members)

    def test_pack_skips_file_and_directory_symlinks_matching_apm_pack(self):
        env = runfiles.Create()
        executable = pathlib.Path(env.Rlocation(self.paths.executable)).absolute()
        manifest_bytes = pathlib.Path(env.Rlocation(self.paths.manifest)).read_bytes()
        lockfile_bytes = pathlib.Path(env.Rlocation(self.paths.lockfile)).read_bytes()
        skill_bytes = pathlib.Path(env.Rlocation(self.paths.skill)).read_bytes()

        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            project = root / "project"
            (project / "skills" / "quartz").mkdir(parents=True)
            (project / "apm.yml").write_bytes(manifest_bytes)
            (project / "apm.lock.yaml").write_bytes(lockfile_bytes)
            (project / "skills" / "quartz" / "SKILL.md").write_bytes(skill_bytes)
            _create_symlink_or_skip(
                self, "SKILL.md", project / "skills" / "quartz" / "alias.md"
            )
            _create_symlink_or_skip(
                self,
                "quartz",
                project / "skills" / "linked-dir",
                target_is_directory=True,
            )
            archive = root / "out.tar.gz"
            stderr = io.StringIO()

            with mock.patch.object(sys, "stderr", stderr):
                pack.pack(
                    executable,
                    {
                        "apm.yml": str(project / "apm.yml"),
                        "apm.lock.yaml": str(project / "apm.lock.yaml"),
                        "skills/quartz/SKILL.md": str(
                            project / "skills" / "quartz" / "SKILL.md"
                        ),
                        "skills/quartz/alias.md": str(
                            project / "skills" / "quartz" / "alias.md"
                        ),
                        "skills/linked-dir/SKILL.md": str(
                            project / "skills" / "linked-dir" / "SKILL.md"
                        ),
                    },
                    archive,
                    root / "out.plugin",
                    root / "out.primitives.json",
                )

            actual = _read_tar_files(archive)
            expected = _run_direct_apm_pack(executable, project)

            self.assertEqual(actual, expected)
            self.assertIn("skills/quartz/alias.md", stderr.getvalue())
            self.assertIn("skills/linked-dir/SKILL.md", stderr.getvalue())

    def test_sandbox_wrapped_regular_and_symlink_sources_are_distinguished(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            workspace = root / "workspace"
            execroot = root / "execroot"
            sandbox = root / "sandbox"
            (workspace / "skills" / "quartz").mkdir(parents=True)
            (workspace / "skills" / "quartz" / "SKILL.md").write_text(
                "regular\n", encoding="utf-8"
            )
            _create_symlink_or_skip(
                self, "SKILL.md", workspace / "skills" / "quartz" / "alias.md"
            )
            execroot.mkdir()
            _create_symlink_or_skip(
                self,
                str(workspace / "skills"),
                execroot / "skills",
                target_is_directory=True,
            )
            (sandbox / "skills" / "quartz").mkdir(parents=True)
            _create_symlink_or_skip(
                self,
                str(execroot / "skills" / "quartz" / "SKILL.md"),
                sandbox / "skills" / "quartz" / "SKILL.md",
            )
            _create_symlink_or_skip(
                self,
                str(execroot / "skills" / "quartz" / "alias.md"),
                sandbox / "skills" / "quartz" / "alias.md",
            )

            cases = (
                ("regular file via sandbox", "skills/quartz/SKILL.md", False),
                ("symlink file via sandbox", "skills/quartz/alias.md", True),
            )
            old_cwd = os.getcwd()
            try:
                os.chdir(sandbox)
                for label, rel, expected in cases:
                    with self.subTest(case=label):
                        self.assertEqual(
                            pack.is_source_symlink(rel, rel, execroot), expected
                        )
            finally:
                os.chdir(old_cwd)

    def test_windows_extended_prefix_readlink_is_normalized(self):
        with (
            mock.patch.object(os, "name", "nt"),
            mock.patch.object(
                os, "readlink", return_value="\\\\?\\C:\\execroot\\skills\\a\\SKILL.md"
            ),
        ):
            target = pack._readlink_path(pathlib.Path("skills/a/SKILL.md"))

        self.assertEqual(str(target), "C:\\execroot\\skills\\a\\SKILL.md")


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    paths = _TestPaths(*argv)
    methods = unittest.defaultTestLoader.getTestCaseNames(SymlinkSrcsTest)
    suite = unittest.TestSuite(SymlinkSrcsTest(method, paths) for method in methods)
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
