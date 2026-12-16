"""Conservative quality checks for explicit collection contracts."""

import json
import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from bs4 import BeautifulSoup
from context.dev import ContextDev

from .evidence import digest


@dataclass(frozen=True)
class Report:
    quality: str
    completeness: str
    conflicts: tuple[str, ...]
    evidence: tuple[str, ...]
    cost: int | None
    cost_per_verified: float | None
    verified: int
    rendered_count: int
    network_count: int
    has_next: bool | None
    schema_changed: bool | None
    duplicates: int
    reasons: tuple[str, ...]
    requires_follow_up: bool
    capture_complete: bool | None = None


def decode(item):
    if getattr(item, "status", None) != 200:
        return None, "http_error"
    if getattr(item, "encoding", None) != "utf8":
        return None, "unsupported_encoding"
    try:
        data = json.loads(getattr(item, "body", None))
        digest(data)  # Reject non-finite values before hashing or storing.
    except (ValueError, TypeError, RecursionError):
        return None, "invalid_json"
    return (data, None) if isinstance(data, dict) else (None, "unexpected_schema")


def at_limit(items):
    return (
        len(items) >= 20
        or sum(
            len(str(getattr(i, "body", "")).encode())
            for i in items
            if getattr(i, "encoding", None) == "utf8"
        )
        >= 8 * 1024**2
    )


def single_response(capture, url):
    """Collapse identical JSON retries. Never choose between competing versions."""
    if not getattr(capture, "success", False):
        return None, "network_failed"
    items = getattr(capture, "data", None)
    if not isinstance(items, list):
        return None, "invalid_capture"
    if at_limit(items):
        return None, "possible_truncation"
    versions = {}
    for item in items:
        if getattr(item, "url", None) != url:
            continue
        value, error = decode(item)
        if error:
            return None, error
        versions[digest(value)] = value
    if not versions:
        return None, "no_capture"
    if len(versions) != 1:
        return None, "ambiguous"
    return next(iter(versions.values())), None


def _pair(row, quotes):
    if quotes:
        text, author = row["text"], row["author"]["name"]
        if all(isinstance(x, str) and x.strip() for x in [text, author]):
            return digest([text, author]), True
    else:
        key = [row[k] for k in ("product", "variant", "currency", "market")]
        price = row["price"]
        if (
            all(isinstance(x, str) and x.strip() for x in key)
            and type(price) is int
            and price >= 0
        ):
            return digest(key), price
    raise ValueError("Invalid record")


def _rendered(node, quotes):
    def text(selector):
        items = node.select(selector)
        if len(items) != 1:
            raise ValueError("Ambiguous field")
        return items[0].get_text(strip=True)

    if quotes:
        return {"text": text(".text"), "author": {"name": text(".author")}}
    price = text(".price")
    if not price.isascii() or not price.isdecimal():
        raise ValueError("Expected integer")
    return {
        **{k: node["data-" + k] for k in ("product", "variant", "currency", "market")},
        "price": int(price),
    }


