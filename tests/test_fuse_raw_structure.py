import sys
import types
import unittest
from unittest import mock

# Stub modules that need FUSE / network / env so the pure path logic can be tested.
_fuse = types.ModuleType("fuse")
_fuse.__version__ = "0"
_fuse.Stat = object
_fuse.Fuse = object
_fuse.Direntry = object
for name, attrs in {
    "fuse": _fuse,
    "library.app": types.SimpleNamespace(RAW_MODE=True),
    "library.filesystem": types.SimpleNamespace(MOUNT_PATH="/tmp"),
    "functions.torboxFunctions": types.SimpleNamespace(getDownloadLink=None, downloadFile=None),
    "functions.appFunctions": types.SimpleNamespace(getAllUserDownloads=None),
}.items():
    sys.modules.setdefault(name, attrs)

from functions import fuseFilesystemFunctions as ff  # noqa: E402


def build(paths):
    files = [{"path": p} for p in paths]
    with mock.patch.object(ff, "RAW_MODE", True):
        return ff.VirtualFileSystem(files)


class RawModeStructureTest(unittest.TestCase):
    def test_nested_folder_resolves_without_trailing_slash(self):
        vfs = build(["Movie.2020/Movie.2020.mkv"])
        self.assertTrue(vfs.is_dir("/Movie.2020"))
        self.assertEqual(vfs.list_dir("/"), ["Movie.2020"])

    def test_file_listed_in_its_folder(self):
        vfs = build(["Movie.2020/Movie.2020.mkv"])
        self.assertEqual(vfs.list_dir("/Movie.2020"), ["Movie.2020.mkv"])
        self.assertTrue(vfs.is_file("/Movie.2020/Movie.2020.mkv"))

    def test_deep_and_shared_folders(self):
        vfs = build(["S/Season 1/a.mkv", "S/Season 1/b.mkv", "S/Season 2/c.mkv"])
        self.assertEqual(vfs.list_dir("/S"), ["Season 1", "Season 2"])
        self.assertEqual(vfs.list_dir("/S/Season 1"), ["a.mkv", "b.mkv"])
        self.assertEqual(vfs.list_dir("/S/Season 2"), ["c.mkv"])

    def test_flat_file_listed_at_root(self):
        vfs = build(["flat.mkv"])
        self.assertEqual(vfs.list_dir("/"), ["flat.mkv"])


if __name__ == "__main__":
    unittest.main()
