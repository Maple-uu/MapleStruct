"""Black-box WSGI and persistence checks for the synthetic order desk."""
import io
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode
from app import application


class Orders(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "orders.sqlite"
        self.app = application(self.db)
        self.cookie = ""

    def request(self, path, method="GET", **fields):
        raw = urlencode(fields).encode()
        url, _, query = path.partition("?")
        env = dict(PATH_INFO=url, REQUEST_METHOD=method, HTTP_COOKIE=self.cookie,
                   CONTENT_LENGTH=str(len(raw)), QUERY_STRING=query)
        env["wsgi.input"] = io.BytesIO(raw)
        result = []
        body = b"".join(self.app(env, lambda status, headers: result.extend([int(status[:3]), dict(headers)]))).decode()
        status, headers = result
        if "Set-Cookie" in headers:
            self.cookie = headers["Set-Cookie"].split(";")[0]
        return status, body

    def login(self, who):
        self.assertEqual(self.request("/login", "POST", account=who, password={"buyer":"desk-buy","reader":"desk-view"}[who])[0], 303)

    def snapshot(self):
        with closing(sqlite3.connect(self.db)) as con:
            return con.execute("SELECT * FROM orders ORDER BY id").fetchall()

    def test_access_and_read_only_boundary(self):
        old = self.snapshot()
        self.assertEqual(self.request("/orders")[0], 303)
        self.assertEqual(self.request("/login", "POST", account="buyer", password="wrong")[0], 403)
        self.login("reader")
        self.assertNotIn("Receive order", self.request("/orders")[1])
        self.assertEqual(self.request("/new")[0], 403)
        for url in ["/receive", "/orders"]:
            self.assertEqual(self.request(url, "POST", id=1, item="More", units=9)[0], 403)
        self.assertEqual(self.snapshot(), old)

    def test_create_receive_replay_and_persistence(self):
        self.login("buyer")
        csrf = re.search('name="csrf" value="([^"]+)"', self.request("/new")[1])[1]
        before = self.snapshot()
        self.assertEqual(self.request("/orders", "POST", item="Rack", units=4)[0], 403)
        self.assertEqual(self.request("/orders", "POST", item="Rack", units=0, csrf=csrf)[0], 400)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.request("/orders", "POST", item="Rack & tray", units=4, csrf=csrf)[0], 303)
        self.assertEqual(self.request("/receive", "POST", id=13, csrf=csrf)[0], 303)
        self.assertEqual(self.request("/receive", "POST", id=13, csrf=csrf)[0], 409)
        self.app = application(self.db)
        self.assertEqual(self.snapshot(), before + [(13, "Rack & tray", 4, "Received")])
        self.login("reader")
        self.assertIn("Rack &amp; tray", self.request("/orders?q=Rack")[1])

    def test_search_filter_sort_and_paging(self):
        self.login("reader")
        def ids(s):
            return re.findall(r"PO-(\d+)</th>", self.request("/orders?" + s)[1])
        self.assertEqual(ids("state=Open&sort=item"), ["002","012","011","003","008"])
        self.assertEqual(ids("state=Open&sort=item&page=2"), ["005","009","006"])
        self.assertEqual(ids("q=FiELd&state=Received"), ["001"])
        self.assertEqual(ids("sort=units"), ["012","011","010","009","008"])
        self.assertIn("No matching orders", self.request("/orders?q=absent")[1])


if __name__ == "__main__":
    unittest.main()
