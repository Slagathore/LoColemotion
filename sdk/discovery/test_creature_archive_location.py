"""No files, junctions or drive mappings are created by these controls."""

from pathlib import PureWindowsPath as Win
import stat
import unittest
from unittest.mock import patch

import creature_archive_location as storage


class ArchiveLocation(unittest.TestCase):
    def setUp(self):
        self.alias = Win("C:/work/archive")
        self.target = Win("L:/store/archive")
        self.valid = dict(
            recorded=self.alias,
            logical=self.alias,
            target=self.target,
            resolved=self.target,
            direct=self.target,
            tag=stat.IO_REPARSE_TAG_MOUNT_POINT,
            attributes=stat.FILE_ATTRIBUTE_DIRECTORY,
            devices=(1, 2, 2),
        )

    def reject(self, **changes):
        with self.assertRaises(ValueError):
            storage.check_location(**(self.valid | changes))

    def test_physical_output(self):
        self.assertEqual(self.target, storage.check_location(**self.valid))

    def test_local_replacement(self):
        self.reject(tag=0, resolved=self.alias, devices=(1, 1, 2))

    def test_nested_redirection(self):
        self.reject(direct=Win("C:/moved/archive"))

    def test_linked_destination(self):
        self.reject(attributes=stat.FILE_ATTRIBUTE_DIRECTORY | stat.FILE_ATTRIBUTE_REPARSE_POINT)

    def test_changed_target(self):
        self.reject(resolved=Win("L:/store/other"))

    def test_unbound_source(self):
        self.reject(logical=Win("C:/other/archive"))

    def test_drive_alias_of_source_disk(self):
        self.reject(devices=(1, 1, 1))

    def test_crossed_device(self):
        self.reject(devices=(1, 3, 2))

    def test_replaced_receipt(self):
        with patch("creature_archive_location.RELOCATION") as receipt:
            receipt.read_bytes.return_value = b"{}"
            with self.assertRaises(ValueError):
                storage.archive_location(self.alias)

    def test_missing_volume(self):
        with patch("pathlib.Path.is_dir", return_value=False):
            with self.assertRaises(ValueError):
                storage.archive_location(storage.ROOT.parent / "SporeSpore_Evidence")
