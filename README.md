# WIL Observe

[Français](README.fr.md) · [Illustrated guide](docs/GUIDE.md) · [Python API](docs/API.md) · [Changelog](CHANGELOG.md)

**Track when a website first shows a change and when the evidence supports it.**

At 09:00 a shop’s API quotes 13,900 XAF. Its product page still shows 11,900. If you maintain a price tracker, which figure should you send to a buyer?

WIL Observe is a Python library for developers building web monitors. It keeps both readings in SQLite and waits for matching evidence before confirming a change.

- Compare rendered HTML with JSON loaded by the page.
- Keep the last confirmed value through conflicting readings and outages.
- Reconstruct a past state and trace an event to its supporting observations.
- Flag missing pages, duplicate records and unexpected data shapes in supported collections.
- Measure credits per matching record when the provider reports usage.

[Watch the 45-second demo · MP4](https://github.com/The-Web-Intelligence-Lab/wil-observe/releases/download/v0.1.0a1/WIL-Observe-Motion.mp4)

## Try the alpha locally

Use Python 3.11+ from the root of the unpacked source or repository. In an activated virtual environment, run

```sh
python -m pip install .
python -m experiments.replay_prices
```

Open **price-report.html** in your browser. The replay uses synthetic data and needs no API key or browser automation. The first installation downloads dependencies. If you installed only the wheel, use the [standalone Python example](PACKAGE.md).

![Local replay. The price diverges at 09:00, agrees at 10:00 and stays confirmed through two outages.](docs/images/timeline.png)

[Reopen the SQLite history and inspect the evidence](docs/GUIDE.md)

## Where it fits

A commerce team can review a price discrepancy before sending an alert. A catalog engineer can tell that a collection has more pages even when ten items were extracted successfully. A researcher can replay a controlled failure with [WIL Observatory](observatory/README.md). Your application schedules checks and decides what action to take.

## What the alpha can verify

**Monitor** stores one observation at a time. HTML alone supports history and comparison. Confirmation requires the same product, variant, currency and market in both sources. A conflict can persist for hours without becoming a confirmed change.

**Observer** checks a collection in one request. It understands two explicit contracts, products and quotes. It cannot infer an arbitrary site's schema or prove that every network response was captured.

[Context.dev](https://www.context.dev/) is a hosted service that renders pages and captures matching network responses. Live checks require a key and can consume credits. See [contracts and costs](docs/API.md) before running them.

## Evidence and limitations

In the [controlled benchmark](docs/VALIDATION.md), five expected price transitions were detected across 28 observations. This small fixture measures one price rule. Test your own page structure and failure modes before relying on a result.

## Project

[Contributing](CONTRIBUTING.md) · [Security and data handling](SECURITY.md) · [Apache License 2.0](LICENSE)

An independent project by The Web Intelligence Lab. Jerry Davis NDJANA MENGUE is a Context.dev ambassador. Context.dev does not maintain this package.

<img src="docs/images/wil-logo.png" width="186" alt="The Web Intelligence Lab">
