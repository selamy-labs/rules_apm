"""Verify deterministic plugin archive digests across entry orders and Python runtimes."""

from __future__ import annotations

import ast
import hashlib
import io
import itertools
import json
import os
import pathlib
import stat
import sys
import tarfile
import tempfile
import unittest
import zlib

from apm.private import pack

CANONICAL_MIXED_CASE_SHA256 = (
    "572a53e3e0da5e5e415eb046d4acb68ecef5055c1090e10ffe69aaff9568ebc0"
)


def make_source_tar_gz(
    destination: pathlib.Path,
    entries: list[tuple[str, bytes]],
    mode: int = 0o644,
) -> None:
    with tarfile.open(destination, "w:gz", format=tarfile.GNU_FORMAT) as archive:
        for name, data in entries:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mode = mode
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            archive.addfile(info, io.BytesIO(data))


def make_typed_tar_gz(destination: pathlib.Path, name: str, member_type: bytes) -> None:
    with tarfile.open(destination, "w:gz", format=tarfile.GNU_FORMAT) as archive:
        info = tarfile.TarInfo(name=name)
        info.type = member_type
        if member_type in (tarfile.SYMTYPE, tarfile.LNKTYPE):
            info.linkname = "plugin-0.1.0/plugin.json"
        archive.addfile(info)


def _read_stored_block(raw: bytes, pos: int) -> tuple[bool, bytes, int]:
    header_byte = raw[pos]
    if header_byte not in (0, 1):
        raise AssertionError(
            f"Expected RFC 1951 stored DEFLATE block (0 or 1), got {header_byte:#x}"
        )
    length = int.from_bytes(raw[pos + 1 : pos + 3], "little")
    nlen = int.from_bytes(raw[pos + 3 : pos + 5], "little")
    if (length ^ nlen) != 0xFFFF:
        raise AssertionError("Corrupt stored DEFLATE block length complement")
    start = pos + 5
    return header_byte == 1, raw[start : start + length], start + length


def assert_stored_gzip_stream(raw: bytes) -> bytes:
    """Validate RFC 1952 header and RFC 1951 stored-block framing, returning payload."""
    if raw[:10] != b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\xff":
        raise AssertionError(f"Non-canonical gzip header: {raw[:10]!r}")
    pos = 10
    end = len(raw) - 8
    chunks: list[bytes] = []
    final = False
    while not final:
        final, chunk, pos = _read_stored_block(raw, pos)
        chunks.append(chunk)
    if pos != end:
        raise AssertionError(
            f"Unexpected trailing bytes before trailer: {pos} != {end}"
        )
    payload = b"".join(chunks)
    crc = int.from_bytes(raw[end : end + 4], "little")
    size = int.from_bytes(raw[end + 4 :], "little")
    if crc != (zlib.crc32(payload) & 0xFFFFFFFF) or size != (len(payload) & 0xFFFFFFFF):
        raise AssertionError("Gzip trailer CRC32 or ISIZE mismatch")
    return payload


