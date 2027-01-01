"""Verify Bazel Central Registry templates track Bazel 9.x and stay well-formed."""

import itertools
import json
import pathlib
import re
import sys
import unittest

import ruamel.yaml

EXPECTED_PLATFORMS = [
    "ubuntu2404",
    "ubuntu2404_arm64",
    "macos_arm64",
    "macos",
    "windows",
]
EXPECTED_BAZEL_LINE = "9.x"
FLOATING_MAJOR_RE = re.compile(r"^[1-9][0-9]*\.x$")


def is_floating_bazel_major(version: object) -> bool:
    """Return True when version names a floating Bazel major line like '9.x'."""
    return isinstance(version, str) and bool(FLOATING_MAJOR_RE.fullmatch(version))


def load_yaml(path: pathlib.Path) -> dict:
    reader = ruamel.yaml.YAML(typ="safe", pure=True)
    return reader.load(path)


class BcrTemplatesTest(unittest.TestCase):
    presubmit_path: pathlib.Path
    metadata_path: pathlib.Path
    source_path: pathlib.Path

    def test_presubmit_tracks_floating_bazel_9x_line(self):
        presubmit = load_yaml(self.presubmit_path)
        entries = (
            ("verify_module", [presubmit["tasks"]["verify_module"]["bazel"]]),
            ("bcr_test_module", presubmit["bcr_test_module"]["matrix"]["bazel"]),
        )

        for section, versions in entries:
            with self.subTest(section=section):
                result = (versions, all(is_floating_bazel_major(v) for v in versions))
                self.assertEqual(result, ([EXPECTED_BAZEL_LINE], True))

    def test_presubmit_covers_supported_platforms_for_hello_module(self):
        presubmit = load_yaml(self.presubmit_path)
        test_module = presubmit["bcr_test_module"]

        actual = (test_module["module_path"], test_module["matrix"]["platform"])

        self.assertEqual(actual, ("examples/hello", EXPECTED_PLATFORMS))

    def test_presubmit_builds_public_toolchain_and_hello_plugin(self):
        presubmit = load_yaml(self.presubmit_path)
        checks = (
            (
                "verify_module",
                presubmit["tasks"]["verify_module"]["build_targets"],
                ["@rules_apm//apm:toolchain_type"],
            ),
            (
                "pack_hello",
                presubmit["bcr_test_module"]["tasks"]["pack_hello"]["build_targets"],
                ["//:plugin"],
            ),
        )

        for task_name, actual, expected in checks:
            with self.subTest(task=task_name):
                self.assertEqual(actual, expected)

    def test_metadata_template_declares_public_maintainer_without_email(self):
        metadata = json.loads(self.metadata_path.read_text(encoding="utf-8"))
        maintainers = metadata["maintainers"]

        checked = [
            (
                "email" not in entry,
                isinstance(entry.get("github_user_id"), int)
                and entry["github_user_id"] > 0,
                bool(str(entry.get("name", "")).strip()),
                bool(str(entry.get("github", "")).strip()),
            )
            for entry in maintainers
        ]

        self.assertEqual(checked, [(True, True, True, True)] * max(1, len(maintainers)))

    def test_source_template_uses_release_archive_placeholders(self):
        source = json.loads(self.source_path.read_text(encoding="utf-8"))
        expected = {
            "url": (
                "https://github.com/{OWNER}/{REPO}/releases/download/"
                "{TAG}/{REPO}-{VERSION}.tar.gz"
            ),
            "strip_prefix": "{REPO}-{VERSION}",
            "integrity": "",
        }

        self.assertEqual(source, expected)

    def test_floating_major_rule_distinguishes_major_x_from_pinned_versions(self):
        cases = [(f"{major}.x", True) for major in (7, 8, 9, 10)] + [
            (f"{major}.{minor}.{patch}", False)
            for major, minor, patch in itertools.product((8, 9), (0, 3), (0, 3))
        ]
        cases.extend([("0.x", False), ("9.3.x", False), ("", False), (9, False)])

        for candidate, expected in cases:
            with self.subTest(version=candidate):
                self.assertEqual(is_floating_bazel_major(candidate), expected)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    presubmit, metadata, source = map(pathlib.Path, argv)
    BcrTemplatesTest.presubmit_path = presubmit
    BcrTemplatesTest.metadata_path = metadata
    BcrTemplatesTest.source_path = source
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(BcrTemplatesTest)
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
