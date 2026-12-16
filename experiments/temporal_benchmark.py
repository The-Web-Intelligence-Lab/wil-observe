"""Score confirmed price events against independent expected transitions."""

import json
from threading import Thread

import httpx

from observatory.server import serve
from wil_observe import Monitor

EXPECTED = {
    ("price", 3): (11900, 13900),
    ("promotion", 1): (11900, 9900),
    ("promotion", 2): (9900, 11900),
    ("reversion", 1): (11900, 13900),
    ("reversion", 2): (13900, 11900),
}
IDENTITY = {"product": "basic", "variant": "default", "currency": "XAF", "market": "CM"}


def replay(client):
    predictions = {}
    negatives = 0
    traceable = 0
    timeline = []
    with Monitor(storage="sqlite:///:memory:") as monitor:
        for name, count in client.get("/scenarios").json().items():
            base = f"https://observatory.invalid/{name}"
            watch = monitor.watch(
                url=base + "/html",
                network_url=base + "/api",
                fields={"price": ".price"},
                identity=IDENTITY,
            )
            for i in range(count):
                path = f"/{name}/{i}/"
                html = client.get(path + "html")
                api = client.get(path + "api")
                clock = client.get(path + "truth").json()["time"]
                obs = watch.record(
                    observed_at=f"2026-12-16T{clock}:00+01:00",
                    html=html.text if html.is_success else None,
                    network=api.json() if api.is_success else None,
                    html_error=None if html.is_success else str(html.status_code),
                    network_error=None if api.is_success else str(api.status_code),
                )
                change = watch.changes()[-1]
                timeline.append((name, i, change.status, change.candidates))
                if i and (name, i) not in EXPECTED:
                    negatives += 1
                for event in watch.events():
                    if event.confirmed_at != obs.observed_at:
                        continue
                    predictions[name, i] = (event.previous, event.current)
                    proofs = watch.evidence()
                    if not all(
                        any(f.value == event.previous for f in p.facts)
                        for p in proofs[event.baseline_id]
                    ):
                        continue
                    if all(
                        any(
                            f.value == event.current
                            for p in proofs[key]
                            for f in p.facts
                        )
                        for key in event.evidence_ids
                    ) and all(
                        any(f.value == event.current for f in p.facts)
                        for p in proofs[obs.id]
                    ):
                        traceable += 1
    hits = sum(EXPECTED.get(key) == v for key, v in predictions.items())
    return timeline, {
        "observations": len(timeline),
        "tp": hits,
        "fp": len(predictions) - hits,
        "fn": len(EXPECTED) - hits,
        "negative_steps": negatives,
        "traceable": traceable,
    }


def benchmark():
    with serve(0) as server:
        worker = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
        worker.start()
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{server.server_port}", trust_env=False
            ) as client:
                first, results = replay(client)
                second, again = replay(client)
                return {**results, "repeatable": first == second and results == again}
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    print(json.dumps(benchmark(), indent=2))
