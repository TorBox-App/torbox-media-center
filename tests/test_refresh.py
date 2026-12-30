import glob
import os
import tempfile
import unittest
from unittest import mock

import httpx

os.environ.setdefault("TORBOX_API_KEY", "test")

from functions import appFunctions, databaseFunctions, torboxFunctions  # noqa: E402
from functions import stremFilesystemFunctions as strm  # noqa: E402


def makeItem(id: int, name: str):
    file = {"id": 1, "short_name": f"{name}.mkv", "name": f"{name}/{name}.mkv", "size": 1, "mimetype": "video/x-matroska"}
    return {"id": id, "name": name, "hash": f"hash{id}", "cached": True, "files": [file]}


class TestRefresh(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        # the databases are created in the working directory
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.addCleanup(databaseFunctions.closeAllDatabases)
        self.mount = os.path.join(folder.name, "mount")
        # one answer per page: a list of items or an http status code
        self.torrents = []
        client = httpx.Client(base_url="https://torbox.invalid", transport=httpx.MockTransport(self.answer))
        self.addCleanup(client.close)
        for target, name, value in (
            (strm, "MOUNT_PATH", self.mount),
            (strm, "RAW_MODE", False),
            (torboxFunctions, "SCAN_METADATA", False),
            (torboxFunctions, "api_http_client", client),
        ):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def answer(self, request: httpx.Request):
        page = []
        if request.url.path == "/torrents/mylist":
            index = int(request.url.params["offset"]) // 1000
            page = self.torrents[index] if index < len(self.torrents) else []
        if isinstance(page, int):
            return httpx.Response(page)
        return httpx.Response(200, json={"success": True, "data": page})

    def refresh(self, *pages):
        self.torrents = pages
        appFunctions.getAllUserDownloadsFresh()
        return self.links()

    def links(self):
        strm.runStrm()
        files = glob.glob(os.path.join(self.mount, "**", "*.strm"), recursive=True)
        return sorted(os.path.basename(file).removesuffix(".mkv.strm") for file in files)

    def test_links_stay_after_an_error(self):
        self.assertEqual(self.refresh([makeItem(1, "One")]), ["One"])
        self.assertEqual(self.refresh(500), ["One"])
        self.assertEqual(self.refresh([makeItem(1, "One")]), ["One"])

    def test_links_stay_after_an_error_on_a_later_page(self):
        self.assertEqual(self.refresh([makeItem(1, "One"), makeItem(2, "Two")]), ["One", "Two"])
        full_page = [makeItem(1, "One")] + [{"id": id, "cached": False} for id in range(2, 1001)]
        self.assertEqual(self.refresh(full_page, 500), ["One", "Two"])

    def test_removed_download_disappears(self):
        self.assertEqual(self.refresh([makeItem(1, "One"), makeItem(2, "Two")]), ["One", "Two"])
        self.assertEqual(self.refresh([makeItem(2, "Two")]), ["Two"])

    def test_empty_answer_removes_all_links(self):
        self.assertEqual(self.refresh([makeItem(1, "One")]), ["One"])
        self.assertEqual(self.refresh([]), [])

    def test_links_stay_while_a_refresh_is_running(self):
        items = [makeItem(1, "One"), makeItem(2, "Two")]
        self.assertEqual(self.refresh(items), ["One", "Two"])
        seen = []
        search = torboxFunctions.searchMetadata

        def searchDuringRefresh(*args):
            seen.append(len(appFunctions.getAllUserDownloads()))
            return search(*args)

        with mock.patch.object(torboxFunctions, "searchMetadata", searchDuringRefresh):
            self.refresh(items)
        self.assertEqual(seen, [2, 2])


if __name__ == "__main__":
    unittest.main()
