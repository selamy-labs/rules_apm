"""Translate the supported APM manifest and lock pair into repository inputs."""

import json
import pathlib
import posixpath
import re
import sys

from apm_cli.core import target_catalog
import ruamel.yaml

_REPOSITORY = r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+"
_COMPONENT = r"[A-Za-z0-9_][A-Za-z0-9_.-]*"
_SUBDIRECTORY = rf"(?:/{_COMPONENT})*"
_COMMIT = r"[0-9a-f]{40}"
_DIGEST = r"sha256:[0-9a-f]{64}"
_REFERENCE = re.compile(rf"({_REPOSITORY})({_SUBDIRECTORY})#({_COMMIT})")
_ROW_FIELDS = {
    "carried_licenses",
    "content_hash",
    "declared_license",
    "deployed_file_hashes",
    "deployed_files",
    "depth",
    "exec_allowed_types",
    "exec_status",
    "extensions",
    "host",
    "host_type",
    "is_virtual",
    "local_path",
    "materialization_repo_url",
    "name",
    "native_declared",
    "native_plugin",
    "package_targets",
    "package_type",
    "repo_url",
    "resolved_commit",
    "resolved_ref",
    "skill_paths",
    "source",
    "version",
    "virtual_path",
}
_REPAIR = "Run APM 1.0.2 'apm lock' from the directory containing apm.yml."


def local_package(anchor: str, dependency: str) -> str:
    """Map a supported relative dependency to its package in the same module."""
    if not re.fullmatch(r"(?:\./|(?:\.\./)+)" + _COMPONENT + _SUBDIRECTORY, dependency):
        raise ValueError("Unsupported local APM dependency path")
    path = posixpath.normpath(posixpath.join(anchor, dependency))
    if path == ".." or path.startswith("../"):
        raise ValueError("Local APM dependency escapes its Bazel module")
    return path


def dependency_section(manifest: dict, key: str) -> dict:
    section = manifest.get(key)
    if section is None:
        return {}
    if not isinstance(section, dict):
        raise ValueError(f"Expected a mapping in {key}")
    return section


def declared_dependencies(manifest: dict) -> list[str]:
    dependencies = dependency_section(manifest, "dependencies")
    dev_dependencies = dependency_section(manifest, "devDependencies")
    if (
        any(entries != [] for key, entries in dependencies.items() if key != "apm")
        or any(entries != [] for entries in dev_dependencies.values())
        or any(key in manifest for key in ("replace", "default_host", "marketplaces"))
    ):
        raise ValueError("Only direct APM dependencies are supported by from_lock")
    entries = dependencies.get("apm", [])
    if not isinstance(entries, list) or not all(
        isinstance(item, str) for item in entries
    ):
        raise ValueError("Expected a sequence of APM dependency strings")
    return entries


def github_repo(row: dict) -> str:
    repo = row.get("repo_url", "")
    spelling = row.get("materialization_repo_url", repo)
    if not isinstance(repo, str) or not isinstance(spelling, str):
        raise ValueError("Expected string GitHub pin fields")
    if (
        not re.fullmatch(_REPOSITORY, repo)
        or set(repo.split("/")) & {".", ".."}
        or row.get("host") != "github.com"
        or row.get("host_type") not in (None, "github")
        or spelling.lower() != repo.lower()
    ):
        raise ValueError("Expected a GitHub source")
    return spelling


def dependency_identity(declaration: str) -> str:
    match = _REFERENCE.fullmatch(declaration)
    if match is None:
        return declaration
    repo, subdirectory, commit = match.groups()
    return f"{repo.lower()}{subdirectory}#{commit}"


def remote_input(row: dict) -> tuple[str, dict]:
    repo = github_repo(row)
    commit = row.get("resolved_commit", "")
    subdirectory = row.get("virtual_path", "")
    if not all(isinstance(value, str) for value in (commit, subdirectory)):
        raise ValueError("Expected string GitHub pin fields")
    declaration = f"{repo}{'/' + subdirectory if subdirectory else ''}#{commit}"
    if not _REFERENCE.fullmatch(declaration):
        raise ValueError(
            "Expected a GitHub repository or skill directory at a Git commit"
        )
    if row.get("resolved_ref") != commit:
        raise ValueError(
            "Expected a GitHub manifest reference pinned to its full commit"
        )
    expected = "claude_skill" if subdirectory else "apm_package"
    if (
        bool(row.get("is_virtual")) != bool(subdirectory)
        or row.get("package_type") != expected
    ):
        raise ValueError(
            "Only a complete GitHub APM package or skill directory is supported"
        )
    return dependency_identity(declaration), {
        "commit": commit,
        "repo": repo,
        "subdirectory": subdirectory,
        "digest": row["content_hash"],
    }


