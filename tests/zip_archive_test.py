"""Verify deterministic .zip archives and parity with .tar.gz."""

from __future__ import annotations

import dataclasses
import hashlib
import io
import itertools
import pathlib
import stat
import sys
import tarfile
import tempfile
import unittest
import zipfile

from python.runfiles import runfiles

from apm.private import pack

FIXTURE_ZIP_SHA256 = "b3f98ad7cfe218995f7cb06ff1ed880562cd95c761cdab4b8d25ab5c0fbc27eb"


@dataclasses.dataclass(frozen=True)
class _ArchivePaths:
    tar_archive: str
    zip_archive: str
    zip_archive_repeat: str


def _make_source_tar_gz(
    destination: pathlib.Path, entries: list[tuple[str, bytes, int]]
) -> None:
    with tarfile.open(destination, "w:gz", format=tarfile.GNU_FORMAT) as archive:
        for name, data, mode in entries:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            info.mode = mode
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            archive.addfile(info, io.BytesIO(data))


class ZipArchiveTest(unittest.TestCase):
    def __init__(self, method_name: str, paths: _ArchivePaths) -> None:
        super().__init__(method_name)
        self.paths = paths

    def test_zip_matches_tar_gz_paths_contents_and_modes(self):
        env = runfiles.Create()
        tar_path = pathlib.Path(env.Rlocation(self.paths.tar_archive))
        zip_path = pathlib.Path(env.Rlocation(self.paths.zip_archive))

        with tarfile.open(tar_path, "r:gz") as tar_archive:
            tar_entries = [
                (
                    member.name,
                    tar_archive.extractfile(member).read(),
                    member.mode & 0o777,
                )
                for member in tar_archive.getmembers()
                if member.isfile()
            ]
        with zipfile.ZipFile(zip_path, "r") as zip_archive:
            zip_entries = [
                (
                    info.filename,
                    zip_archive.read(info),
                    stat.S_IMODE(info.external_attr >> 16),
                )
                for info in zip_archive.infolist()
            ]

        self.assertEqual(zip_entries, tar_entries)

    def test_zip_archives_match_canonical_digest(self):
        env = runfiles.Create()
        for location in (self.paths.zip_archive, self.paths.zip_archive_repeat):
            with self.subTest(archive=location):
                path = pathlib.Path(env.Rlocation(location))
                with zipfile.ZipFile(path, "r") as archive:
                    entries = archive.namelist()
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                print(f"{path.name} SHA-256 {digest}, entries {entries}", flush=True)

                self.assertEqual(
                    (entries, digest),
                    (sorted(entries, key=pathlib.PurePosixPath), FIXTURE_ZIP_SHA256),
                )

    def test_zip_preserves_executable_bits_and_deterministic_metadata(self):
        entries = [
            ("plugin-0.1.0/skills/Zebra/SKILL.md", b"zebra\n", 0o644),
            ("plugin-0.1.0/skills/Zebra/scripts/run.sh", b"#!/bin/sh\n", 0o755),
            ("plugin-0.1.0/skills/apple/SKILL.md", b"apple\n", 0o644),
        ]
        digests: set[str] = set()
        expected_modes = {
            "plugin-0.1.0/skills/Zebra/SKILL.md": (stat.S_IFREG | 0o644) << 16,
            "plugin-0.1.0/skills/Zebra/scripts/run.sh": (stat.S_IFREG | 0o755) << 16,
            "plugin-0.1.0/skills/apple/SKILL.md": (stat.S_IFREG | 0o644) << 16,
        }

        for ordered in itertools.permutations(entries):
            with self.subTest(order=[name for name, _, _ in ordered]):
                with tempfile.TemporaryDirectory() as temp_dir:
                    root = pathlib.Path(temp_dir)
                    source = root / "source.tar.gz"
                    out_zip = root / "out.zip"
                    _make_source_tar_gz(source, list(ordered))

                    pack.write_archive(
                        source, out_zip, root / "unpacked", archive_format="zip"
                    )
                    digests.add(hashlib.sha256(out_zip.read_bytes()).hexdigest())
                    with zipfile.ZipFile(out_zip, "r") as packed:
                        metadata = {
                            info.filename: (
                                info.compress_type,
                                info.create_system,
                                info.date_time,
                                info.external_attr,
                            )
                            for info in packed.infolist()
                        }

                self.assertEqual(
                    metadata,
                    {
                        name: (zipfile.ZIP_STORED, 3, (1980, 1, 1, 0, 0, 0), ext_attr)
                        for name, ext_attr in expected_modes.items()
                    },
                )

        self.assertEqual(len(digests), 1)

    def test_write_archive_rejects_unknown_format(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            source = root / "source.tar.gz"
            _make_source_tar_gz(
                source, [("plugin-0.1.0/skills/apple/SKILL.md", b"apple\n", 0o644)]
            )

            with self.assertRaisesRegex(ValueError, "Unsupported archive format"):
                pack.write_archive(
                    source, root / "out.rar", root / "unpacked", archive_format="rar"
                )


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    paths = _ArchivePaths(*argv)
    methods = unittest.defaultTestLoader.getTestCaseNames(ZipArchiveTest)
    suite = unittest.TestSuite(ZipArchiveTest(method, paths) for method in methods)
    return int(not unittest.TextTestRunner().run(suite).wasSuccessful())


if __name__ == "__main__":
    sys.exit(main())
