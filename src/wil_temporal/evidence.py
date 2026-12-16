"""Immutable projections. Never retain raw response bodies or headers."""

import json
from dataclasses import dataclass
from hashlib import sha256


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(encode(value).encode()).hexdigest()


@dataclass(frozen=True)
class Fact:
    field: str
    value: str | int


@dataclass(frozen=True)
class Evidence:
    origin: str
    source: str
    url: str
    observed_at: str
    facts: tuple[Fact, ...]
    identity: tuple[tuple[str, str], ...]
    error: str | None
    sha256: str


@dataclass(frozen=True)
class Observation:
    id: int
    observed_at: str
    evidence: tuple[Evidence, ...]


def project(source, url, timestamp, values, identity, origin, error=None):
    facts = tuple(Fact(k, v) for k, v in sorted(values.items()))
    return Evidence(
        origin,
        source,
        url,
        timestamp,
        facts,
        tuple(sorted(identity.items())),
        error,
        digest([origin, source, url, timestamp, values, identity, error]),
    )


def restore(row):
    key, timestamp, payload = row
    items = []
    for item in json.loads(payload):
        proof = project(
            item["source"],
            item["url"],
            timestamp,
            {f["field"]: f["value"] for f in item["facts"]},
            dict(item["identity"]),
            item["origin"],
            item["error"],
        )
        if proof.sha256 != item["sha256"] or timestamp != item["observed_at"]:
            raise ValueError("Evidence digest mismatch")
        items.append(proof)
    return Observation(key, timestamp, tuple(items))
