"""Tests for planning and verifying APM dependencies."""

import itertools
import pathlib
import tempfile
import unittest

from apm_cli.utils import content_hash

from apm.private import lock
from apm.private import verify_inputs


def fixture() -> tuple[dict, dict]:
    commit = "1" * 40
    remote = {
        "repo_url": "example/sample",
        "host": "github.com",
        "resolved_commit": commit,
        "resolved_ref": commit,
        "package_type": "apm_package",
        "content_hash": "sha256:" + "2" * 64,
    }
    local = {
        "repo_url": "_local/kiln",
        "source": "local",
        "package_type": "apm_package",
        "local_path": "../kiln",
        "content_hash": "sha256:" + "3" * 64,
    }
    return (
        {"dependencies": {"apm": [f"example/sample#{commit}", "../kiln"]}},
        {
            "lockfile_version": "4",
            "apm_version": "1.0.2",
            "dependencies": [remote, local],
        },
    )


class PlanningTest(unittest.TestCase):
    def test_dependency_order_does_not_change_plan(self):
        manifest, original = fixture()
        expected = lock.plan(manifest, original, "survey")

        for rows in itertools.permutations(original["dependencies"]):
            with self.subTest(rows=rows):
                arranged = original | {"dependencies": list(rows)}

                result = lock.plan(manifest, arranged, "survey")

                self.assertEqual(result, expected)

    def test_lock_must_fit_manifest(self):
        manifest, original = fixture()
        remote, local = manifest["dependencies"]["apm"]
        cases = {
            "missing": [remote],
            "extra": [remote, local, "./wheel"],
            "reference": ["example/sample#" + "5" * 40, local],
        }
        for change, entries in cases.items():
            with self.subTest(change=change):
                arranged = {"dependencies": {"apm": entries}}

                with self.assertRaisesRegex(
                    ValueError, "dependency declarations differ"
                ):
                    lock.plan(arranged, original, "survey")

    def test_local_path_cannot_escape_through_any_ancestor(self):
        for depth in range(7):
            with self.subTest(depth=depth):
                anchor = "/".join(["survey"] * depth)
                dependency = "../" * (depth + 1) + "kiln"

                with self.assertRaisesRegex(ValueError, "escapes its Bazel module"):
                    lock.local_package(anchor, dependency)

    def test_local_path_can_use_any_ancestor_inside_module(self):
        for depth in range(1, 8):
            with self.subTest(depth=depth):
                anchor = "/".join(["survey"] * depth)
                dependency = "../" * depth + "kiln"

                result = lock.local_package(anchor, dependency)

                self.assertEqual(result, "kiln")

    def test_writer_metadata_does_not_change_dependency_inputs(self):
        manifest, original = fixture()
        expected = lock.plan(manifest, original, "survey")
        remote, local = original["dependencies"]
        # Optional provenance and install receipts from APM 1.0.2 LockedDependency.to_dict.
        metadata = {
            "declared_license": "MIT",
            "deployed_files": [".claude/skills/sample/SKILL.md"],
            "deployed_file_hashes": {
                ".claude/skills/sample/SKILL.md": "sha256:" + "4" * 64
            },
            "exec_status": "deployed",
            "exec_allowed_types": ["hooks"],
            "extensions": {"x-example-group": "sample"},
            "package_targets": ["claude"],
            "skill_paths": {"sample": ".apm/skills/sample"},
        }
        for field, value in metadata.items():
            with self.subTest(field=field):
                arranged = original | {"dependencies": [remote | {field: value}, local]}

                result = lock.plan(manifest, arranged, "survey")

                self.assertEqual(result, expected)

    def test_github_repo_identity_is_case_insensitive(self):
        manifest, original = fixture()
        remote, local = original["dependencies"]
        declaration, local_path = manifest["dependencies"]["apm"]
        arranged = original | {
            "dependencies": [
                remote
                | {"materialization_repo_url": "Example/Sample", "host_type": "github"},
                local,
            ]
        }
        expected = lock.plan(manifest, original, "survey")
        expected[1]["repo"] = "Example/Sample"
        candidate = {
            "dependencies": {
                "apm": [
                    declaration.replace("example/sample", "EXAMPLE/SAMPLE"),
                    local_path,
                ]
            }
        }

        result = lock.plan(candidate, arranged, "survey")

        self.assertEqual(result, expected)

    def test_github_materialization_spelling_cannot_change_repository(self):
        manifest, original = fixture()
        remote, local = original["dependencies"]
        arranged = original | {
            "dependencies": [
                remote | {"materialization_repo_url": "example/other"},
                local,
            ]
        }

        with self.assertRaisesRegex(ValueError, "Expected a GitHub source"):
            lock.plan(manifest, arranged, "survey")

    def test_targets_match_apm_writer_for_any_manifest_order(self):
        manifest, original = fixture()
        expected = lock.plan(manifest, original, "survey")
        targets = ["claude", "copilot", "cursor"]
        arranged = original | {"manifest_targets": targets}
        for order in itertools.permutations(targets):
            with self.subTest(order=order):
                candidate = manifest | {"targets": list(order)}

                result = lock.plan(candidate, arranged, "survey")

                self.assertEqual(result, expected)

    def test_target_spellings_match_apm_writer(self):
        manifest, original = fixture()
        expected = lock.plan(manifest, original, "survey")
        cases = [
            ({"target": "Claude,VSCODE"}, ["claude", "copilot"]),
            ({"target": ["agents", "X-EXAMPLE-CUSTOM"]}, ["copilot"]),
            ({"target": "all"}, []),
            ({"targets": ["x-example-custom", "claude"]}, ["claude"]),
        ]
        for fields, targets in cases:
            with self.subTest(fields=fields):
                arranged = original | {"manifest_targets": targets}

                result = lock.plan(manifest | fields, arranged, "survey")

                self.assertEqual(result, expected)

    def test_changed_manifest_targets_are_rejected(self):
        manifest, original = fixture()
        arranged = original | {"manifest_targets": ["claude"]}

        with self.assertRaisesRegex(ValueError, "targets differ"):
            lock.plan(manifest | {"target": "copilot"}, arranged, "survey")

    def test_empty_lock_does_not_require_a_framed_digest_version(self):
        manifest = {
            "dependencies": {"apm": [], "mcp": [], "lsp": []},
            "devDependencies": {"apm": []},
        }
        for version in ("1", "2", "3", "4"):
            with self.subTest(version=version):
                arranged = {
                    "lockfile_version": version,
                    "apm_version": "1.0.2",
                    "dependencies": [],
                }

                result = lock.plan(manifest, arranged, "survey")

                self.assertEqual(result, [])

    def test_populated_older_lock_is_rejected(self):
        manifest, original = fixture()
        for version in ("1", "2", "3"):
            with self.subTest(version=version):
                arranged = original | {"lockfile_version": version}

                with self.assertRaisesRegex(ValueError, "version 4 lock"):
                    lock.plan(manifest, arranged, "survey")

    def test_unsupported_row_semantics_remain_rejected(self):
        manifest, original = fixture()
        remote, local = original["dependencies"]
        for field, value in (
            ("depth", 2),
            ("skill_subset", ["sample"]),
            ("is_dev", True),
        ):
            with self.subTest(field=field):
                arranged = original | {"dependencies": [remote | {field: value}, local]}

                with self.assertRaisesRegex(ValueError, "Only direct APM lock rows"):
                    lock.plan(manifest, arranged, "survey")


