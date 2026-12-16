# WIL Observe

A product API can announce a new price while the page still shows the old one. WIL Observe keeps both observations, records when they first disagree and reports a change when the two sources agree on the new price.

This Python alpha includes SQLite history, as-of queries, SHA-256 evidence projections and collection quality checks. Replay works offline. Live checks use Context.dev, a hosted web extraction service, and require a paid-capable API key.

## Try the installed library offline

```python
from wil_observe import Monitor

with Monitor(storage="sqlite:///:memory:") as monitor:
    item = monitor.watch(url="https://example.org/42", fields={"price": ".price"})
    item.record(observed_at="2026-12-16T08:00:00Z", html='<b class="price">11900</b>')
    print(item.at("2026-12-16")["price"]["observed"])
```

This returns a rendered HTML value of 11900. A single source cannot confirm a change. Dual-source checks require matching product, variant, currency and market. Prices must be nonnegative integers. Collection checks support explicit products and quotes schemas.

The source distribution includes a local replay, WIL Observatory and illustrated guides. These examples are separate from the wheel. SQLite stores selected values in plain text. Use public data and URLs without secrets.

An independent project by The Web Intelligence Lab. Apache License 2.0.

[Illustrated walkthrough](https://github.com/The-Web-Intelligence-Lab/wil-observe/blob/main/docs/GUIDE.md) · [French guide](https://github.com/The-Web-Intelligence-Lab/wil-observe/blob/main/docs/GUIDE.fr.md) · [Source and demos](https://github.com/The-Web-Intelligence-Lab/wil-observe)
