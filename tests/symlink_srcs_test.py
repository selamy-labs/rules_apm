"""Verify apm_pack symlink rejection and external repository handling."""

from __future__ import annotations

import contextlib
import dataclasses
import json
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
    executable: str
    manifest: str
    lockfile: str
    skill: str


@dataclasses.dataclass(frozen=True)
class _FixtureBytes:
    manifest: bytes
    lockfile: bytes
    skill: bytes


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


@contextlib.contextmanager
def _chdir(directory: pathlib.Path):
    previous = os.getcwd()
    os.chdir(directory)
    try:
        yield
    finally:
        os.chdir(previous)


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


def _write_project_files(project: pathlib.Path, fixture: _FixtureBytes) -> None:
    (project / "skills" / "quartz").mkdir(parents=True)
    (project / "apm.yml").write_bytes(fixture.manifest)
    (project / "apm.lock.yaml").write_bytes(fixture.lockfile)
    (project / "skills" / "quartz" / "SKILL.md").write_bytes(fixture.skill)


def _setup_sandbox_layouts(
    test: unittest.TestCase, root: pathlib.Path, fixture: _FixtureBytes
) -> tuple[pathlib.Path, pathlib.Path]:
    workspace = root / "workspace"
    execroot = root / "execroot"
    sandbox = root / "sandbox"
    ext_real = root / "ext-real"
    cas = root / "cas"

    _write_project_files(workspace, fixture)
    _create_symlink_or_skip(
        test, "SKILL.md", workspace / "skills" / "quartz" / "alias.md"
    )
    _write_project_files(ext_real, fixture)
    (ext_real / "notes.md").write_text("top level\n", encoding="utf-8")
    cas.mkdir()
    (cas / "blob-skill").write_bytes(fixture.skill)

    execroot.mkdir()
    _create_symlink_or_skip(
        test, str(workspace / "skills"), execroot / "skills", target_is_directory=True
    )
    ext_repo = execroot / "external" / "+_repo_rules+sample"
    ext_repo.mkdir(parents=True)
    _create_symlink_or_skip(test, str(ext_real / "apm.yml"), ext_repo / "apm.yml")
    _create_symlink_or_skip(
        test, str(ext_real / "apm.lock.yaml"), ext_repo / "apm.lock.yaml"
    )
    _create_symlink_or_skip(
        test, str(ext_real / "skills"), ext_repo / "skills", target_is_directory=True
    )
    _create_symlink_or_skip(test, str(ext_real / "notes.md"), ext_repo / "notes.md")

    (sandbox / "skills" / "quartz").mkdir(parents=True)
    _create_symlink_or_skip(
        test,
        str(execroot / "skills" / "quartz" / "SKILL.md"),
        sandbox / "skills" / "quartz" / "SKILL.md",
    )
    _create_symlink_or_skip(
        test,
        str(execroot / "skills" / "quartz" / "alias.md"),
        sandbox / "skills" / "quartz" / "alias.md",
    )
    (sandbox / "remote" / "skills" / "quartz").mkdir(parents=True)
    _create_symlink_or_skip(
        test,
        str(cas / "blob-skill"),
        sandbox / "remote" / "skills" / "quartz" / "SKILL.md",
    )

    sandbox_ext = sandbox / "external" / "+_repo_rules+sample"
    (sandbox_ext / "skills" / "quartz").mkdir(parents=True)
    for rel in ("apm.yml", "apm.lock.yaml", "notes.md", "skills/quartz/SKILL.md"):
        _create_symlink_or_skip(test, str(ext_repo / rel), sandbox_ext / rel)

    return execroot, sandbox


