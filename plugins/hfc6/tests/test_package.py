"""Release checks run on the exact staged bytes, in addition to the source tests."""
import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

import build
import package


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.output = Path(self.enterContext(TemporaryDirectory())) / "dist"
        self.tag = "v" + build.VERSION
        self.archive = self.output / f"hfc-feishu-{self.tag}.zip"
        self.checksum = self.archive.with_suffix(".zip.sha256")
        self.enterContext(patch.object(build, "upstream_files", side_effect=lambda path: {
            "plugin.yaml": b"provides_tools: []\nprovides_hooks: []",
            "LICENSE": b"upstream",
        }))

    def run_package(self, action="build"):
        package.release(action, self.tag, self.output.parent, self.output)

    def test_only_pinned_runtime_and_licenses_ship(self):
        self.run_package()
        self.run_package("validate")
        data = self.archive.read_bytes()
        self.assertEqual(self.checksum.read_text(), f"{hashlib.sha256(data).hexdigest()}  {self.archive.name}\n")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertTrue(all(name.startswith("hfc-feishu/") for name in z.namelist()))
            self.assertEqual(z.read("hfc-feishu/upstream/LICENSE"), b"upstream")
            self.assertEqual(z.read("hfc-feishu/LICENSE"), (build.ROOT / "LICENSE").read_bytes())
            self.assertTrue(all("/lab/" not in name and "/tests/" not in name for name in z.namelist()))
            manifest = z.read("hfc-feishu/plugin.yaml").decode()
            self.assertIn(f"version: {build.VERSION}\n", manifest)
            self.assertNotIn("experimental", manifest.lower())
            self.assertNotIn("requires_hermes:", manifest)

    def test_modified_archive_with_matching_checksum_fails(self):
        self.run_package()
        data = self.archive.read_bytes() + b"modified"
        self.archive.write_bytes(data)
        self.checksum.write_text(f"{hashlib.sha256(data).hexdigest()}  {self.archive.name}\n")
        with self.assertRaises(ValueError):
            self.run_package("validate")

    def test_conflicting_tag_never_writes(self):
        with self.assertRaises(ValueError):
            package.release("build", "v0.0.1", self.output.parent, self.output)
        self.assertFalse(self.output.exists())

    def test_unknown_files_and_overwrites_rejected(self):
        self.run_package()
        (self.output / ".extra").touch()
        with self.assertRaises(ValueError):
            self.run_package("validate")
        with self.assertRaises(FileExistsError):
            self.run_package()

    def test_symlinked_checksum_rejected(self):
        self.run_package()
        target = self.checksum.rename(self.output.parent / "extra")
        self.checksum.symlink_to(target)
        with self.assertRaises(ValueError):
            self.run_package("validate")