class ArchiveDigestTest(unittest.TestCase):
    def test_mixed_case_entry_permutations_produce_one_stored_gzip_digest(self):
        files = [
            ("plugin-0.1.0/skills/Zebra/SKILL.md", b"zebra\n"),
            ("plugin-0.1.0/skills/apple/SKILL.md", b"apple\n"),
            ("plugin-0.1.0/skills/sort-samples/SKILL.md", b"sort\n"),
        ]
        expected_names = sorted((name for name, _ in files), key=pathlib.PurePosixPath)
        digests: set[str] = set()

        for ordered in itertools.permutations(files):
            with self.subTest(order=[name for name, _ in ordered]):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = pathlib.Path(temp_dir)
                    source = root / "source.tar.gz"
                    archive = root / "out.tar.gz"
                    make_source_tar_gz(source, list(ordered))

                    pack.write_archive(source, archive, root / "unpacked")
                    raw = archive.read_bytes()
                    assert_stored_gzip_stream(raw)

                    with tarfile.open(archive, "r:gz") as packed:
                        self.assertEqual(packed.getnames(), expected_names)
                    digests.add(hashlib.sha256(raw).hexdigest())

        self.assertEqual(digests, {CANONICAL_MIXED_CASE_SHA256})

    def test_stored_gzip_round_trips_across_block_boundaries(self):
        sizes = (0, 1, 65534, 65535, 65536, 131070, 131071)
        for size in sizes:
            with self.subTest(size=size), tempfile.TemporaryDirectory() as temp_dir:
                root = pathlib.Path(temp_dir)
                source = root / "plain.tar"
                archive = root / "out.tar.gz"
                payload = bytes(index % 251 for index in range(size))
                source.write_bytes(payload)

                pack.write_stored_gzip(source, archive)
                raw = archive.read_bytes()

                self.assertEqual(assert_stored_gzip_stream(raw), payload)
                self.assertEqual(zlib.decompress(raw, 16 + zlib.MAX_WBITS), payload)

    def test_pack_source_parses_under_python_3_9_grammar(self):
        source_path = pathlib.Path(pack.__file__)
        source = source_path.read_text(encoding="utf-8")

        tree = ast.parse(source, filename=str(source_path), feature_version=(3, 9))
        call_names = {
            node.func.attr
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        }

        self.assertNotIn("extractall", call_names)

    def test_write_archive_rejects_unsafe_member_paths(self):
        unsafe_paths = (
            "../escape.txt",
            "/abs/path.txt",
            "plugin-0.1.0/../../escape.txt",
            "C:drive/file.txt",
            "plugin-0.1.0\\evil.txt",
        )
        for unsafe_path in unsafe_paths:
            with self.subTest(path=unsafe_path):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = pathlib.Path(temp_dir)
                    source = root / "source.tar.gz"
                    make_source_tar_gz(source, [(unsafe_path, b"payload\n")])

                    with self.assertRaises(ValueError):
                        pack.write_archive(
                            source, root / "out.tar.gz", root / "unpacked"
                        )

    def test_write_archive_rejects_non_regular_members(self):
        for member_type in (tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.DIRTYPE):
            with self.subTest(member_type=member_type):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = pathlib.Path(temp_dir)
                    source = root / "source.tar.gz"
                    make_typed_tar_gz(source, "plugin-0.1.0/entry", member_type)

                    with self.assertRaises(ValueError):
                        pack.write_archive(
                            source, root / "out.tar.gz", root / "unpacked"
                        )

    def test_write_archive_normalizes_extracted_file_modes_on_posix(self):
        if os.name == "nt":
            self.skipTest("POSIX file mode bits are not preserved on Windows")
        cases = (
            (0o644, 0o644),
            (0o755, 0o755),
            (0o777, 0o755),
            (0o4755, 0o755),
            (0o444, 0o644),
        )
        member_name = "plugin-0.1.0/skills/alpha/SKILL.md"
        for input_mode, expected_mode in cases:
            with self.subTest(input_mode=oct(input_mode)):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = pathlib.Path(temp_dir)
                    source = root / "source.tar.gz"
                    unpacked = root / "unpacked"
                    make_source_tar_gz(
                        source, [(member_name, b"alpha\n")], mode=input_mode
                    )

                    pack.write_archive(source, root / "out.tar.gz", unpacked)

                    actual_mode = stat.S_IMODE((unpacked / member_name).stat().st_mode)
                    self.assertEqual(actual_mode, expected_mode)

    def test_write_directory_writes_lf_inventory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            bundle = root / "unpacked" / "plugin-0.1.0"
            (bundle / "skills" / "alpha").mkdir(parents=True)
            (bundle / "skills" / "alpha" / "SKILL.md").write_bytes(b"alpha\n")
            (bundle / "mcp.json").write_bytes(b"{}\n")
            inventory = root / "plugin.primitives.json"

            pack.write_directory(root / "plugin.plugin", inventory, root / "unpacked")
            raw = inventory.read_bytes()

            self.assertEqual(
                (raw.endswith(b"\n"), b"\r\n" in raw, json.loads(raw.decode("utf-8"))),
                (
                    True,
                    False,
                    {
                        "schema_version": 1,
                        "parts": [
                            {"kind": "mcp", "path": "mcp.json"},
                            {"kind": "skill", "path": "skills/alpha/SKILL.md"},
                        ],
                    },
                ),
            )


def main() -> int:
    return int(not unittest.main(exit=False).result.wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
