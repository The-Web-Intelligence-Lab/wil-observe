"""Compare direct public pages. These are not browser network captures."""

import json

import httpx

from wil_observe import PATTERN
from wil_temporal.evidence import digest


def main():
    with httpx.Client(timeout=15) as client:
        for number in (1, 10):
            response = client.get(PATTERN[:-1], params={"page": number})
            response.raise_for_status()
            data = response.json()
            print(
                json.dumps(
                    {
                        "page": data["page"],
                        "count": len(data["quotes"]),
                        "has_next": data["has_next"],
                        "sha256": digest(["network", data]),
                    }
                )
            )


if __name__ == "__main__":
    main()
