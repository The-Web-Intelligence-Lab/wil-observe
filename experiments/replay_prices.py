"""Replay six observations, close SQLite, then reconstruct a historical state."""

import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments.report import write_report
from observatory.scenarios import PRICE_STEPS
from observatory.server import respond
from wil_observe import Monitor

SETTINGS = {
    "url": "https://observatory.invalid/price/html",
    "network_url": "https://observatory.invalid/price/api",
    "fields": {"price": ".price"},
    "identity": {
        "product": "basic",
        "variant": "default",
        "currency": "XAF",
        "market": "CM",
    },
}


def replay(storage):
    with Monitor(storage=storage) as monitor:
        product = monitor.watch(**SETTINGS)
        for index, (clock, _, _) in enumerate(PRICE_STEPS):
            h, _, html = respond(f"/price/{index}/html")
            a, _, api = respond(f"/price/{index}/api")
            product.record(
                observed_at=f"2026-12-16T{clock}:00+01:00",
                html=html.decode() if h == 200 else None,
                network=json.loads(api) if a == 200 else None,
                html_error=None if h == 200 else str(h),
                network_error=None if a == 200 else str(a),
            )
    with Monitor(storage=storage) as monitor:
        product = monitor.watch(**SETTINGS)
        write_report(product)
        for change in product.changes():
            print(change.observed_at, change.status)
        before = "2026-12-16T09:05:00+01:00"
        print(product.at(before))
        print(product.compare(from_date=before, to_date="2026-12-16"))
        (event,) = product.events()
        print(
            json.dumps(
                {**asdict(event), "evidence_count": event.evidence_count}, indent=2
            )
        )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        replay(f"sqlite:///{Path(directory) / 'observations.db'}")
