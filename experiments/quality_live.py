"""Three paid, sequential requests. Emit projections only, without response bodies."""

import json
from dataclasses import asdict
from datetime import UTC, datetime

from context.dev import APIConnectionError, APIStatusError

from wil_observe import PAGE, PATTERN, Observer


def main():
    observer = Observer()
    total = 0
    for name, pattern in (
        ("wildcard", PATTERN),
        ("miss", PATTERN[:-1] + "?page=999999"),
        ("exact", PATTERN[:-1] + "?page=1"),
    ):
        if total + 2 > 6:
            break
        try:
            result = observer.inspect(PAGE, collection="quotes", pattern=pattern)
        except APIStatusError as exc:
            raise SystemExit(f"HTTP {exc.status_code}") from None
        except APIConnectionError:
            raise SystemExit("Connection failed") from None
        print(
            json.dumps(
                {"case": name, "at": datetime.now(UTC).isoformat(), **asdict(result)}
            ),
            flush=True,
        )
        if result.cost is None or result.cost > 2:
            break
        total += result.cost


if __name__ == "__main__":
    main()
