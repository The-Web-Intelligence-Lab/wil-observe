import json
import sqlite3

import httpx
import pytest
from context.dev import ContextDev

from wil_observe import Monitor, TemporalObservation
from wil_temporal import memory

IDENTITY = {"product": "basic", "variant": "default", "currency": "XAF", "market": "CM"}
OPTIONS = {
    "url": "https://example.com/item",
    "fields": {"price": ".price"},
    "identity": IDENTITY,
    "network_url": "https://example.com/data",
}
URL = OPTIONS["network_url"]


def markup(price):
    attrs = " ".join(f'data-{k}="{v}"' for k, v in IDENTITY.items())
    return f'<main {attrs}><span class="price">{price}</span></main>'


def record(w, h, a, b, **replace):
    return w.record(
        observed_at=f"2026-12-16T{h}:00+01:00",
        html=markup(a) if a is not None else None,
        network={**IDENTITY, "price": b, **replace} if b is not None else None,
    )


def test_reopen(tmp_path):
    uri = f"sqlite:///{tmp_path}/memory.db"
    with Monitor(storage=uri) as m:
        w = m.watch(**OPTIONS)
        assert isinstance(record(w, "08:00", 11900, 11900), TemporalObservation)
        record(w, "09:00", 11900, 13900)
        record(w, "09:05", 11900, 13900)
        assert not w.events()
    with Monitor(storage=uri) as m:
        w = m.watch(**OPTIONS)
        record(w, "10:00", 13900, 13900)
        record(w, "11:00", 13900, None)
        record(w, "12:00", None, None)
        assert w.at("2026-12-01") == {}
        early = "2026-12-16T09:59:59+01:00"
        assert w.at(early)["price"]["confirmed"] == 11900
        assert w.at("2026-12-16")["price"]["confirmed"] == 13900
        assert len(w.compare(early, "2026-12-16")) == 1
        assert [c.status for c in w.changes()] == [
            "stable",
            "conflict",
            "persistent_conflict",
            "confirmed",
            "partial",
            "failed",
        ]
        (event,) = w.events()
        assert event.baseline_id == 1 and dict(event.identity) == IDENTITY
        assert event.evidence_ids == (2, 3, 4)
        assert event.evidence_count == 3 and event.currency == "XAF"
        assert event.first_detected_at.startswith("2026-12-16T08:00")
        assert event.confirmed_at.startswith("2026-12-16T09:00")
        assert len(w.evidence()) == 6
        assert (
            m.watch(**{**OPTIONS, "identity": {**IDENTITY, "market": "GA"}}).history()
            == []
        )
        for h in ("12:00", "10:30"):
            with pytest.raises(ValueError):
                record(w, h, 1, 1)
        assert len(w.history()) == 6


@pytest.mark.parametrize("key", IDENTITY)
def test_identity_and_retraction(key):
    with Monitor(storage="sqlite:///:memory:") as m:
        w = m.watch(**OPTIONS)
        record(w, "08:00", 0, 0)
        record(w, "09:00", 2, 2, **{key: "other"})
        assert w.changes()[-1].status == "partial"
        assert w.evidence()[2][1].error == "identity_mismatch"
        record(w, "09:30", 0, 0)
        assert not w.events()
        record(w, "10:00", 2, 2)
        assert w.events()[0].evidence_ids == (4,)


def test_single_source_and_hash():
    with Monitor(storage="sqlite:///:memory:") as m:
        w = m.watch(
            url=OPTIONS["url"], fields={"price": ".price", "availability": ".stock"}
        )
        w.record(
            observed_at="2026-12-01T23:59:59Z",
            html=markup(0) + "<script>private</script>",
        )
        state = w.at("2026-12-01")
        assert state["price"]["observed"] == {"rendered_html": 0}
        assert state["availability"]["status"] == "failed"
        assert not w.events()
        db = m.store.db
        payload = db.execute("SELECT payload FROM observations").fetchone()[0]
        assert "private" not in payload
        db.execute(
            "UPDATE observations SET payload=?",
            (payload.replace('"value":0', '"value":1'),),
        )
        with pytest.raises(ValueError, match="digest"):
            w.history()


def test_future_database(tmp_path):
    path = tmp_path / "db"
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version=99")
    db.close()
    with pytest.raises(ValueError):
        Monitor(storage=f"sqlite:///{path}")


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("ok", "stable"),
        ("duplicate", "stable"),
        ("conflicting", "partial"),
        ("bad", "partial"),
        ("503", "failed"),
    ],
)
def test_check(monkeypatch, mode, expected):
    def handler(req):
        body = json.loads(req.content)
        assert body["formats"] == {"html": True, "network": True}
        if mode == "503":
            return httpx.Response(503, json={"message": "unavailable"})
        capture = {
            "url": URL,
            "status": 200,
            "encoding": "utf8",
            "body": "?" if mode == "bad" else json.dumps({**IDENTITY, "price": 1}),
        }
        return httpx.Response(
            200,
            json={
                "html": {"success": True, "data": markup(1)},
                "network": {
                    "success": True,
                    "data": [
                        capture,
                        {**capture, "body": json.dumps({**IDENTITY, "price": 2})},
                    ]
                    if mode == "conflicting"
                    else [capture] * (2 if mode == "duplicate" else 1),
                },
            },
        )

    monkeypatch.setenv("CONTEXT_DEV_API_KEY", "fixture")
    monkeypatch.setattr(
        memory,
        "ContextDev",
        lambda **kwargs: ContextDev(
            **kwargs, http_client=httpx.Client(transport=httpx.MockTransport(handler))
        ),
    )
    with Monitor(storage="sqlite:///:memory:") as m:
        w = m.watch(**OPTIONS)
        w.check()
        assert w.changes()[0].status == expected


def test_html_compare():
    with Monitor(storage="sqlite:///:memory:") as m:
        w = m.watch(url=OPTIONS["url"], fields={"price": ".price"})
        w.record(observed_at="2026-12-01T12:00:00Z", html=markup(1))
        w.record(observed_at="2026-12-16T12:00:00Z", html=markup(2))
        assert w.compare(from_date="2026-12-01", to_date="2026-12-16")
        assert not w.events()
        with pytest.raises(ValueError, match="separate"):
            w._record(
                origin="context", observed_at="2026-12-17T12:00:00Z", html=markup(2)
            )