class SymlinkSrcsTest(unittest.TestCase):
    def __init__(self, method_name: str, paths: _TestPaths) -> None:
        super().__init__(method_name)
        self.paths = paths

    def _load_fixture(self) -> tuple[pathlib.Path, _FixtureBytes]:
        env = runfiles.Create()
        executable = pathlib.Path(env.Rlocation(self.paths.executable)).absolute()
        fixture = _FixtureBytes(
            manifest=pathlib.Path(env.Rlocation(self.paths.manifest)).read_bytes(),
            lockfile=pathlib.Path(env.Rlocation(self.paths.lockfile)).read_bytes(),
            skill=pathlib.Path(env.Rlocation(self.paths.skill)).read_bytes(),
        )
        return executable, fixture

    def test_pack_rejects_file_and_directory_symlinks_naming_all(self):
        executable, fixture = self._load_fixture()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            project = root / "project"
            _write_project_files(project, fixture)
            _create_symlink_or_skip(
                self, "SKILL.md", project / "skills" / "quartz" / "alias.md"
            )
            _create_symlink_or_skip(
                self,
                "quartz",
                project / "skills" / "linked-dir",
                target_is_directory=True,
            )

            direct_members = _run_direct_apm_pack(executable, project)
            self.assertNotIn(
                "symlink-sample-0.1.0/skills/quartz/alias.md", direct_members
            )
            self.assertNotIn(
                "symlink-sample-0.1.0/skills/linked-dir/SKILL.md", direct_members
            )

            with self.assertRaises(ValueError) as raised:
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
                    root / "out.tar.gz",
                    root / "out.plugin",
                    root / "out.primitives.json",
                )

            message = str(raised.exception)
            self.assertIn("skills/quartz/alias.md", message)
            self.assertIn("skills/linked-dir/SKILL.md", message)

    def test_pack_action_rejects_symlink_for_each_archive_format(self):
        executable, fixture = self._load_fixture()
        files = {
            relative: relative
            for relative in (
                "apm.yml",
                "apm.lock.yaml",
                "skills/quartz/SKILL.md",
                "skills/quartz/alias.md",
            )
        }
        # apm_pack writes a flat mapping for tar.gz and a structured one for zip.
        payloads = {
            "tar.gz": files,
            "zip": {"files": files, "dependencies": [], "archive_format": "zip"},
        }
        for archive_format, payload in payloads.items():
            with (
                self.subTest(archive_format=archive_format),
                tempfile.TemporaryDirectory() as temp_dir,
            ):
                execroot = pathlib.Path(temp_dir)
                _write_project_files(execroot, fixture)
                _create_symlink_or_skip(
                    self, "SKILL.md", execroot / "skills" / "quartz" / "alias.md"
                )
                (execroot / "bazel-out").mkdir()
                (execroot / "bazel-out" / "inputs.json").write_text(
                    json.dumps(payload), encoding="utf-8"
                )

                with _chdir(execroot), self.assertRaises(ValueError) as raised:
                    pack.main(
                        [
                            str(executable),
                            "bazel-out/inputs.json",
                            f"out.{archive_format}",
                            "out.plugin",
                            "out.primitives.json",
                        ]
                    )

                self.assertEqual(
                    str(raised.exception),
                    "apm_pack does not allow symlinked source files in srcs: "
                    "skills/quartz/alias.md. Replace symlinks with regular files "
                    "or remove them from srcs.",
                )

    def test_replacing_symlink_with_regular_copy_packs_the_file(self):
        executable, fixture = self._load_fixture()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            project = root / "project"
            _write_project_files(project, fixture)
            alias = project / "skills" / "quartz" / "alias.md"
            _create_symlink_or_skip(self, "SKILL.md", alias)
            inputs = {
                "apm.yml": str(project / "apm.yml"),
                "apm.lock.yaml": str(project / "apm.lock.yaml"),
                "skills/quartz/SKILL.md": str(
                    project / "skills" / "quartz" / "SKILL.md"
                ),
                "skills/quartz/alias.md": str(alias),
            }

            with self.assertRaisesRegex(ValueError, "skills/quartz/alias\\.md"):
                pack.pack(
                    executable,
                    inputs,
                    root / "failed.tar.gz",
                    root / "failed.plugin",
                    root / "failed.primitives.json",
                )

            alias.unlink()
            alias.write_bytes(fixture.skill)
            archive = root / "out.tar.gz"
            pack.pack(
                executable,
                inputs,
                archive,
                root / "out.plugin",
                root / "out.primitives.json",
            )

            actual = _read_tar_files(archive)
            expected = _run_direct_apm_pack(executable, project)
            self.assertEqual(actual, expected)
            self.assertIn("symlink-sample-0.1.0/skills/quartz/alias.md", actual)

    def test_external_repository_symlinked_layout_packs_regular_files(self):
        executable, fixture = self._load_fixture()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            execroot, sandbox = _setup_sandbox_layouts(self, root, fixture)
            archive = root / "out.tar.gz"
            ext = "external/+_repo_rules+sample"

            with _chdir(sandbox):
                pack.pack(
                    executable,
                    {
                        "files": {
                            "apm.yml": f"{ext}/apm.yml",
                            "apm.lock.yaml": f"{ext}/apm.lock.yaml",
                            "skills/quartz/SKILL.md": f"{ext}/skills/quartz/SKILL.md",
                        },
                        "dependencies": [],
                        "execroot": str(execroot),
                    },
                    archive,
                    root / "out.plugin",
                    root / "out.primitives.json",
                )

            members = _read_tar_files(archive)
            self.assertIn("symlink-sample-0.1.0/skills/quartz/SKILL.md", members)

    def test_remote_executor_symlinked_inputs_fail_instead_of_silently_dropping(self):
        executable, fixture = self._load_fixture()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            execroot, sandbox = _setup_sandbox_layouts(self, root, fixture)
            manifest = sandbox / "apm.yml"
            lockfile = sandbox / "apm.lock.yaml"
            manifest.write_bytes(fixture.manifest)
            lockfile.write_bytes(fixture.lockfile)

            with (
                _chdir(sandbox),
                self.assertRaisesRegex(ValueError, "skills/quartz/SKILL\\.md"),
            ):
                pack.pack(
                    executable,
                    {
                        "files": {
                            "apm.yml": "apm.yml",
                            "apm.lock.yaml": "apm.lock.yaml",
                            "skills/quartz/SKILL.md": "remote/skills/quartz/SKILL.md",
                        },
                        "dependencies": [],
                        "execroot": str(execroot),
                    },
                    root / "out.tar.gz",
                    root / "out.plugin",
                    root / "out.primitives.json",
                )

    def test_is_source_symlink_distinguishes_sandbox_external_and_remote_layouts(self):
        _, fixture = self._load_fixture()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            execroot, sandbox = _setup_sandbox_layouts(self, root, fixture)
            ext = "external/+_repo_rules+sample"
            cases = (
                (
                    "regular file via sandbox",
                    sandbox,
                    "skills/quartz/SKILL.md",
                    "skills/quartz/SKILL.md",
                    False,
                ),
                (
                    "symlink file via sandbox",
                    sandbox,
                    "skills/quartz/alias.md",
                    "skills/quartz/alias.md",
                    True,
                ),
                (
                    "external repo symlinked directory in sandbox",
                    sandbox,
                    f"{ext}/skills/quartz/SKILL.md",
                    "skills/quartz/SKILL.md",
                    False,
                ),
                (
                    "external repo symlinked directory in local execroot",
                    execroot,
                    f"{ext}/skills/quartz/SKILL.md",
                    "skills/quartz/SKILL.md",
                    False,
                ),
                (
                    "external repo top-level file symlink",
                    sandbox,
                    f"{ext}/notes.md",
                    "notes.md",
                    False,
                ),
                (
                    "remote executor CAS file symlink",
                    sandbox,
                    "remote/skills/quartz/SKILL.md",
                    "skills/quartz/SKILL.md",
                    True,
                ),
            )
            for label, cwd, source, relative, expected in cases:
                with self.subTest(case=label), _chdir(cwd):
                    self.assertEqual(
                        pack.is_source_symlink(source, relative, execroot), expected
                    )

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
