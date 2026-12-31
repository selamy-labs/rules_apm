"""Verify that the CI workflow triggers on pull request base retargets."""

import pathlib
import sys
import unittest

import ruamel.yaml

EXPECTED_PULL_REQUEST_TYPES = {"opened", "reopened", "synchronize", "edited"}
EXPECTED_PLATFORMS = [
    "ubuntu-24.04",
    "ubuntu-24.04-arm",
    "macos-15",
    "macos-15-intel",
    "windows-2025",
]


def load_ci_workflow(path: pathlib.Path) -> dict:
    reader = ruamel.yaml.YAML(typ="safe", pure=True)
    return reader.load(path)


class CiWorkflowTriggerTest(unittest.TestCase):
    workflow_path: pathlib.Path

    def test_pull_request_trigger_includes_base_retarget_edits(self):
        workflow = load_ci_workflow(self.workflow_path)
        trigger = workflow["on"]["pull_request"]

        actual_types = set(trigger["types"]) if isinstance(trigger, dict) else set()

        self.assertTrue(
            EXPECTED_PULL_REQUEST_TYPES.issubset(actual_types),
            f"pull_request types {sorted(actual_types)} must include "
            f"{sorted(EXPECTED_PULL_REQUEST_TYPES)}",
        )

    def test_test_job_keeps_five_platform_matrix_without_edit_skip(self):
        workflow = load_ci_workflow(self.workflow_path)
        job = workflow["jobs"]["test"]

        self.assertEqual(
            (job.get("if"), job["strategy"]["matrix"]["os"]),
            (None, EXPECTED_PLATFORMS),
        )


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    (location,) = argv
    CiWorkflowTriggerTest.workflow_path = pathlib.Path(location)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(CiWorkflowTriggerTest)
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
