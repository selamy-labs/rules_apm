"""Verify dependencies with the content-hash implementation in pinned APM."""

import argparse
import json
import pathlib
import shutil
import sys
import tempfile

from apm_cli.utils import content_hash
import ruamel.yaml


def empty_dependency_section(section: object) -> bool:
    return section is None or (
        isinstance(section, dict) and all(entries == [] for entries in section.values())
    )


def verify(root: pathlib.Path, digest: str) -> None:
    # APM treats a package-root .apm-pin as its own bookkeeping, outside the hash.
    pin = root / ".apm-pin"
    if pin.exists() or pin.is_symlink():
        raise ValueError("APM package contains an unhashed .apm-pin entry")
    if not content_hash.verify_package_hash(root, digest, framed=True, whole_tree=True):
        raise ValueError("APM package content hash mismatch or unsupported file tree")
    manifest = root / "apm.yml"
    if manifest.is_file():
        package = ruamel.yaml.YAML(typ="safe", pure=True).load(manifest)
        if (
            not isinstance(package, dict)
            or not empty_dependency_section(package.get("dependencies"))
            or not empty_dependency_section(package.get("devDependencies"))
        ):
            raise ValueError(
                "from_lock currently supports dependency packages with no dependencies"
            )


def verify_remote(root: pathlib.Path, digest: str) -> None:
    # Nested BUILD files could make Bazel interpret dependency data as build code.
    reserved = {
        "build",
        "build.bazel",
        "repo.bazel",
        "module.bazel",
        "workspace",
        "workspace.bazel",
    }
    if any(path.name.lower() in reserved for path in root.rglob("*")):
        raise ValueError("Bazel metadata in an APM dependency is unsupported")
    verify(root, digest)


def verify_local(mapping: pathlib.Path, digest: str) -> None:
    files = json.loads(mapping.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(
        prefix="apm-lock-", dir=mapping.parent
    ) as directory:
        root = pathlib.Path(directory)
        for relative, (source, _) in files.items():
            staged = root / relative
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, staged)
        verify(root, digest)
        for relative, (_, output) in files.items():
            shutil.copyfile(root / relative, output)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("digest")
    parser.add_argument("input", type=pathlib.Path)
    parser.add_argument("--local", action="store_true")
    args = parser.parse_args()
    try:
        if args.local:
            verify_local(args.input, args.digest)
        else:
            verify_remote(args.input, args.digest)
    except (ValueError, ruamel.yaml.YAMLError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
