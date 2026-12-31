"""Derive APM's offline deployment view from verified lockfile hub inputs."""

from __future__ import annotations

import hashlib
import pathlib
import re
import shutil

import ruamel.yaml

_NON_PORTABLE_DIRS = frozenset(
    {"agents", "commands", "prompts", "instructions", "hooks", "extensions"}
)
_PROJECT_SKILL_ROOTS = ("skills", ".apm/skills", ".agents/skills")
_SKIP_SKILL_ROOT_FILES = frozenset({"apm.yml", "apm.lock.yaml", "plugin.json"})
_VALID_SKILL_NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def _lock_row_key(row: dict) -> str:
    if row.get("source") == "local":
        return str(row["local_path"])
    repo = str(row.get("materialization_repo_url") or row["repo_url"]).lower()
    subdirectory = str(row.get("virtual_path") or "")
    commit = str(row["resolved_commit"])
    return f"{repo}{'/' + subdirectory if subdirectory else ''}#{commit}"


def _dependency_key(dependency: dict) -> str:
    key = str(dependency["key"])
    if dependency.get("kind") == "local" or "#" not in key:
        return key
    ref, commit = key.rsplit("#", 1)
    parts = ref.split("/", 2)
    if len(parts) < 2:
        return key
    repo = f"{parts[0]}/{parts[1]}".lower()
    subdirectory = "/" + parts[2] if len(parts) == 3 else ""
    return f"{repo}{subdirectory}#{commit}"


def _skill_name_for_row(row: dict) -> str:
    candidate = row.get("name")
    if isinstance(candidate, str) and _VALID_SKILL_NAME.fullmatch(candidate):
        return candidate
    source = str(row.get("virtual_path") or row.get("repo_url") or "skill")
    leaf = source.rstrip("/").rsplit("/", 1)[-1].lower()
    cleaned = re.sub(r"-{2,}", "-", re.sub(r"[^a-z0-9-]+", "-", leaf)).strip("-")
    return cleaned[:64].rstrip("-") or "skill"


def _package_skill_prefix(files: dict[str, str]) -> str:
    for relative in files:
        parts = pathlib.PurePosixPath(relative).parts
        if len(parts) == 3 and parts[0] == "skills" and parts[2] == "SKILL.md":
            return "skills/"
    return ".apm/skills/"


def _mapped_package_path(relative: str, skill_prefix: str) -> str | None:
    if relative.startswith(skill_prefix):
        return ".agents/skills/" + relative[len(skill_prefix) :]
    if relative == "hooks.json":
        return ".agents/hooks.json"
    stripped = relative.removeprefix(".apm/")
    parts = pathlib.PurePosixPath(stripped).parts
    if len(parts) >= 2 and parts[0] in _NON_PORTABLE_DIRS:
        return ".agents/" + stripped
    return None


def _deployed_mappings(row: dict, files: dict[str, str]) -> dict[str, str]:
    if row.get("package_type") == "claude_skill":
        skill_name = _skill_name_for_row(row)
        return {
            f".agents/skills/{skill_name}/{relative}": source
            for relative, source in sorted(files.items())
            if relative not in _SKIP_SKILL_ROOT_FILES
        }
    skill_prefix = _package_skill_prefix(files)
    mapped: dict[str, str] = {}
    for relative, source in sorted(files.items()):
        target = _mapped_package_path(relative, skill_prefix)
        if target is not None:
            mapped[target] = source
    return mapped


def _existing_skills(project: pathlib.Path) -> dict[str, tuple[str, str]]:
    skills: dict[str, tuple[str, str]] = {}
    for root in _PROJECT_SKILL_ROOTS:
        directory = project / root
        if not directory.is_dir():
            continue
        entries = (entry for entry in sorted(directory.iterdir()) if entry.is_dir())
        for entry in entries:
            skills.setdefault(
                entry.name.casefold(), (entry.name, f"{root}/{entry.name}")
            )
    return skills


def _claim_staged_skill(
    claimed_skills: dict[str, tuple[str, str]],
    parts: tuple[str, ...],
    origin: str,
    deployed_rel: str,
) -> None:
    if len(parts) < 3 or parts[0] != ".agents" or parts[1] != "skills":
        return
    skill_name = parts[2]
    folded = skill_name.casefold()
    existing = claimed_skills.get(folded)
    if existing is None:
        claimed_skills[folded] = (skill_name, origin)
        return
    existing_name, existing_origin = existing
    if (existing_name, existing_origin) != (skill_name, origin):
        raise ValueError(
            f"Colliding staged path {deployed_rel}: "
            f"skill {skill_name!r} from {origin} clashes with "
            f"{existing_name!r} from {existing_origin}"
        )


def _stage_row_files(
    project: pathlib.Path,
    origin: str,
    mappings: dict[str, str],
    claimed: set[str],
    claimed_skills: dict[str, tuple[str, str]],
) -> tuple[list[str], dict[str, str]]:
    hashes: dict[str, str] = {}
    for deployed_rel, source in sorted(mappings.items()):
        parts = pathlib.PurePosixPath(deployed_rel).parts
        if not parts or parts[0] != ".agents" or ".." in parts:
            raise ValueError(f"Unsafe staged dependency path: {deployed_rel}")
        _claim_staged_skill(claimed_skills, parts, origin, deployed_rel)
        destination = project / deployed_rel
        if deployed_rel in claimed or destination.exists():
            raise ValueError(f"Colliding staged path: {deployed_rel}")
        claimed.add(deployed_rel)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(source, destination)
        digest = hashlib.sha256(destination.read_bytes()).hexdigest()
        hashes[deployed_rel] = f"sha256:{digest}"
    return sorted(hashes), hashes


def stage_dependencies(project: pathlib.Path, dependencies: list[dict]) -> None:
    """Stage verified lockfile packages and derive offline deployment records."""
    yaml = ruamel.yaml.YAML(typ="safe", pure=True)
    manifest_path = project / "apm.yml"
    lock_path = project / "apm.lock.yaml"
    manifest = yaml.load(manifest_path)
    lock = yaml.load(lock_path)
    if not isinstance(manifest, dict) or not isinstance(lock, dict):
        raise ValueError("Expected apm.yml and apm.lock.yaml mappings")

    hub_by_key = {_dependency_key(dep): dep for dep in dependencies}
    rows = lock.get("dependencies") or []
    row_keys = [_lock_row_key(row) for row in rows]
    if len(hub_by_key) != len(dependencies) or set(row_keys) != set(hub_by_key):
        raise ValueError("Verified lockfile hub inputs do not match apm.lock.yaml")

    claimed: set[str] = set()
    claimed_skills = _existing_skills(project)
    for row, key in zip(rows, row_keys):
        dep = hub_by_key[key]
        mappings = _deployed_mappings(row, dep["files"])
        deployed_files, deployed_hashes = _stage_row_files(
            project, dep["key"], mappings, claimed, claimed_skills
        )
        row["deployed_files"] = deployed_files
        row["deployed_file_hashes"] = deployed_hashes

    manifest_deps = dict(manifest.get("dependencies") or {})
    manifest_deps["apm"] = []
    manifest["dependencies"] = manifest_deps

    with manifest_path.open("w", encoding="utf-8", newline="\n") as handle:
        yaml.dump(manifest, handle)
    with lock_path.open("w", encoding="utf-8", newline="\n") as handle:
        yaml.dump(lock, handle)
