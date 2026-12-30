"""Verify the packed parts inventory across bundle member orders."""

import itertools
import json
import pathlib
import sys
import tempfile
import unittest

from apm.private import pack


class PackInventoryTest(unittest.TestCase):
    def test_inventory_orders_parts_by_case_sensitive_path(self):
        files = {
            "mcp.json": b"{}",
            "skills/Zebra/SKILL.md": b"Zebra",
            "skills/ant/SKILL.md": b"Ant",
        }
        expected = {
            "schema_version": 1,
            "parts": [
                {"kind": "mcp", "path": "mcp.json"},
                {"kind": "skill", "path": "skills/Zebra/SKILL.md"},
                {"kind": "skill", "path": "skills/ant/SKILL.md"},
            ],
        }

        for paths in itertools.permutations(files):
            with self.subTest(paths=paths), tempfile.TemporaryDirectory() as temp_dir:
                root = pathlib.Path(temp_dir)
                unpacked = root / "unpacked"
                inventory = root / "plugin.primitives.json"
                for path in paths:
                    member = unpacked / "plugin" / path
                    member.parent.mkdir(parents=True, exist_ok=True)
                    member.write_bytes(files[path])

                pack.write_directory(root / "plugin", inventory, unpacked)

                self.assertEqual(
                    json.loads(inventory.read_text(encoding="utf-8")), expected
                )


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
