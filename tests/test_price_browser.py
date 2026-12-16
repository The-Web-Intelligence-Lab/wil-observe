"""Browser control with intercepted responses. No remote calls or Context credits."""

from playwright.sync_api import sync_playwright

URL = "https://wil005.test/"
HTML = """<main>Price: <span id="amount">11900</span></main>
<script>
fetch('/price').then(r => r.json()).then(data => {
  if (data.show) document.querySelector('#amount').textContent = data.price;
  document.documentElement.dataset.ready = 'yes';
});
</script>"""


def test_price_signals():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(service_workers="block")

        def respond(route):
            if route.request.url == URL:
                route.fulfill(
                    content_type="text/html", body=HTML, headers={"ETag": tag}
                )
            elif route.request.url == URL + "price":
                route.fulfill(json={"price": price, "show": show})
            else:
                route.abort()

        page.route("**/*", respond)
        observed = []
        for price, show, tag in [
            (11900, False, '"v1"'),
            (13900, False, '"v1"'),
            (13900, True, '"v1"'),
            (13900, True, '"v2"'),
        ]:
            with page.expect_response(URL + "price", timeout=5000) as capture:
                response = page.goto(URL, timeout=5000)
            page.wait_for_selector('html[data-ready="yes"]', timeout=5000)
            observed.append(
                (
                    capture.value.json()["price"],
                    page.locator("main").inner_text(),
                    response.headers["etag"],
                )
            )
        browser.close()
        print(observed)
        assert observed == [
            (11900, "Price: 11900", '"v1"'),
            (13900, "Price: 11900", '"v1"'),
            (13900, "Price: 13900", '"v1"'),
            (13900, "Price: 13900", '"v2"'),
        ]


def test_late_response_overwrites_fresh_price():
    """A stale response can arrive last. Force the order without a sleep."""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(service_workers="block")
        pending = {}
        script = """<main>Loading</main><script>
        window.arrivals = [];
        for (const version of [1, 2]) {
          fetch('/price?v=' + version).then(r => r.json()).then(data => {
            window.arrivals.push(data);
            document.querySelector('main').textContent = data.price;
          });
        }
        </script>"""

        def respond(route):
            if route.request.url == URL:
                route.fulfill(content_type="text/html", body=script)
            elif route.request.url in (URL + "price?v=1", URL + "price?v=2"):
                pending[route.request.url] = route
                if len(pending) == 2:
                    pending[URL + "price?v=2"].fulfill(
                        json={"version": 2, "price": 13900}
                    )
            else:
                route.abort()

        page.route("**/*", respond)
        page.goto(URL, wait_until="domcontentloaded", timeout=5000)
        page.wait_for_function("window.arrivals.length === 1", timeout=5000)
        assert page.locator("main").inner_text() == "13900"
        pending[URL + "price?v=1"].fulfill(json={"version": 1, "price": 11900})
        page.wait_for_function("window.arrivals.length === 2", timeout=5000)
        arrivals = page.evaluate("window.arrivals")
        assert page.locator("main").inner_text() == "11900"
        assert max(arrivals, key=lambda row: row["version"])["price"] == 13900
        browser.close()
