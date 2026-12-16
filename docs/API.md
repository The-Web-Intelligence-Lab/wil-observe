# Python API and data contracts

[Walkthrough](GUIDE.md) · [Guide en français](GUIDE.fr.md) · [Tests and limits](VALIDATION.md)

## Monitor

Use `with Monitor(provider="context", storage="sqlite:///observations.db") as monitor` to close SQLite automatically. The default path is relative to the working directory. Use `sqlite:///:memory:` for one connection. The first open creates schema version 1. Keep a backup before changing versions.

`monitor.watch(url, fields, network_url=None, identity=None)` takes a mapping from field names to CSS selectors. Pass the last two options by keyword. URL, selectors, network URL and identity define the history. Changing one starts a different history.

| Call | Result |
|---|---|
| `item.record(observed_at=..., html=..., network=...)` | Append replayed HTML and a decoded JSON object. Use a timezone-aware timestamp. |
| `item.check()` | Request one live observation. Stored API and connection failures can produce a failed observation. Inspect its evidence. |
| `item.history()` | TemporalObservation records in chronological order, including failures. |
| `item.at(date)` | Last reading and confirmed state per field through the cutoff. A date means end of day UTC. Before the first observation this returns an empty mapping. |
| `item.compare(from_date, to_date)` | Differences between confirmed values at both cutoffs, or observed values for HTML-only watches. A missing reading can look like a removal in HTML-only mode. |
| `item.changes()` | Field qualifications including stable, partial, failed and conflicting readings. |
| `item.events()` | Confirmed transitions. A temporary promotion may appear here even if the two endpoint states match. |
| `item.evidence()` | Observation IDs mapped to Evidence objects with Fact values, origin, source, URL, time, identity, errors and digests. |

Use strictly increasing times. Use separate databases for replay and live checks. SQLite stores projections in plain text and rebuilds state by replay. There is no scheduler, retention policy or automatic notification. The older Observation type describes the quotes experiment. Monitor returns TemporalObservation.

### Confirmation rule

HTML-only watches return observed values. To confirm changes, supply network_url and an identity with four nonempty strings, product, variant, currency and market. Render one container with data-product, data-variant, data-currency and data-market. Each selector must match exactly one descendant. The corresponding UTF-8 HTTP 200 JSON object needs the same identity keys and top-level field names. Use nonnegative whole units for price, up to 18 digits, without separators.

Only exact network URLs count. Identical decoded JSON responses collapse. Competing versions, invalid captures and suspected limit saturation prevent confirmation. Both sources must agree before establishing a baseline or confirming a change. A partial reading can date a candidate. Repeating a contradiction cannot confirm it. A return to baseline clears the candidate. Agreement within one application does not establish an independent source of truth.

See [the complete watch](../experiments/replay_prices.py). For standalone comparisons, `wil_temporal.diff.diff(before, after, kind="json")` also accepts text or html. JSON lists are positional. HTML comparison inspects static text without computing CSS visibility.

## Observer

Live requests require CONTEXT_DEV_API_KEY in the process environment. Use a secret manager. Never place keys in URLs or source files. Each call below requests rendered HTML and Network and can incur charges. The page must trigger the requests. WIL Observe does not scroll automatically.

```python
from wil_observe import Observer

report = Observer().inspect("https://quotes.toscrape.com/scroll", collection="quotes")
print(report.quality, report.completeness, report.reasons)
print(report.verified, report.cost, report.cost_per_verified)
```

- The default products collection expects /api/products, integer page numbers starting at 1, boolean has_next and a products list with the four identity keys and integer price. HTML uses one data-product container per identity and a .price descendant.
- The quotes contract uses /api/quotes and quotes containing text and author.name. Matching uses the exact text and author pair. HTML uses .quote, .text and .author.
- Override endpoint with a same-origin URL without a query. The optional pattern starts with that endpoint. The provider can omit responses. A missing match does not prove an empty catalog.
- complete_for_contract checks consecutive pages, an explicit end and concordance without detected issues. capture_complete stays unknown. schema_changed flags a violation of required structure, not a historical comparison of optional keys. rendered_count includes matching elements that may be hidden.
- verified counts unique agreements per call. cost is reported credits. cost_per_verified is undefined without credits or matches. These figures arrive after billing. Monitor.check does not implement a budget. Observer propagates SDK request failures.

The optional [three-call experiment](../experiments/quality_live.py) can spend credits. Its estimate cannot enforce a billing cap. Read the [Network contract](https://docs.context.dev/scrape/network) before using your own targets.
