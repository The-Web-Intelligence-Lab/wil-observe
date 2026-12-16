"""WIL-005. One public fixture, two ways to observe it."""

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from typing import Literal, Protocol
from urllib.parse import urlsplit

from context.dev import APIConnectionError, APIStatusError, ContextDev

from wil_temporal.evidence import Evidence, Fact
from wil_temporal.evidence import Observation as TemporalObservation
from wil_temporal.memory import Monitor
from wil_temporal.quality import Observer, Report
from wil_temporal.verification import Change, Event

__all__ = [
    "PAGE",
    "PATTERN",
    "Change",
    "ContextPage",
    "Event",
    "Evidence",
    "Fact",
    "LocalSnapshot",
    "Monitor",
    "Observation",
    "Observer",
    "Provider",
    "Report",
    "TemporalObservation",
    "main",
    "summarize_quotes",
]

PAGE = "https://quotes.toscrape.com/scroll"
PATTERN = "https://quotes.toscrape.com/api/quotes*"


@dataclass(frozen=True)
class Observation:
    provider: str
    source: str
    status: Literal["new", "changed", "unchanged"] | None
    network_statuses: tuple[int, ...] | None = None
    content: str | None = None
    etag: str | None = None
    diff_available: bool = False
    credits: int | None = None
    errors: tuple[str, ...] = ()
    quote_counts: tuple[int | None, ...] | None = None
    quote_hashes: tuple[str | None, ...] | None = None


def summarize_quotes(item):
    """Compare ordered text and author pairs without retaining the response."""
    if item.status != 200 or item.encoding != "utf8":
        return None, None
    try:
        url = urlsplit(item.url)
        if (url.scheme, url.netloc, url.path) != (
            "https",
            "quotes.toscrape.com",
            "/api/quotes",
        ):
            return None, None
        quotes = json.loads(item.body)["quotes"]
        if not isinstance(quotes, list):
            return None, None
        pairs = [(q["text"], q["author"]["name"]) for q in quotes]
        if not all(isinstance(value, str) for pair in pairs for value in pair):
            return None, None
    except (ValueError, TypeError, KeyError, RecursionError):
        return None, None
    return len(pairs), hashlib.sha256(json.dumps(pairs).encode()).hexdigest()


class Provider(Protocol):
    def observe(self) -> Observation: ...


@dataclass
class LocalSnapshot:
    current: str
    previous: str | None = None

    def observe(self) -> Observation:
        if not self.current.strip():
            raise ValueError("Empty snapshot")
        status = (
            "new"
            if self.previous is None
            else (
                "unchanged"
                if self.current.split() == self.previous.split()
                else "changed"
            )
        )
        return Observation("local", PAGE, status)


@dataclass
class ContextPage:
    client: ContextDev

    def observe(self) -> Observation:
        page = self.client.web.scrape(
            url=PAGE,
            formats={"changes": True, "network": True},
            changes_params={
                "compare_by": ["content", "etag"],
                "diff": True,
                "stream_id": "wil005-quotes-v1",
            },
            network_params={"urls": [PATTERN]},
        )
        errors = []

        def read(name):
            output = getattr(page, name, None)
            if (
                getattr(output, "success", None) is True
                and getattr(output, "data", None) is not None
            ):
                return output.data
            errors.append(name)
            return None

        change = read("changes")
        responses = read("network")
        if change is not None and (
            getattr(change, "status", None) not in ("new", "changed", "unchanged")
            or not hasattr(getattr(change, "checks", None), "content")
            or not hasattr(change.checks, "etag")
            or not getattr(change, "content_hash", None)
        ):
            errors.append("changes")
            change = None
        if responses is not None and (
            not isinstance(responses, list)
            or any(
                not isinstance(getattr(item, "status", None), int)
                or not 100 <= item.status <= 599
                or not all(
                    isinstance(getattr(item, key, None), str)
                    for key in ("url", "encoding", "body")
                )
                for item in responses
            )
        ):
            errors.append("network")
            responses = None
        summaries = [summarize_quotes(item) for item in responses or ()]
        return Observation(
            "context",
            PAGE,
            change.status if change else None,
            tuple(item.status for item in responses) if responses is not None else None,
            change.checks.content if change else None,
            change.checks.etag if change else None,
            bool(change and change.diff),
            page.key_metadata.credits_consumed if page.key_metadata else None,
            tuple(errors),
            tuple(s[0] for s in summaries) if responses is not None else None,
            tuple(s[1] for s in summaries) if responses is not None else None,
        )


def main():
    key = os.getenv("CONTEXT_DEV_API_KEY")
    if not key:
        raise SystemExit("Set CONTEXT_DEV_API_KEY to run one live scrape.")
    try:
        with ContextDev(api_key=key, timeout=30, max_retries=0) as client:
            result = ContextPage(client).observe()
    except APIStatusError as exc:
        raise SystemExit(
            {
                401: "Check API key",
                402: "Check credit balance",
                429: "Rate limited",
            }.get(exc.status_code, f"Scrape failed (HTTP {exc.status_code})")
        ) from None
    except APIConnectionError:
        raise SystemExit("Connection failed or timed out") from None
    print(json.dumps(asdict(result)))
    if result.errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
