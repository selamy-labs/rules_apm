"""Stage declared inputs and run the pinned APM CLI in an isolated project."""

import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


def write_directory(
    archive: Path, directory: Path, inventory: Path, unpacked: Path
) -> None:
    with tarfile.open(archive, "r:gz") as bundle_archive:
        bundle_archive.extractall(unpacked, filter="data")
    (bundle,) = unpacked.iterdir()

    shutil.copytree(bundle, directory, dirs_exist_ok=True)
    primitives = [
        path.relative_to(bundle).as_posix()
        for path in (bundle / "skills").rglob("*")
        if path.is_file()
    ]
    if (bundle / "mcp.json").is_file():
        primitives.append("mcp.json")
    inventory.write_text(
        json.dumps(sorted(primitives)) + "\n", encoding="utf-8", newline="\n"
    )


def pack(
    executable: Path,
    inputs: dict[str, str],
    archive: Path,
    directory: Path,
    inventory: Path,
) -> None:
    executable = executable.absolute()
    with tempfile.TemporaryDirectory(prefix="rules-apm-") as temp_dir:
        root = Path(temp_dir)
        project = root / "project"
        dist = root / "dist"
        for relative, source in inputs.items():
            destination = project / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(source, destination)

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
        shutil.copyfile(archives[0], archive)
        write_directory(archives[0], directory, inventory, root / "unpacked")


if __name__ == "__main__":
    executable_path, input_manifest, archive_path, directory_path, inventory_path = map(
        Path, sys.argv[1:]
    )
    pack(
        executable_path,
        json.loads(input_manifest.read_text(encoding="utf-8")),
        archive_path,
        directory_path,
        inventory_path,
    )