def locked_input(anchor: str, row: dict) -> tuple[str, dict]:
    if not isinstance(row, dict):
        raise ValueError("Expected an APM lock dependency mapping")
    if row.get("depth", 1) != 1 or set(row) - _ROW_FIELDS:
        raise ValueError("Only direct APM lock rows are supported by from_lock")
    if not re.fullmatch(_DIGEST, str(row.get("content_hash"))):
        raise ValueError("Expected a version 4 APM package content_hash")
    if row.get("source") == "local":
        if row.get("package_type") != "apm_package":
            raise ValueError("Expected a local directory with an APM manifest")
        path = row.get("local_path", "")
        return path, {
            "local": local_package(anchor, path),
            "local_path": path,
            "digest": row["content_hash"],
        }
    if row.get("source") or row.get("local_path"):
        raise ValueError("Unsupported APM lock dependency source")
    return remote_input(row)


def target_tokens(manifest: dict) -> list[str]:
    singular = "target" in manifest
    if singular and "targets" in manifest:
        raise ValueError("Specify only one of targets and target in apm.yml")
    value = manifest.get("targets", manifest.get("target", []))
    if isinstance(value, str):
        value = value.split(",") if singular else [value]
    tokens = [item.strip() for item in string_list(value) if item.strip()]
    return [token.lower() for token in tokens] if singular else tokens


def string_list(value: object) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError("Expected a list of target names")
    return value


def manifest_targets(manifest: dict) -> list[str]:
    try:
        # The APM writer records canonical deployment profiles, excluding vendor targets.
        targets = {
            target_catalog.normalize_target_name(token)
            for token in target_tokens(manifest)
            if not target_catalog.is_vendor_target_id(token)
        }
    except KeyError as error:
        raise ValueError("Expected known APM target names") from error
    return [] if "all" in targets else sorted(targets)


def dependency_rows(manifest: dict, lock: dict) -> list:
    if not isinstance(manifest, dict) or not isinstance(lock, dict):
        raise ValueError("Expected apm.yml and apm.lock.yaml mappings")
    rows = lock.get("dependencies", [])
    if not isinstance(rows, list):
        raise ValueError("Expected a list of locked dependencies")
    version = lock.get("lockfile_version")
    if lock.get("apm_version") != "1.0.2" or version not in ("1", "2", "3", "4"):
        raise ValueError("Expected a supported lock generated by APM 1.0.2")
    if rows and version != "4":
        raise ValueError("Expected a version 4 lock for APM dependencies")
    if manifest_targets(manifest) != sorted(
        string_list(lock.get("manifest_targets", []))
    ):
        raise ValueError("apm.yml and apm.lock.yaml targets differ")
    return rows


def plan(manifest: dict, lock: dict, anchor: str) -> list[dict]:
    rows = dependency_rows(manifest, lock)
    declared = sorted(map(dependency_identity, declared_dependencies(manifest)))
    locked = dict(locked_input(anchor, row) for row in rows)
    if declared != sorted(locked) or len(locked) != len(rows):
        raise ValueError("apm.yml and apm.lock.yaml dependency declarations differ")
    inputs = [locked[key] for key in sorted(locked)]
    local = [entry["local"] for entry in inputs if "local" in entry]
    if len(set(local)) != len(local):
        raise ValueError("Multiple APM dependencies resolve to the same Bazel package")
    return inputs


def main() -> int:
    manifest, lock = map(pathlib.Path, sys.argv[1:3])
    try:
        reader = ruamel.yaml.YAML(typ="safe", pure=True)
        inputs = plan(reader.load(manifest), reader.load(lock), sys.argv[3])
    except (ruamel.yaml.YAMLError, RecursionError):
        print(f"Invalid APM YAML. {_REPAIR}", file=sys.stderr)
        return 1
    except (ValueError, TypeError) as error:
        print(f"{error}. {_REPAIR}", file=sys.stderr)
        return 1
    print(json.dumps(inputs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