def assess(page, endpoint, *, collection="products"):
    """Compare a rendered projection with paginated JSON from one endpoint."""
    if collection not in {"products", "quotes"}:
        raise ValueError("Unknown collection")
    quotes = collection == "quotes"
    issues = set()
    conflicts = set()
    rendered, network, pages = {}, {}, {}
    duplicates = 0
    hashes = []
    valid_schema = None

    def insert(target, row):
        nonlocal duplicates
        key, value = _pair(row, quotes)
        if key in target:
            if target[key] != value:
                conflicts.add(key)
            else:
                duplicates += 1
        target[key] = value

    html = getattr(page, "html", None)
    body = getattr(html, "data", None)
    if getattr(html, "success", False) and isinstance(body, str) and body.strip():
        hashes.append(digest(["html", body]))
        for node in BeautifulSoup(body, "html.parser").select(
            ".quote" if quotes else "[data-product]"
        ):
            try:
                insert(rendered, _rendered(node, quotes))
            except (ValueError, KeyError, TypeError):
                issues.add("invalid_rendered_record")
    else:
        issues.add("html_unavailable")
    capture = getattr(page, "network", None)
    items = getattr(capture, "data", None)
    if not getattr(capture, "success", False):
        issues.add("network_failed")
        items = []
    elif not isinstance(items, list):
        issues.add("invalid_capture")
        items = []
    elif not items:
        issues.add("no_capture")
    if at_limit(items):
        issues.add("possible_truncation")
    for item in items:
        if (getattr(item, "url", "") or "").split("?")[0] != endpoint:
            issues.add("unrelated_response")
            continue
        data, error = decode(item)
        if error:
            if error == "unexpected_schema":
                valid_schema = False
            issues.add(error)
            continue
        hashes.append(digest(["network", data]))
        try:
            number, more, rows = data["page"], data["has_next"], data[collection]
            if (
                type(number) is not int
                or number < 1
                or type(more) is not bool
                or not isinstance(rows, list)
            ):
                raise ValueError
            for row in rows:
                _pair(row, quotes)
            signature = digest([more, rows])
            if number in pages and pages[number][1] != signature:
                issues.add("competing_versions")
            pages[number] = (more, signature)
            for row in rows:
                insert(network, row)
            if valid_schema is None:
                valid_schema = True
        except (ValueError, KeyError, TypeError, RecursionError):
            valid_schema = False
            issues.add("unexpected_schema")
    conflicts.update(
        k for k in rendered.keys() & network.keys() if rendered[k] != network[k]
    )
    if rendered.keys() != network.keys():
        issues.add("coverage_mismatch")
    if conflicts:
        issues.add("conflict")
    more = pages[max(pages)][0] if pages else None
    if pages and len(pages) != max(pages):
        issues.add("page_gap")
    if pages and any(not value[0] for n, value in pages.items() if n != max(pages)):
        issues.add("inconsistent_pagination")
    if more:
        issues.add("more_pages")
    if not rendered and not network:
        issues.add("no_verified_records")
    if "competing_versions" in issues or "inconsistent_pagination" in issues:
        more = None
    verified = len((rendered.keys() & network.keys()) - conflicts)
    if "competing_versions" in issues:
        verified = 0
    credits = getattr(getattr(page, "key_metadata", None), "credits_consumed", None)
    quality = "partial" if issues else "consistent"
    if not rendered and not network and not pages:
        quality = "failed"
    completeness = (
        "incomplete"
        if more or "page_gap" in issues
        else "unknown"
        if issues
        else "complete_for_contract"
    )
    return Report(
        quality,
        completeness,
        tuple(sorted(conflicts)),
        tuple(hashes),
        credits,
        credits / verified if verified and credits is not None else None,
        verified,
        len(rendered),
        len(network),
        more,
        None if valid_schema is None else not valid_schema,
        duplicates,
        tuple(sorted(issues)),
        bool(issues),
    )


class Observer:
    def __init__(self, provider="context"):
        if provider != "context":
            raise ValueError("Expected context")

    def inspect(self, url, *, endpoint=None, collection="products", pattern=None):
        parts = urlsplit(url)
        if (
            parts.scheme not in ("http", "https")
            or not parts.hostname
            or parts.username is not None
            or parts.fragment
        ):
            raise ValueError("Expected public HTTP URL")
        if collection not in {"products", "quotes"}:
            raise ValueError("Unknown collection")
        endpoint = endpoint or f"{parts.scheme}://{parts.netloc}/api/{collection}"
        target = urlsplit(endpoint)
        pattern = pattern or endpoint + "*"
        if (
            (target.scheme, target.netloc) != (parts.scheme, parts.netloc)
            or target.query
            or target.fragment
            or not target.path
            or "*" in endpoint
            or not pattern.startswith(endpoint)
            or len(pattern) > 2048
        ):
            raise ValueError(
                "Expected a same-origin collection endpoint and matching filter"
            )
        key = os.getenv("CONTEXT_DEV_API_KEY")
        if not key:
            raise ValueError("Set CONTEXT_DEV_API_KEY")
        with ContextDev(api_key=key, timeout=35, max_retries=0) as client:
            page = client.web.scrape(
                url=url,
                formats={"html": True, "network": True},
                network_params={"urls": [pattern]},
                max_age_ms=0,
            )
        return assess(page, endpoint, collection=collection)
