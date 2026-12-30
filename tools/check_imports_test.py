"""Tests for Python import and main guard checks."""

import contextlib
import io
import pathlib
import sys
import tempfile
import unittest

from tools import check_imports


class CheckImportsTest(unittest.TestCase):
    def test_rejects_pathlib_path_import(self):
        source = "from pathlib import Path\n"

        violations = check_imports.check_source(source, filename="example.py")

        self.assertEqual(
            violations,
            [
                check_imports.Violation(
                    path="example.py",
                    line=1,
                    message="import module 'pathlib' instead of 'Path' from 'pathlib'",
                )
            ],
        )

    def test_rejects_non_module_from_imports(self):
        cases = [
            ("stdlib_class", "from pathlib import Path\n", 1),
            ("stdlib_aliased_class", "from pathlib import Path as P\n", 1),
            ("stdlib_function", "from json import loads\n", 1),
            ("stdlib_shadowed_submodule", "from unittest import main\n", 1),
            ("stdlib_attribute", "from os import environ\n", 1),
            ("stdlib_subpackage_symbol", "from collections import defaultdict\n", 1),
            ("stdlib_nested_function", "from urllib.request import urlopen\n", 1),
            ("wildcard_import", "from pathlib import *\n", 1),
            ("exempt_wildcard_import", "from typing import *\n", 1),
            ("relative_import", "from . import pack\n", 1),
            ("parent_relative_import", "from ..apm import defs\n", 1),
            ("nested_in_function", "def f():\n    from pathlib import Path\n", 2),
            ("unknown_external_symbol", "from unknown_pkg import Thing\n", 1),
        ]

        for name, source, expected_line in cases:
            with self.subTest(case=name):
                violations = check_imports.check_source(source, filename="sample.py")

                self.assertEqual([v.line for v in violations], [expected_line])

    def test_allows_module_and_exempt_imports(self):
        cases = [
            ("plain_import", "import pathlib\n"),
            ("dotted_import", "import urllib.request\n"),
            ("aliased_import", "import pathlib as pl\n"),
            ("stdlib_submodule", "from urllib import request\n"),
            ("stdlib_submodule_alias", "from urllib import request as req\n"),
            ("stdlib_frozen_submodule", "from os import path\n"),
            ("stdlib_package_submodule", "from collections import abc\n"),
            ("future_import", "from __future__ import annotations\n"),
            ("typing_exemption", "from typing import Any\n"),
            ("collections_abc_exemption", "from collections.abc import Sequence\n"),
            ("typing_extensions_exemption", "from typing_extensions import Self\n"),
        ]

        for name, source in cases:
            with self.subTest(case=name):
                violations = check_imports.check_source(source, filename="sample.py")

                self.assertEqual(violations, [])

    def test_resolves_repo_local_modules_from_filesystem(self):
        cases = [
            ("local_module", "from samplepkg import mod\n", True),
            ("local_subpackage", "from samplepkg import sub\n", True),
            ("local_nested_module", "from samplepkg.sub import leaf\n", True),
            ("local_shadowed_submodule", "from samplepkg.sub import helper\n", False),
            ("local_function_from_module", "from samplepkg.mod import helper\n", False),
            ("local_missing_name", "from samplepkg import missing\n", False),
            ("local_non_python_dir", "from samplepkg import data\n", False),
        ]
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            (root / "samplepkg" / "sub").mkdir(parents=True)
            (root / "samplepkg" / "data").mkdir(parents=True)
            (root / "samplepkg" / "mod.py").write_text(
                "def helper(): pass\n", encoding="utf-8"
            )
            (root / "samplepkg" / "sub" / "leaf.py").write_text("", encoding="utf-8")
            (root / "samplepkg" / "sub" / "__init__.py").write_text(
                "def helper(): pass\n", encoding="utf-8"
            )
            (root / "samplepkg" / "sub" / "helper.py").write_text("", encoding="utf-8")
            (root / "samplepkg" / "data" / "note.txt").write_text(
                "x\n", encoding="utf-8"
            )

            for name, source, allowed in cases:
                with self.subTest(case=name):
                    violations = check_imports.check_source(
                        source, filename="sample.py", repo_root=root
                    )

                    self.assertEqual(violations == [], allowed)

    def test_external_module_allowlist(self):
        cases = [
            (
                "listed_module",
                "from python.runfiles import runfiles\n",
                ("python.runfiles.runfiles",),
                True,
            ),
            (
                "unlisted_class",
                "from python.runfiles import Runfiles\n",
                ("python.runfiles.runfiles",),
                False,
            ),
            ("empty_allowlist", "from python.runfiles import runfiles\n", (), False),
        ]

        for name, source, allowed_modules, expected_ok in cases:
            with self.subTest(case=name):
                violations = check_imports.check_source(
                    source,
                    filename="pack_test.py",
                    external_modules=allowed_modules,
                )

                self.assertEqual(violations == [], expected_ok)

    def test_main_guard_requires_one_call(self):
        guard = 'if __name__ == "__main__":\n'
        diagnostic = check_imports.Violation(
            path="script.py", line=1, message="the __main__ guard must contain one call"
        )
        for body, expected in (
            ("    main()\n", []),
            ("    sys.exit(main())\n", []),
            ("    args = parse_args()\n    main(args)\n", [diagnostic]),
        ):
            with self.subTest(body=body):
                violations = check_imports.check_source(
                    guard + body, filename="script.py"
                )

                self.assertEqual(violations, expected)

    def test_cli_fails_on_pathlib_path_import_and_passes_on_module_import(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            bad_file = root / "bad.py"
            good_file = root / "good.py"
            bad_file.write_text("from pathlib import Path\n", encoding="utf-8")
            good_file.write_text("import pathlib\n", encoding="utf-8")
            bad_stderr = io.StringIO()
            good_stderr = io.StringIO()

            with contextlib.redirect_stderr(bad_stderr):
                bad_exit = check_imports.main(["--repo-root", str(root), str(bad_file)])
            with contextlib.redirect_stderr(good_stderr):
                good_exit = check_imports.main(
                    ["--repo-root", str(root), str(good_file)]
                )

            self.assertEqual((bad_exit, good_exit), (1, 0))
            self.assertIn("Path", bad_stderr.getvalue())

    def test_cli_loads_external_modules_from_pyproject_and_skips_bazel_dirs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            (root / "pyproject.toml").write_text(
                '[tool.import-check]\nexternal-modules = ["python.runfiles.runfiles"]\n',
                encoding="utf-8",
            )
            (root / "ok.py").write_text(
                "from python.runfiles import runfiles\n", encoding="utf-8"
            )
            (root / "bazel-out").mkdir()
            (root / "bazel-out" / "ignored.py").write_text(
                "from pathlib import Path\n", encoding="utf-8"
            )

            exit_code = check_imports.main(["--repo-root", str(root)])

            self.assertEqual(exit_code, 0)

    def test_property_stdlib_and_exempt_import_invariants(self):
        stdlib_samples = sorted(
            name
            for name in sys.stdlib_module_names
            if not name.startswith("_") and name.isidentifier()
        )[:25]
        exempt_samples = sorted(check_imports.EXEMPT_MODULES)
        non_module_symbol = "DefinitelyNotASubmodule"

        for module in stdlib_samples:
            with self.subTest(kind="stdlib", module=module):
                import_violations = check_imports.check_source(f"import {module}\n")
                from_violations = check_imports.check_source(
                    f"from {module} import {non_module_symbol}\n"
                )

                self.assertEqual(import_violations, [])
                self.assertEqual([v.line for v in from_violations], [1])

        for module in exempt_samples:
            with self.subTest(kind="exempt", module=module):
                violations = check_imports.check_source(
                    f"from {module} import {non_module_symbol}\n"
                )

                self.assertEqual(violations, [])


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
