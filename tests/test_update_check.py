"""Update check: versions, GitHub's release JSON, the remembered answer, the setup download."""
import os
import tempfile
import unittest

import update_check as uc


def release(tag="v1.9.0", **extra):
    data = {"tag_name": tag, "body": "Fixes", "html_url": "https://github.com/x/y/releases/tag/" + tag,
            "assets": [{"name": "notes.txt", "browser_download_url": "https://x/notes.txt", "size": 3},
                       {"name": f"GloPaSaSe-Setup-{tag[1:]}.exe", "browser_download_url": "https://x/setup.exe",
                        "size": 10}]}
    data.update(extra)
    return data


class FakeResponse:
    def __init__(self, status=200, data=None, body=b""):
        self.status_code, self.data, self.body = status, data, body
        self.headers = {"Content-Length": str(len(body))}

    def json(self):
        return self.data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise OSError(self.status_code)

    def iter_content(self, size):
        for i in range(0, len(self.body), 4):
            yield self.body[i:i + 4]

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class VersionTest(unittest.TestCase):
    def test_parse_and_compare(self):
        self.assertEqual(uc.parse_version("v1.9.0"), (1, 9, 0))
        self.assertEqual(uc.parse_version("2.0"), (2, 0, 0))
        self.assertIsNone(uc.parse_version("latest"))
        self.assertTrue(uc.is_newer("v1.10.0", "1.9.3"))      # numbers, not text
        self.assertFalse(uc.is_newer("1.8.0", "1.8.0"))
        self.assertFalse(uc.is_newer("1.7.5", "1.8.0"))
        self.assertFalse(uc.is_newer("nonsense", "1.8.0"))


class ReleaseTest(unittest.TestCase):
    def test_release_info(self):
        info = uc.release_info(release())
        self.assertEqual((info["version"], info["setup"], info["setup_name"], info["size"]),
                         ("1.9.0", "https://x/setup.exe", "GloPaSaSe-Setup-1.9.0.exe", 10))
        self.assertIsNone(uc.release_info(release(prerelease=True)))
        self.assertIsNone(uc.release_info(release(draft=True)))
        self.assertIsNone(uc.release_info(release(tag="nightly")))
        self.assertIsNone(uc.release_info(release(assets=[]))["setup"])

    def test_latest_release(self):
        self.assertEqual(uc.latest_release(lambda *a, **k: FakeResponse(data=release()))["version"], "1.9.0")
        self.assertIsNone(uc.latest_release(lambda *a, **k: FakeResponse(404)))    # nothing published yet
        with self.assertRaises(OSError):
            uc.latest_release(lambda *a, **k: FakeResponse(500))


class StateTest(unittest.TestCase):
    def test_check_due_available_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "update_check.json")
            self.assertTrue(uc.due(uc.load_state(path)))
            state = uc.check(path, get=lambda *a, **k: FakeResponse(data=release()), now=1000)
            self.assertFalse(uc.due(uc.load_state(path), now=1000 + 3600))
            self.assertTrue(uc.due(uc.load_state(path), now=1000 + uc.CHECK_EVERY))
            self.assertEqual(uc.available(state, "1.8.0")["version"], "1.9.0")
            self.assertIsNone(uc.available(state, "1.9.0"))
            state["skipped"] = "1.9.0"
            self.assertIsNone(uc.available(state, "1.8.0"))


class DownloadTest(unittest.TestCase):
    def test_download(self):
        info = uc.release_info(release())
        with tempfile.TemporaryDirectory() as folder:
            seen = []
            path = uc.download_setup(info, lambda d, t: seen.append((d, t)), folder,
                                     get=lambda *a, **k: FakeResponse(body=b"0123456789"))
            self.assertEqual(open(path, "rb").read(), b"0123456789")
            self.assertEqual(seen[-1], (10, 10))
            with self.assertRaises(OSError):         # shorter than the release says
                uc.download_setup(info, None, folder, get=lambda *a, **k: FakeResponse(body=b"0123"))
            self.assertEqual(os.listdir(folder), ["GloPaSaSe-Setup-1.9.0.exe"])


if __name__ == "__main__":
    unittest.main()
