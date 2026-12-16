import json
import re
import threading
import unittest
from http.client import HTTPConnection

from .scenarios import PRICE_STEPS
from .server import serve


class ObservatoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve(0)
        thread = threading.Thread(target=cls.server.serve_forever, args=(0.02,))
        thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(cls.server.shutdown)

    def get(self, path, status=200):
        conn = HTTPConnection(*self.server.server_address, timeout=3)
        try:
            conn.request("GET", "/" + path)
            response = conn.getresponse()
            body = response.read()
            self.assertEqual(response.status, status, path)
            self.assertEqual(len(body), int(response.getheader("Content-Length")))
            if path.endswith("/pdf") and status == 200:
                self.assertEqual(response.getheader("Content-Type"), "application/pdf")
            return body
        finally:
            conn.close()

    def api(self, path):
        return json.loads(self.get(path + "/api"))

    def test_price(self):
        expected = (
            ("08:00", 11900, 11900),
            ("09:00", 11900, 13900),
            ("09:05", 11900, 13900),
            ("10:00", 13900, 13900),
            ("11:00", 13900, None),
            ("12:00", None, None),
        )
        self.assertEqual(PRICE_STEPS, expected)
        for i, (time, html, api) in enumerate(expected):
            path = f"price/{i}/"
            self.assertEqual(json.loads(self.get(path + "truth"))["time"], time)
            page = self.get(path + "html", 503 if html is None else 200)
            data = json.loads(self.get(path + "api", 503 if api is None else 200))
            if html:
                self.assertIn(f">{html}</span>".encode(), page)
            self.assertEqual(data.get("price"), api)
        for source in ("api", "html"):
            self.assertEqual(
                self.get("price/1/" + source), self.get("price/2/" + source)
            )

    def test_catalog_identity_and_truth(self):
        catalog = json.loads(self.get("scenarios"))
        self.assertEqual(len(catalog), 10)
        identity = {
            "product": "basic",
            "variant": "default",
            "currency": "XAF",
            "market": "CM",
        }
        for name, count in catalog.items():
            for i in range(count):
                path = f"{name}/{i}"
                truth = json.loads(self.get(path + "/truth"))
                self.assertTrue(truth["label"])
                for source in ("html", "api"):
                    price = truth[source + "_price"]
                    down = truth["present"] and price is None
                    raw = self.get(path + "/" + source, 503 if down else 200)
                    if down or not truth["present"]:
                        continue
                    if source == "api":
                        data = json.loads(raw)
                        self.assertEqual({k: data[k] for k in identity}, identity)
                        self.assertEqual(
                            data.get("price", data.get("pricing", {}).get("amount")),
                            price,
                        )
                    else:
                        main = re.search(r"<main ([^>]+)>", raw.decode())[1]
                        for key, value in identity.items():
                            self.assertIn(f'data-{key}="{value}"', main)
                        self.assertIn(f">{price}</span>".encode(), raw)

    def test_interruption_and_return(self):
        self.assertEqual(self.api("disappearance/1"), {"offers": []})
        self.assertNotIn(b'class="price"', self.get("disappearance/1/html"))
        self.get("outage/1/api", 503)
        self.assertEqual(self.get("outage/1/html"), self.get("outage/0/html"))
        for name in ("disappearance", "outage", "promotion", "reversion"):
            for source in ("api", "html"):
                self.assertEqual(
                    self.get(f"{name}/0/{source}"), self.get(f"{name}/2/{source}")
                )
        self.assertEqual(self.api("promotion/1")["promo_until"], "10:00")
        self.assertEqual(self.api("promotion/1")["price"], 9900)
        self.assertEqual(self.api("reversion/1")["price"], 13900)
        self.assertIn(b">12900<", self.get("conflict/1/html"))
        self.assertEqual(self.api("conflict/1")["price"], 14900)

    def test_representation_and_links(self):
        self.assertNotEqual(self.get("cosmetic/0/html"), self.get("cosmetic/1/html"))
        self.assertEqual(self.api("cosmetic/0"), self.api("cosmetic/1"))
        self.assertEqual(self.api("schema/1")["pricing"]["amount"], 11900)
        self.assertNotIn("price", self.api("schema/1"))
        self.assertEqual(self.get("schema/0/html"), self.get("schema/1/html"))
        old, new = (self.api(f"new-url/{i}")["url"] for i in range(2))
        self.assertNotEqual(old, new)
        self.get("new-url/1/" + old, 404)
        self.get("new-url/1/" + new)
        self.assertIn(f'href="{new}"'.encode(), self.get("new-url/1/html"))

    def test_pdf_and_invalid_routes(self):
        for i, date in enumerate((b"2026-06-15", b"2026-06-30")):
            pdf = self.get(f"pdf-date/{i}/pdf")
            self.assertTrue(pdf.startswith(b"%PDF-1.4"))
            self.assertIn(b"Valid until " + date, pdf)
            offset = int(pdf.split(b"startxref\n")[1].splitlines()[0])
            self.assertTrue(pdf[offset:].startswith(b"xref\n"))
            self.assertTrue(pdf.endswith(b"%%EOF\n"))
        for path in ("price/6/api", "price/-1/html", "price/0/pdf", "unknown/0/truth"):
            self.get(path, 404)
