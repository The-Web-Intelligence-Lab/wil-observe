"""Append-only SQLite log, one atomic row per observation."""

import sqlite3
from dataclasses import asdict
from datetime import UTC, date, datetime, time

from .evidence import encode, restore


def instant(value, *, cutoff=False):
    if isinstance(value, str):
        if cutoff and len(value) == 10:
            value = datetime.combine(date.fromisoformat(value), time.max, UTC)
        else:
            value = datetime.fromisoformat(value)
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Expected a timezone-aware timestamp")
    return value.astimezone(UTC).isoformat(timespec="microseconds")


MIGRATIONS = (
    """CREATE TABLE observations (
    id INTEGER PRIMARY KEY, stream TEXT NOT NULL, observed_at TEXT NOT NULL,
    payload TEXT NOT NULL, UNIQUE(stream, observed_at))""",
)


class Storage:
    def __init__(self, uri):
        if not uri.startswith("sqlite:///") or not uri[10:]:
            raise ValueError("Expected sqlite:///path")
        self.db = sqlite3.connect(uri[10:])
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                version = self.db.execute("PRAGMA user_version").fetchone()[0]
                if not 0 <= version <= len(MIGRATIONS):
                    raise ValueError("Unsupported database version")
                for i, sql in enumerate(MIGRATIONS[version:], version + 1):
                    self.db.execute(sql)
                    self.db.execute(f"PRAGMA user_version = {i}")
        except Exception:
            self.db.close()
            raise

    def append(self, stream, timestamp, proofs):
        payload = encode([asdict(p) for p in proofs])
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            last = self.db.execute(
                "SELECT max(observed_at) FROM observations WHERE stream=?", (stream,)
            ).fetchone()[0]
            if last:
                latest = self.db.execute(
                    "SELECT id,observed_at,payload FROM observations WHERE stream=? AND observed_at=?",
                    (stream, last),
                ).fetchone()
                if restore(latest).evidence[0].origin != proofs[0].origin:
                    raise ValueError("Use separate databases for replay and live data")
            if last and timestamp <= last:
                raise ValueError("Observations must be strictly chronological")
            key = self.db.execute(
                "INSERT INTO observations(stream,observed_at,payload) VALUES(?,?,?)",
                (stream, timestamp, payload),
            ).lastrowid
        return restore((key, timestamp, payload))

    def read(self, stream, until=None):
        bound = (
            instant(until, cutoff=True)
            if until is not None
            else "9999-12-31T23:59:59.999999+00:00"
        )
        return [
            restore(row)
            for row in self.db.execute(
                "SELECT id,observed_at,payload FROM observations WHERE stream=? AND observed_at<=? ORDER BY observed_at",
                (stream, bound),
            )
        ]
