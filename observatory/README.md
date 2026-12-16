# WIL Observatory

Replay a local offer at a chosen point in time. Python 3.10+ and the standard library are sufficient. From the directory containing `observatory/`, run

```sh
python3 -B -m unittest -v observatory.test_observatory
python3 -B -m observatory --port 8765
```

The server binds to 127.0.0.1 only. Use port 0 for an automatically assigned port. Stop with Ctrl-C. No credentials, engine, external requests or persistent state are needed.

## HTTP contract

`GET /scenarios` maps names to step counts. Use zero-based `GET /{name}/{step}/{source}`. Requests can be repeated in any order. The clock is simulated, and invalid paths return 404.

```sh
curl http://127.0.0.1:8765/price/1/html
curl http://127.0.0.1:8765/price/1/api
curl http://127.0.0.1:8765/price/1/truth
```

- `html` exposes the integer price in `main span.price`. The main element carries `data-product="basic" data-variant="default" data-currency="XAF" data-market="CM"`.
- `api` returns the offer with root keys `product`, `variant`, `currency`, `market` matching those strings. Read `price` except during the schema shift. Resolve `url` or the HTML link relative to its observation URL.
- `pdf` is available only under `pdf-date`. Its one-page PDF contains a searchable deadline.
- `truth` is a separate scoring reference. It gives the scenario, step, time, label, individual source prices and fixture settings. Keep it out of observation inputs. A conflict has no assumed winning source. A null price with `present=false` means an empty listing (200). Otherwise null means a source outage (503).

## Replay cases

Every case starts at 08:00 with label `baseline` and price 11900 XAF. Import the price timeline with `from observatory.scenarios import PRICE_STEPS`. Each tuple contains time, HTML price and API price. Outages use Python `None`.

| Step | Time | HTML | API | Price truth label |
|---|---|---:|---:|---|
| 0 | 08:00 | 11900 | 11900 | baseline |
| 1 | 09:00 | 11900 | 13900 | api_only_change |
| 2 | 09:05 | 11900 | 13900 | persistent_conflict |
| 3 | 10:00 | 13900 | 13900 | confirmed_change |
| 4 | 11:00 | 13900 | down | api_outage |
| 5 | 12:00 | down | down | all_sources_down |

| Name | Step 1 at 09:00 | Step 2 at 10:00 if available |
|---|---|---|
| disappearance | temporarily_absent, empty HTML listing and JSON offers array | restored |
| promotion | promo_started, 9900 until 10:00 exclusive | promo_expired |
| cosmetic | cosmetic_only, new wrapper with identical offer text | |
| outage | api_outage, HTML still available | restored |
| schema | schema_only, price moves to `pricing.amount` | |
| new-url | url_changed, `offers/basic` becomes `offers/basic-2026` | |
| pdf-date | deadline_changed, June 15 to June 30, 2026 | |
| reversion | confirmed_change, both prices reach 13900 | reverted |
| conflict | unresolved_conflict, HTML 12900 and API 14900 | |
