"""Watch definitions, source projections and deterministic as-of queries."""

import os
from datetime import UTC, datetime
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from context.dev import APIConnectionError, APIStatusError, ContextDev
from soupsieve import compile as css

from .diff import diff
from .evidence import digest, project
from .quality import single_response
from .storage import Storage, instant
from .verification import qualify


def validate_url(url):
    parts = urlsplit(url)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or parts.fragment
    ):
        raise ValueError("Expected an HTTP URL without credentials or fragment")


class Monitor:
    def __init__(self, provider="context", storage="sqlite:///observations.db"):
        if provider != "context":
            raise ValueError("Only context is supported")
        self.store = Storage(storage)

    def watch(self, url, fields, *, network_url=None, identity=None):
        return Watch(self.store, url, fields, network_url, identity or {})

    def close(self):
        self.store.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


class Watch:
    def __init__(self, store, url, fields, network_url, identity):
        validate_url(url)
        if not fields or not all(isinstance(name, str) and name for name in fields):
            raise ValueError("Expected named CSS selectors")
        if network_url is not None:
            validate_url(network_url)
            if set(identity) != {"product", "variant", "currency", "market"} or not all(
                isinstance(v, str) and v.strip() for v in identity.values()
            ):
                raise ValueError(
                    "Dual-source checks require product, variant, currency and market"
                )
        elif identity:
            raise ValueError("Identity requires network_url")
        self._store = store
        self._url = url
        self._network = network_url
        self._identity = dict(identity)
        self._selectors = {name: css(selector) for name, selector in fields.items()}
        self._stream = digest(["v1", url, fields, network_url, identity])

    def _extract(self, timestamp, source, body, error, origin):
        html = source == "rendered_html"
        url = self._url if html else self._network
        actual = {}
        values = {}
        if body is not None and not error:
            if html:
                root = BeautifulSoup(body, "html.parser")
                if self._identity:
                    roots = root.select("[data-product]")
                    root = roots[0] if len(roots) == 1 else None
                    actual = (
                        {k: root.get("data-" + k) for k in self._identity}
                        if root
                        else {}
                    )
            elif isinstance(body, dict):
                actual = {
                    k: body.get(k)
                    for k in self._identity
                    if isinstance(body.get(k), str)
                }
            if actual != self._identity:
                error = "identity_mismatch"
            else:
                for name, selector in self._selectors.items():
                    if html:
                        nodes = selector.select(root)
                        value = (
                            nodes[0].get_text(" ", strip=True)
                            if len(nodes) == 1
                            else None
                        )
                    else:
                        value = body.get(name)
                    if name == "price":
                        if (
                            isinstance(value, str)
                            and value.isascii()
                            and value.isdecimal()
                            and len(value) <= 18
                        ):
                            value = int(value)
                        if type(value) is not int or not 0 <= value < 10**18:
                            continue
                    if type(value) is int or (isinstance(value, str) and value.strip()):
                        values[name] = value
        return project(
            source,
            url,
            timestamp,
            values,
            actual,
            origin,
            error or (None if values else "no_facts"),
        )

    def record(
        self,
        *,
        observed_at,
        html=None,
        network=None,
        html_error=None,
        network_error=None,
    ):
        """Append an explicitly replayed observation."""
        return self._record(
            origin="replay",
            observed_at=observed_at,
            html=html,
            network=network,
            html_error=html_error,
            network_error=network_error,
        )

    def _record(
        self,
        origin,
        *,
        observed_at,
        html=None,
        network=None,
        html_error=None,
        network_error=None,
    ):
        """Replay decoded inputs for this watch. Only pass public source data."""
        ts = instant(observed_at)
        proofs = [self._extract(ts, "rendered_html", html, html_error, origin)]
        if self._network:
            proofs.append(
                self._extract(ts, "network_json", network, network_error, origin)
            )
        elif network is not None:
            raise ValueError("Configure network_url before recording network data")
        return self._store.append(self._stream, ts, proofs)

    def check(self):
        key = os.environ.get("CONTEXT_DEV_API_KEY")
        if not key:
            raise ValueError("Set CONTEXT_DEV_API_KEY")
        options = {"formats": {"html": True}, "max_age_ms": 0}
        if self._network:
            options["formats"]["network"] = True
            options["network_params"] = {"urls": [self._network]}
        html = network = html_error = network_error = None
        try:
            with ContextDev(api_key=key, timeout=30, max_retries=0) as client:
                page = client.web.scrape(url=self._url, **options)
            block = getattr(page, "html", None)
            if getattr(block, "success", False) and isinstance(
                getattr(block, "data", None), str
            ):
                html = block.data
            else:
                html_error = "html_failed"
            if self._network:
                capture = getattr(page, "network", None)
                network, network_error = single_response(capture, self._network)
        except (APIConnectionError, APIStatusError) as exc:
            html_error = network_error = type(exc).__name__
        return self._record(
            origin="context",
            observed_at=datetime.now(UTC),
            html=html,
            network=network,
            html_error=html_error,
            network_error=network_error,
        )

    def history(self):
        return self._store.read(self._stream)

    def evidence(self):
        return {o.id: o.evidence for o in self.history()}

    def _replay(self, until=None):
        history = self._store.read(self._stream, until)
        return {
            name: qualify(history, name, self._identity)
            for name in sorted(self._selectors)
        }

    def changes(self):
        return sorted(
            (c for _, changes, _ in self._replay().values() for c in changes),
            key=lambda c: c.observed_at,
        )

    def events(self):
        return sorted(
            (e for _, _, events in self._replay().values() for e in events),
            key=lambda e: e.confirmed_at,
        )

    def at(self, date):
        state = {}
        for name, (confirmed, changes, _) in self._replay(date).items():
            if changes:
                latest = changes[-1]
                state[name] = {
                    "confirmed": confirmed,
                    "status": latest.status,
                    "observed_at": latest.observed_at,
                    "observed": dict(latest.candidates),
                }
        return state

    def compare(self, from_date, to_date):
        if instant(from_date, cutoff=True) > instant(to_date, cutoff=True):
            raise ValueError("Reversed interval")

        def snapshot(date):
            if not self._network:
                return {
                    k: v["observed"]["rendered_html"]
                    for k, v in self.at(date).items()
                    if v["observed"]
                }
            return {
                k: v["confirmed"]
                for k, v in self.at(date).items()
                if v["confirmed"] is not None
            }

        return diff(snapshot(from_date), snapshot(to_date))
