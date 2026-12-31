"""Stage declared inputs and package the pinned APM CLI's output."""

import gzip
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

from apm.private import stage_lock


def write_archive(
    source: pathlib.Path, archive: pathlib.Path, unpacked: pathlib.Path
) -> None:
    with tarfile.open(source, "r:gz") as packed:
        packed.extractall(unpacked, filter="data")
        # APM v1.0.2 emits only regular files in native path order.
        members = sorted(
            packed.getmembers(), key=lambda member: pathlib.PurePosixPath(member.name)
        )

    with (
        archive.open("wb") as raw,
        gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed,
        tarfile.open(
            fileobj=compressed, mode="w", format=tarfile.GNU_FORMAT
        ) as ordered,
    ):
        for member in members:
            with (unpacked / member.name).open("rb") as content:
                ordered.addfile(member, content)


def write_directory(
    directory: pathlib.Path, inventory: pathlib.Path, unpacked: pathlib.Path
) -> None:
    (bundle,) = unpacked.iterdir()

    shutil.copytree(bundle, directory, dirs_exist_ok=True)
    parts = [
        {"kind": "skill", "path": path.relative_to(bundle).as_posix()}
        for path in (bundle / "skills").rglob("*")
        if path.is_file()
    ]
    if (bundle / "mcp.json").is_file():
        parts.append({"kind": "mcp", "path": "mcp.json"})
    parts.sort(key=lambda part: part["path"])
    inventory.write_text(
        json.dumps({"schema_version": 1, "parts": parts}) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _stage_inputs(project: pathlib.Path, spec: dict) -> None:
    if "files" in spec and "dependencies" in spec:
        files = spec["files"]
        dependencies = spec["dependencies"]
    else:
        files = spec
        dependencies = []
    for relative, source in files.items():
        destination = project / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, destination)
    if dependencies:
        stage_lock.stage_dependencies(project, dependencies)


def pack(
    executable: pathlib.Path,
    inputs: dict,
    archive: pathlib.Path,
    directory: pathlib.Path,
    inventory: pathlib.Path,
) -> None:
    executable = executable.absolute()
    with tempfile.TemporaryDirectory(prefix="rules-apm-") as temp_dir:
        root = pathlib.Path(temp_dir)
        project = root / "project"
        dist = root / "dist"
        _stage_inputs(project, inputs)

        home = root / "home"
        home.mkdir()
        env = {
            "APM_HOME": str(home / ".apm"),
            "HOME": str(home),
            "USERPROFILE": str(home),
            "TEMP": str(root),
            "TMP": str(root),
            "TMPDIR": str(root),
            "PATH": "",
            # Skip APM's automatic CLI update check in addition to offline pack.
            # https://microsoft.github.io/apm/reference/environment-variables/#registry-mcp-and-proxy
            "PROXY_REGISTRY_ONLY": "1",
        }
        if os.name == "nt" and "SystemRoot" in os.environ:
            # APM resolves the ProgramData folder on startup. Bazel actions
            # inherit only SystemRoot, so derive the rest from its drive.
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
        archives = list(dist.glob("*.tar.gz"))
        if len(archives) != 1:
            raise ValueError(
                f"APM should produce one bundle archive, found {len(archives)}"
            )
        unpacked = root / "unpacked"
        write_archive(archives[0], archive, unpacked)
        write_directory(directory, inventory, unpacked)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    executable_path, input_manifest, archive_path, directory_path, inventory_path = map(
        pathlib.Path, argv
    )
    pack(
        executable_path,
        json.loads(input_manifest.read_text(encoding="utf-8")),
        archive_path,
        directory_path,
        inventory_path,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
