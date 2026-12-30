"""Verify the packed parts inventory across bundle member orders."""

import json
import tempfile
import unittest
from itertools import permutations
from pathlib import Path

from apm.private.pack import write_directory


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

        for paths in permutations(files):
            with self.subTest(paths=paths), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                unpacked = root / "unpacked"
                inventory = root / "plugin.primitives.json"
                for path in paths:
                    member = unpacked / "plugin" / path
                    member.parent.mkdir(parents=True, exist_ok=True)
                    member.write_bytes(files[path])

                write_directory(root / "plugin", inventory, unpacked)

                self.assertEqual(
                    json.loads(inventory.read_text(encoding="utf-8")), expected
                )


if __name__ == "__main__":
    unittest.main()
