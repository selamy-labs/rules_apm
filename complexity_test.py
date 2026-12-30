"""Verify that the repository's function limits reject oversized functions."""

import json
import pathlib
import subprocess
import sys
import unittest


class ComplexityTest(unittest.TestCase):
    def test_ruff_rejects_a_function_with_six_arguments(self):
        config = pathlib.Path(__file__).with_name("pyproject.toml")
        source = (
            "def collect(first, second, third, fourth, fifth, sixth):\n"
            "    return first, second, third, fourth, fifth, sixth\n"
        )

        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "ruff",
                "check",
                "--config",
                str(config),
                "--output-format",
                "json",
                "-",
            ],
            input=source,
            capture_output=True,
            text=True,
            check=False,
        )

        diagnostics = json.loads(result.stdout)
        self.assertEqual(
            (result.returncode, [d["code"] for d in diagnostics]), (1, ["PLR0913"])
        )


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
