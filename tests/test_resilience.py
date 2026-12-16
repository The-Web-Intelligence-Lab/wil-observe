import json
from types import SimpleNamespace

import httpx
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

import wil_observe as wil


def record(body, **kwargs):
    fields = {
        "url": wil.PATTERN[:-1] + "?page=1",
        "status": 200,
        "encoding": "utf8",
        "body": body,
    }
    return SimpleNamespace(**(fields | kwargs))


def quote(text):
    return {"text": text, "author": {"name": "A"}}


@pytest.mark.parametrize(
    "options",
    [{"status": code} for code in [204, 301, 403, 404, 429, 500, 503]]
    + [
        {"encoding": "base64"},
        {"url": "https://quotes.toscrape.com/api/quotes-other"},
        {"url": "https://other.test/api/quotes"},
        {"url": "http://quotes.toscrape.com/api/quotes"},
    ],
)
def test_unusable_response(options):
    assert wil.summarize_quotes(record('{"quotes":[]}', **options)) == (None, None)


@given(st.lists(st.text(max_size=40), max_size=20))
@settings(max_examples=200, derandomize=True, deadline=None)
def test_fingerprint(texts):
    rows = [quote(t) for t in texts]

    def digest(items):
        return wil.summarize_quotes(record(json.dumps({"quotes": items})))

    count, fingerprint = digest(rows)
    assert count == len(rows)
    assert fingerprint and len(fingerprint) == 64
    assert digest([dict(row, extra=True) for row in rows]) == (count, fingerprint)
    if rows != rows[::-1]:
        assert digest(rows[::-1])[1] != fingerprint
    if rows:
        assert digest(rows + [rows[0]])[1] != fingerprint


@given(st.binary(max_size=2048))
@settings(max_examples=300, derandomize=True, deadline=None)
def test_fuzz_body(data):
    assert wil.summarize_quotes(record("!" + data.decode(errors="replace"))) == (
        None,
        None,
    )


@pytest.mark.parametrize("bad", ["", "  ", "\n\t"])
def test_blank_snapshot(bad):
    with pytest.raises(ValueError):
        wil.LocalSnapshot(bad).observe()


def fake_client(monkeypatch, handler):
    monkeypatch.setenv("CONTEXT_DEV_API_KEY", "fixture-secret")
    real = wil.ContextDev
    monkeypatch.setattr(
        wil,
        "ContextDev",
        lambda **opts: real(
            **opts, http_client=httpx.Client(transport=httpx.MockTransport(handler))
        ),
    )


@pytest.mark.parametrize("code", [400, 401, 402, 403, 429, 500, 503, 504, None])
def test_no_retry_or_leak(monkeypatch, capsys, code):
    calls = []

    def handle(request):
        calls.append(request.url.path)
        if code is None:
            raise httpx.ReadTimeout("fixture-secret", request=request)
        return httpx.Response(code, json={"message": "fixture-secret"})

    fake_client(monkeypatch, handle)
    with pytest.raises(SystemExit) as error:
        wil.main()
    assert calls == ["/v1/web/scrape"]
    assert "fixture-secret" not in str(error.value) + str(capsys.readouterr())


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"changes": {"success": True, "data": {"status": "changed"}}},
        {"network": {"success": True, "data": [{"status": 200}]}},
        {
            "network": {
                "success": True,
                "data": [
                    {
                        "status": 200,
                        "url": wil.PATTERN[:-1],
                        "encoding": "utf8",
                        "body": "bad",
                    }
                ],
            }
        },
    ],
)
def test_partial_failure(monkeypatch, capsys, payload):
    fake_client(monkeypatch, lambda req: httpx.Response(200, json=payload))
    with pytest.raises(SystemExit) as error:
        wil.main()
    assert error.value.code == 1
    result = json.loads(capsys.readouterr().out)
    assert result["errors"] and result["credits"] is None
    assert result["status"] is None


def test_without_key(monkeypatch):
    monkeypatch.delenv("CONTEXT_DEV_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="Set CONTEXT_DEV_API_KEY"):
        wil.main()


@pytest.mark.parametrize("bad", [None, 42, False, [], {}])
def test_invalid_quote_text(bad):
    assert wil.summarize_quotes(record(json.dumps({"quotes": [quote(bad)]}))) == (
        None,
        None,
    )


def test_etag_only_change_with_empty_network(monkeypatch, capsys):
    payload = {
        "changes": {
            "requested": True,
            "success": True,
            "data": {
                "status": "changed",
                "contentHash": "h",
                "checks": {"content": "unchanged", "etag": "changed"},
                "diff": None,
            },
        },
        "network": {"requested": True, "success": True, "data": []},
    }
    fake_client(monkeypatch, lambda req: httpx.Response(200, json=payload))
    wil.main()
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == result["etag"] == "changed"
    assert result["content"] == "unchanged"
    assert result["diff_available"] is False
    assert result["network_statuses"] == []
    assert result["errors"] == []


@pytest.mark.parametrize("order", [(0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 0, 1), ()])
def test_response_order_and_partial_errors(order, monkeypatch, capsys):
    items = [
        vars(record(json.dumps({"quotes": [quote("fixture-secret")]}))),
        vars(record('{"quotes":[]}')),
        vars(record("fixture-secret", status=503)),
    ]
    payload = {
        "changes": {
            "success": True,
            "data": {
                "status": "unchanged",
                "contentHash": "h",
                "checks": {"content": "unchanged", "etag": None},
            },
        },
        "network": {"success": True, "data": [items[i] for i in order]},
    }
    fake_client(monkeypatch, lambda req: httpx.Response(200, json=payload))
    wil.main()
    output = capsys.readouterr().out
    assert "fixture-secret" not in output
    result = json.loads(output)
    assert result["quote_counts"] == [[1, 0, None][i] for i in order]
    assert result["network_statuses"] == [items[i]["status"] for i in order]
    assert result["errors"] == []


@pytest.mark.parametrize("item", [{}, {"status": 200}, vars(record("bad", status=999))])
def test_bad_network_keeps_changes(item, monkeypatch, capsys):
    payload = {
        "changes": {
            "success": True,
            "data": {
                "status": "new",
                "contentHash": "h",
                "checks": {"content": None, "etag": None},
            },
        },
        "network": {"success": True, "data": [item]},
    }
    fake_client(monkeypatch, lambda req: httpx.Response(200, json=payload))
    with pytest.raises(SystemExit):
        wil.main()
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "new" and result["errors"] == ["network"]
