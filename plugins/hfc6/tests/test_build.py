"""Check input pinning and non-overwriting build rules without any real install."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import build


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.plugin = self.base / "hfc-feishu"
        self.source = self.base / "feishu"
        self.source.mkdir()

    def test_version_string_alone_is_insufficient(self):
        (self.source / "plugin.yaml").write_text("name: feishu\nversion: 2.2.5\n")
        (self.source / "LICENSE").touch()
        with self.assertRaisesRegex(ValueError, "unmodified"):
            build.build(self.source, self.plugin)
        self.assertFalse(self.plugin.exists())

    def test_must_not_target_official_folder(self):
        with self.assertRaisesRegex(ValueError, "hfc-feishu"):
            build.build(self.source, self.source)
        self.assertEqual(list(self.source.iterdir()), [])

    def test_existing_directory_is_never_updated_in_place(self):
        self.plugin.mkdir()
        existing = self.plugin / "plugin.yaml"
        existing.write_text("mine")
        with patch.object(build, "upstream_files", return_value={"plugin.yaml": b"provides_tools: []"}):
            with self.assertRaises(FileExistsError):
                build.build(self.source, self.plugin)
        self.assertEqual(existing.read_text(), "mine")
