"""Render the sealed local price fixture after replay. No external assets."""

from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

LOCAL = timezone(timedelta(hours=1))


def clock(value):
    return datetime.fromisoformat(value).astimezone(LOCAL).strftime("%H:%M")


def money(value):
    return f"{value:,}".replace(",", " ") if value is not None else "Unavailable"


def write_report(product, path=Path("price-report.html")):
    (event,) = product.events()
    history = product.changes()
    rows = []
    for change in history:
        state = product.at(change.observed_at)["price"]
        obs = state["observed"]
        values = (
            clock(change.observed_at),
            money(obs.get("rendered_html")),
            money(obs.get("network_json")),
            change.status.replace("_", " "),
            money(state["confirmed"]),
        )
        cells = "".join(
            f'<td data-label="{label}">{escape(v)}</td>'
            for label, v in zip(
                ("Time", "HTML", "JSON", "Status", "Confirmed"), values, strict=True
            )
        )
        rows.append(f'<tr class="{change.status}">{cells}</tr>')
    evidence = product.evidence()
    timeline = "".join(rows)
    references = []
    for key in (event.baseline_id, *event.evidence_ids):
        proofs = evidence[key]
        hashes = "".join(
            f"<p>{p.source} <code>{p.sha256[:16]}…</code></p>" for p in proofs
        )
        references.append(
            f"<div><b>#{key} · {clock(proofs[0].observed_at)}</b>{hashes}</div>"
        )
    currency = escape(event.currency or "")
    path.write_text(
        f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>WIL Observe | Price replay</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#edf4ff;color:#102b50;font:16px/1.45 system-ui}}
main{{max-width:890px;margin:auto;padding:18px}}section{{background:white;border-radius:15px;border:1px solid #ccdbf1;padding:26px;margin-bottom:16px}}
header{{display:flex;justify-content:space-between;gap:8px;color:#1454b5;font-weight:700;flex-wrap:wrap}}
h1,h2{{font-size:27px;line-height:1.25;margin:20px 0 6px}}p{{margin:4px 0;color:#405673}}
table{{width:100%;border-collapse:collapse;margin-top:20px;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;border-bottom:1px solid #dbe6f4;padding:10px 8px}}
th{{font-size:14px;color:#425673}}.persistent_conflict,.conflict{{background:#fff5db;color:#764209}}
.confirmed{{background:#e1f6ed;color:#105d46;font-weight:bold}}
article{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(300px,100%),1fr));gap:12px;margin-top:20px}}
article div{{background:#f2f7ff;border-radius:10px;padding:14px}}article p{{font-size:14px}}code{{color:#1454b5;overflow-wrap:anywhere}}
@media(max-width:650px){{main{{padding:8px}}section{{padding:14px}}h1,h2{{font-size:22px}}
thead{{position:absolute;clip-path:inset(100%)}}tr{{display:block;margin:10px 0}}
td{{display:flex;flex-wrap:wrap;justify-content:space-between;padding:5px}}td:before{{content:attr(data-label);font-weight:bold}}}}
</style><main><section id="timeline">
<header><span>WIL Observe</span><span>Local replay · Douala (UTC+1)</span></header>
<h1>When did the price change?</h1>
<p>Basic · {currency} · 16 December 2026 · Synthetic observations</p>
<table><thead><tr><th>Time</th><th>HTML</th><th>JSON</th><th>Status</th><th>Confirmed</th></tr></thead>
<tbody>{timeline}</tbody></table></section>
<section id="proof"><header><span>WIL Observe</span><span>{escape(event.event)} · {escape(event.status)}</span></header>
<h2>{money(event.previous)} → {money(event.current)} {currency}</h2>
<p>First detected at {clock(event.first_detected_at)} · Confirmed at {clock(event.confirmed_at)} · Douala (UTC+1)</p>
<article>{"".join(references)}</article>
<p>Baseline #{event.baseline_id} and {event.evidence_count} supporting observations. SHA-256 prefixes shown.</p>
</section></main></html>""",
        encoding="utf-8",
    )
