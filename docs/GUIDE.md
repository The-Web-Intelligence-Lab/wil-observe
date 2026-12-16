# Investigate a price discrepancy

[Français](GUIDE.fr.md) · [Overview](../README.md) · [API](API.md)

The shop in this exercise is fictional. At 09:05 in Douala a buyer asks which price you can justify. You will replay six observations, then reconstruct what was known **before** the sources agreed.

## 1. Start at the source root

Use the directory containing pyproject.toml, experiments and observatory. Python 3.11 or newer is required. On macOS or Linux run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m experiments.replay_prices
```

On Windows PowerShell, replace the first two lines with `py -m venv .venv` and `.\.venv\Scripts\Activate.ps1`. A wheel alone includes the library. The [standalone example](../PACKAGE.md) works without the source folders.

## 2. Read the timeline

Open **price-report.html** from the current directory. Repeating the command replaces that report. The demo writes six observations to temporary SQLite storage, closes it, reads it back and removes the temporary database on exit. Terminal timestamps use UTC. The report uses Douala time, one hour ahead.

![Chrome capture of the replay. HTML shows 11,900 while JSON shows 13,900 at 09:00 and 09:05. Both show 13,900 at 10:00.](images/timeline.png)

At 09:05 the last confirmed value is **11,900 XAF**. Repeating the discrepancy does not settle it. At 10:00 both readings agree. At 11:00 only HTML remains available. At noon both sources fail. The last confirmed value remains 13,900, but its freshness at noon is unknown.

## 3. Query the history yourself

Save this as a Python file at the source root or run it in a Python session there. The replay function also refreshes the HTML report.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from experiments.replay_prices import SETTINGS, replay
from wil_observe import Monitor

with TemporaryDirectory() as folder:
    storage = f"sqlite:///{Path(folder) / 'prices.db'}"
    replay(storage)
    with Monitor(storage=storage) as monitor:
        item = monitor.watch(**SETTINGS)
        before = "2026-12-16T09:05:00+01:00"
        assert item.at(before)["price"]["confirmed"] == 11900
        print(item.compare(from_date=before, to_date="2026-12-16"))
        event, = item.events()
        print(event.first_detected_at, event.confirmed_at)
        print(item.evidence()[event.baseline_id])
```

To keep the history, use a fresh file such as `sqlite:///prices.db` and call replay only once. For later reads, reopen the same path with the same SETTINGS. Appending the same timestamps again raises ValueError.

## 4. Follow the evidence

![Chrome capture of the event with baseline 1 and supporting observations 2, 3 and 4. Each shows two SHA-256 prefixes.](images/proof.png)

The event points to observation 1 for the previous price. Observations 2 and 3 establish the first detection and the repeated mismatch. Observation 4 confirms the new value. The report shortens each digest for display. The library returns the full digest of the selected evidence, not the original HTTP response.

## 5. Explore more scenarios

Run `python -m experiments.temporal_benchmark` to score the price rule across ten local scenarios. To inspect a single step, run `python -m observatory --port 8765` and open [HTML](http://127.0.0.1:8765/price/1/html), [JSON](http://127.0.0.1:8765/price/1/api) and [reference](http://127.0.0.1:8765/price/1/truth) in separate tabs. Stop with Ctrl+C. If the port is taken, choose another and update the links.

For a live collection, read [the provider contract and billing notes](API.md) first. No key is needed for any step above.