class VerificationTest(unittest.TestCase):
    def test_changed_lock_digest_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            (root / "apm.yml").write_bytes(b"name: kiln\nversion: 0.1.0\n")
            expected = content_hash.compute_package_hash(root, framed=True)
            digit = "0" if expected[-1] != "0" else "1"
            changed = expected[:-1] + digit

            with self.assertRaisesRegex(
                ValueError, "APM package content hash mismatch"
            ):
                verify_inputs.verify_remote(root, changed)

    def test_package_root_pin_marker_is_rejected(self):
        for marker in (b"", b"unchecked bytes"):
            with (
                self.subTest(marker=marker),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = pathlib.Path(directory)
                (root / "apm.yml").write_bytes(b"name: kiln\nversion: 0.1.0\n")
                digest = content_hash.compute_package_hash(root, framed=True)
                (root / ".apm-pin").write_bytes(marker)

                with self.assertRaisesRegex(ValueError, r"unhashed.*\.apm-pin"):
                    verify_inputs.verify_remote(root, digest)

    def test_package_with_empty_dependency_lists_is_verified(self):
        sections = ("dependencies", "devDependencies")
        for section in sections:
            with (
                self.subTest(section=section),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = pathlib.Path(directory)
                (root / "apm.yml").write_bytes(
                    f"name: kiln\n{section}: {{apm: [], mcp: [], lsp: []}}\n".encode()
                )
                digest = content_hash.compute_package_hash(root, framed=True)

                result = verify_inputs.verify_remote(root, digest)

                self.assertIsNone(result)

    def test_package_with_nonempty_or_malformed_dependencies_is_rejected(self):
        cases = itertools.product(
            ("dependencies", "devDependencies"),
            (
                "{apm: [example/sample]}",
                "{mcp: [example/server]}",
                "{lsp: [example/server]}",
                "{apm: false}",
                "[]",
            ),
        )
        for section, entries in cases:
            with (
                self.subTest(section=section, entries=entries),
                tempfile.TemporaryDirectory() as directory,
            ):
                root = pathlib.Path(directory)
                (root / "apm.yml").write_bytes(
                    f"name: kiln\n{section}: {entries}\n".encode()
                )
                digest = content_hash.compute_package_hash(root, framed=True)

                with self.assertRaisesRegex(
                    ValueError, "packages with no dependencies"
                ):
                    verify_inputs.verify_remote(root, digest)


def main() -> None:
    unittest.main()


if __name__ == "__main__":
    main()
