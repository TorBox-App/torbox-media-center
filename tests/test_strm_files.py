import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("TORBOX_API_KEY", "test")

from functions import stremFilesystemFunctions as strm  # noqa: E402

OLD_TIME = 1_000_000_000


def makeDownload(name: str, link: str):
    return {
        "path": f"{name}/{name}.mkv",
        "metadata_rootfoldername": name,
        "metadata_mediatype": "movie",
        "metadata_filename": f"{name}.mkv",
        "download_link": link,
    }


class TestRunStrm(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for name, value in (("MOUNT_PATH", folder.name), ("RAW_MODE", False)):
            patcher = mock.patch.object(strm, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.path = os.path.join(folder.name, "movies", "Example", "Example.mkv.strm")

    def run_strm(self, *downloads):
        with mock.patch.object(strm, "getAllUserDownloads", return_value=list(downloads)):
            strm.runStrm()

    def read(self):
        with open(self.path) as file:
            return file.read()

    def test_unchanged_file_is_not_rewritten(self):
        self.run_strm(makeDownload("Example", "https://example.com/1"))
        self.assertEqual(self.read(), "https://example.com/1")
        os.utime(self.path, (OLD_TIME, OLD_TIME))

        self.run_strm(makeDownload("Example", "https://example.com/1"))
        self.assertEqual(os.path.getmtime(self.path), OLD_TIME)

    def test_changed_file_is_updated(self):
        self.run_strm(makeDownload("Example", "https://example.com/1"))
        self.run_strm(makeDownload("Example", "https://example.com/2"))
        self.assertEqual(self.read(), "https://example.com/2")

    def test_missing_file_is_created_again(self):
        self.run_strm(makeDownload("Example", "https://example.com/1"))
        os.remove(self.path)
        self.run_strm(makeDownload("Example", "https://example.com/1"))
        self.assertEqual(self.read(), "https://example.com/1")

    def test_stale_file_is_removed(self):
        self.run_strm(makeDownload("Example", "https://example.com/1"))
        self.run_strm()
        self.assertFalse(os.path.exists(self.path))


if __name__ == "__main__":
    unittest.main()
