"""Check the inventory exposed by a lockfile dependency hub."""

import argparse
import pathlib
import sys
import unittest


class LockTest(unittest.TestCase):
    def test_hub_has_both_locked_packages(self):
        inputs = [pathlib.PurePosixPath(path) for path in self.input_paths]

        inventory = {"/".join(path.parts[-2:]) for path in inputs}

        self.assertEqual(
            inventory, {"payload/SKILL.md", "kiln-label/SKILL.md", "local_0/apm.yml"}
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+")
    LockTest.input_paths = parser.parse_args().paths
    unittest.main(argv=sys.argv[:1])


if __name__ == "__main__":
    main()
