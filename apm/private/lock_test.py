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


def main() -> None:
    unittest.main()


if __name__ == "__main__":
    main()
