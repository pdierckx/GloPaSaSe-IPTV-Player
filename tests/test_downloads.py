"""downloads.py: file names, and downloading/resuming against a small local HTTP server."""
import os
import shutil
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import downloads
from downloads import DownloadManager, relative_path, safe_name, stream_url

DATA = bytes(range(256)) * 4096          # 1 MB


class Handler(BaseHTTPRequestHandler):
    calls = []
    cut_after = None                     # end the first response after this many bytes

    def do_GET(self):
        Handler.calls.append((self.path, self.headers.get("Range")))
        if not self.path.startswith("/movie/u/p/7."):
            self.send_error(404)
            return
        start = 0
        rng = self.headers.get("Range")
        if rng:
            start = int(rng.split("=")[1].split("-")[0])
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{len(DATA) - 1}/{len(DATA)}")
        else:
            self.send_response(200)
        self.send_header("Content-Length", str(len(DATA) - start))
        self.end_headers()
        body = DATA[start:]
        if Handler.cut_after is not None:
            body, Handler.cut_after = body[:Handler.cut_after], None
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *args):
        pass


class NamesTest(unittest.TestCase):
    def test_safe_name(self):
        self.assertEqual(safe_name('What? A "film": part 1/2.'), "What A film part 1 2")
        self.assertEqual(safe_name("CON"), "_CON")
        self.assertEqual(safe_name("  ...  "), "Untitled")
        self.assertEqual(len(safe_name("x" * 300)), 120)

    def test_paths(self):
        movie = {"name": "EN - The King's Speech (2010)", "url": "http://h/movie/u/p/123.mkv"}
        self.assertEqual(relative_path(movie), os.path.join("Downloads", "Movies", "The King's Speech (2010).mkv"))
        episode = {"name": "EN - The Handmaid's Tale S01 E03 Late", "url": "http://h/series/u/p/9.mp4"}
        self.assertEqual(relative_path(episode),
                         os.path.join("Downloads", "Series", "The Handmaid's Tale", "S01E03 Late.mp4"))

    def test_stream_url(self):
        self.assertEqual(stream_url("series/9", "mkv", ("http://h:80", "u", "p")), "http://h:80/series/u/p/9.mkv")


class DownloadTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.old = os.getcwd()
        os.chdir(self.folder)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.host = f"http://127.0.0.1:{self.server.server_address[1]}"
        Handler.calls = []
        self.delays, downloads.RETRY_DELAYS = downloads.RETRY_DELAYS, (0.1,)
        self.movie = {"name": "EN - Test Movie (2020)", "url": f"{self.host}/movie/u/p/7.mkv"}

    def tearDown(self):
        downloads.RETRY_DELAYS = self.delays
        self.server.shutdown()
        self.server.server_close()
        os.chdir(self.old)
        shutil.rmtree(self.folder, ignore_errors=True)

    def manager(self, limit=2):
        m = DownloadManager(login=lambda: (self.host, "u", "p"), connection_limit=lambda: limit)
        m.notified = []
        m.notify = lambda title, text: m.notified.append(title)
        return m

    def wait_for(self, condition, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            if condition():
                return True
            time.sleep(0.05)
        return False

    def test_download_and_play_locally(self):
        m = self.manager()
        m.start()
        m.add(self.movie)
        self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE))
        m.stop()
        path = m.local_path(self.movie)
        with open(path, "rb") as f:
            self.assertEqual(f.read(), DATA)
        self.assertFalse(os.path.exists(path + ".part"))
        # the list survives a restart, without the URL (it holds the login)
        again = self.manager()
        self.assertEqual(again.local_path(self.movie), path)
        with open(downloads.STATE_FILE, encoding="utf-8") as f:
            self.assertNotIn("/u/p/", f.read())

    def test_resume_after_a_dropped_connection(self):
        Handler.cut_after = 300_000
        m = self.manager()
        m.start()
        m.add(self.movie)
        self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE, 20))
        m.stop()
        with open(m.local_path(self.movie), "rb") as f:
            self.assertEqual(f.read(), DATA)
        start = int(Handler.calls[-1][1].split("=")[1].rstrip("-"))     # whole chunks only
        self.assertTrue(0 < start <= 300_000, Handler.calls)

    def test_resume_a_part_file_after_restart(self):
        m = self.manager()
        os.makedirs(os.path.dirname(relative_path(self.movie)))
        job = m.add(self.movie)
        with open(job["path"] + ".part", "wb") as f:
            f.write(DATA[:500_000])
        m.start()
        self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE))
        m.stop()
        self.assertEqual(Handler.calls, [("/movie/u/p/7.mkv", "bytes=500000-")])
        with open(m.local_path(self.movie), "rb") as f:
            self.assertEqual(f.read(), DATA)

    def test_waits_while_watching_with_one_connection(self):
        m = self.manager(limit=1)
        m.streaming = True
        m.start()
        m.add(self.movie)
        time.sleep(1)
        self.assertEqual(Handler.calls, [])
        self.assertTrue(m.held)
        m.streaming = False
        self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE))
        m.stop()

    def test_does_not_wait_with_two_connections(self):
        m = self.manager(limit=2)
        m.streaming = True
        m.start()
        m.add(self.movie)
        self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE))
        m.stop()

    def test_only_at_night(self):
        from datetime import datetime
        self.assertTrue(downloads.in_night(datetime(2026, 12, 11, 1, 0)))
        self.assertTrue(downloads.in_night(datetime(2026, 12, 11, 6, 59)))
        self.assertFalse(downloads.in_night(datetime(2026, 12, 11, 7, 0)))
        self.assertFalse(downloads.in_night(datetime(2026, 12, 11, 23, 0)))
        m = self.manager(limit=2)
        m.night_only = True
        real = downloads.in_night
        downloads.in_night = lambda now=None: False          # daytime: waits
        try:
            m.start()
            m.add(self.movie)
            time.sleep(1)
            self.assertEqual(Handler.calls, [])
            self.assertEqual((m.held, m.held_reason), (True, "night"))
            downloads.in_night = lambda now=None: True       # night: goes
            self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE))
        finally:
            downloads.in_night = real
            m.stop()

    def test_delete_a_finished_download(self):
        m = self.manager()
        m.start()
        m.add(self.movie)
        self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE))
        m.stop()
        path = m.get(self.movie)["path"]
        import recordings_view
        real, moved = recordings_view.move_to_recycle_bin, []
        recordings_view.move_to_recycle_bin = lambda p: (moved.append(p), os.remove(p))
        try:
            self.assertTrue(m.delete("movie/7"))
        finally:
            recordings_view.move_to_recycle_bin = real
        self.assertEqual(moved, [path])
        self.assertIsNone(m.get(self.movie))
        self.assertFalse(m.delete("movie/7"))

    def test_pause_and_cancel(self):
        m = self.manager()
        m.add(self.movie)
        m.pause("movie/7")
        m.start()
        time.sleep(0.6)
        self.assertEqual(Handler.calls, [])
        m.remove("movie/7")
        self.assertIsNone(m.get(self.movie))
        m.stop()

    def test_never_overwrites(self):
        m = self.manager()
        path = relative_path(self.movie)
        os.makedirs(os.path.dirname(path))
        with open(path, "wb") as f:
            f.write(b"other")
        m.start()
        m.add(self.movie)
        self.assertTrue(self.wait_for(lambda: m.get(self.movie)["status"] == downloads.DONE))
        m.stop()
        self.assertTrue(m.local_path(self.movie).endswith("Test Movie (2020) (2).mkv"))
        with open(path, "rb") as f:
            self.assertEqual(f.read(), b"other")


if __name__ == "__main__":
    unittest.main()
