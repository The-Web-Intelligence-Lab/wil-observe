"""Stateless HTTP replay. Only the truth endpoint exposes labels."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .scenarios import SCENARIOS

HTML = "text/html; charset=utf-8"


IDENTITY = {"product": "basic", "variant": "default", "currency": "XAF", "market": "CM"}
ATTRS = " ".join(f'data-{key}="{value}"' for key, value in IDENTITY.items())


def pdf(date):
    """Single-page PDF with a searchable deadline and byte-accurate xref."""
    stream = (
        f"BT /F 20 Tf 30 105 Td (Basic offer) Tj "
        f"/F 14 Tf 0 -38 Td (Valid until {date}) Tj ET\n"
    ).encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 340 160] "
            b"/Resources << /Font << /F 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"endstream",
    ]
    data = b"%PDF-1.4\n"
    xref = b"xref\n0 6\n0000000000 65535 f \n"
    for number, obj in enumerate(objects, 1):
        xref += b"%010d 00000 n \n" % len(data)
        data += b"%d 0 obj\n" % number + obj + b"\nendobj\n"
    return (
        data
        + xref
        + b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % len(data)
    )


def payload(value, status=200):
    return status, "application/json", json.dumps(value, sort_keys=True).encode()


def respond(path):
    if path == "/scenarios":
        return payload({key: len(steps) for key, steps in SCENARIOS.items()})
    match = re.fullmatch(r"/([a-z-]+)/([0-9]{1,3})/(.+)", path)
    missing = payload({"error": "not found"}, 404)
    if not match:
        return missing
    name, index, source = match.groups()
    steps = SCENARIOS.get(name, ())
    if int(index) >= len(steps):
        return missing
    step = steps[int(index)]
    if source == "truth":
        truth = dict(vars(step), scenario=name, step=int(index))
        if not step.present:
            truth.update(html_price=None, api_price=None, url=None)
        if name != "pdf-date":
            del truth["deadline"]
        return payload(truth)
    if source == "pdf" and name == "pdf-date":
        return 200, "application/pdf", pdf(step.deadline)
    if source == "api":
        if step.api_price is None:
            return payload({"error": "unavailable"}, 503)
        if not step.present:
            return payload({"offers": []})
        offer = {**IDENTITY, "id": "basic", "url": step.url, "price": step.api_price}
        if step.nested:
            offer["pricing"] = {"amount": offer.pop("price")}
        if step.promo_until:
            offer["promo_until"] = step.promo_until
        return payload(offer)
    if source == "html" or (source == step.url and step.present):
        if step.html_price is None:
            return 503, HTML, b"<h1>Unavailable</h1>"
        body = "<p>No offers</p>"
        if step.present:
            title = f'<a href="{step.url}">Basic</a>' if source == "html" else "Basic"
            body = f'{title} <span class="price">{step.html_price}</span>'
            if step.promo_until:
                body += f" Promotion until {step.promo_until}"
            if step.cosmetic:
                body = f'<section class="featured">\n  {body}\n</section>'
        return (
            200,
            HTML,
            f"<!doctype html><title>Offers</title><main {ATTRS}>{body}</main>".encode(),
        )
    return missing


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        status, mime, body = respond(self.path.partition("?")[0])
        self.send_response_only(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def serve(port=8765):
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
