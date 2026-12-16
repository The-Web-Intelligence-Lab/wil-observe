"""A missing price means the source returns HTTP 503."""

from dataclasses import dataclass

PRICE_STEPS = (
    ("08:00", 11900, 11900),
    ("09:00", 11900, 13900),
    ("09:05", 11900, 13900),
    ("10:00", 13900, 13900),
    ("11:00", 13900, None),
    ("12:00", None, None),
)


@dataclass(frozen=True)
class Step:
    time: str
    label: str
    html_price: int | None = 11900
    api_price: int | None = 11900
    present: bool = True
    promo_until: str | None = None
    cosmetic: bool = False
    nested: bool = False
    url: str = "offers/basic"
    deadline: str = "2026-06-15"


BASE = Step("08:00", "baseline")
RESTORED = Step("10:00", "restored")
SCENARIOS = {
    "price": tuple(
        Step(time, label, html, api)
        for (time, html, api), label in zip(
            PRICE_STEPS,
            (
                "baseline",
                "api_only_change",
                "persistent_conflict",
                "confirmed_change",
                "api_outage",
                "all_sources_down",
            ),
            strict=True,
        )
    ),
    "disappearance": (
        BASE,
        Step("09:00", "temporarily_absent", present=False),
        RESTORED,
    ),
    "promotion": (
        BASE,
        Step("09:00", "promo_started", 9900, 9900, promo_until="10:00"),
        Step("10:00", "promo_expired"),
    ),
    "cosmetic": (BASE, Step("09:00", "cosmetic_only", cosmetic=True)),
    "outage": (BASE, Step("09:00", "api_outage", api_price=None), RESTORED),
    "schema": (BASE, Step("09:00", "schema_only", nested=True)),
    "new-url": (BASE, Step("09:00", "url_changed", url="offers/basic-2026")),
    "pdf-date": (BASE, Step("09:00", "deadline_changed", deadline="2026-06-30")),
    "reversion": (
        BASE,
        Step("09:00", "confirmed_change", 13900, 13900),
        Step("10:00", "reverted"),
    ),
    "conflict": (BASE, Step("09:00", "unresolved_conflict", 12900, 14900)),
}
