import json
from dataclasses import asdict
from types import SimpleNamespace

import httpx
import pytest
from context.dev import ContextDev

from wil_observe import PAGE, PATTERN, ContextPage, LocalSnapshot, summarize_quotes


def capture(body):
    return SimpleNamespace(
        status=200, encoding="utf8", url=PATTERN[:-1] + "?page=1", body=body
    )


def test_same_count_changed_text():
    def sample(text):
        return summarize_quotes(
            capture(json.dumps({"quotes": [{"text": text, "author": {"name": "A"}}]}))
        )

    before, after = sample("one"), sample("two")
    assert before[0] == after[0] == 1
    assert before[1] != after[1]
    assert before == sample("one")


@pytest.mark.parametrize("body", ["bad JSON", '{"quotes":null}', '{"quotes":[{}]}'])
def test_invalid_payload_is_not_zero(body):
    assert summarize_quotes(capture(body)) == (None, None)
    assert summarize_quotes(capture('{"quotes":[]}'))[0] == 0


@pytest.mark.parametrize(
    "previous,status", [(None, "new"), ("a  b", "unchanged"), ("a", "changed")]
)
def test_local(previous, status):
    result = LocalSnapshot("a b", previous).observe()
    assert result.status == status
    assert result.network_statuses is None


@pytest.mark.parametrize(
    "status,network",
    [
        ("new", []),
        ("unchanged", None),
        (
            "changed",
            [
                {
                    "url": "https://example.org/?private",
                    "body": "private",
                    "status": 200,
                    "encoding": "utf8",
                }
            ],
        ),
        (None, []),
    ],
)
def test_sdk(status, network):
    def handle(request):
        body = json.loads(request.content)
        assert request.url.path == "/v1/web/scrape"
        assert body["url"] == PAGE
        assert body["networkParams"] == {"urls": [PATTERN]}
        assert body["changesParams"] == {
            "streamId": "wil005-quotes-v1",
            "diff": True,
            "compareBy": ["content", "etag"],
        }
        assert body["formats"] == {"changes": True, "network": True}
        return httpx.Response(
            200,
            json={
                "changes": {
                    "requested": True,
                    "success": bool(status),
                    "data": {
                        "status": status,
                        "contentHash": "abc",
                        "checks": {
                            "content": None if status == "new" else status,
                            "etag": None,
                        },
                        "diff": "+private" if status == "changed" else None,
                    }
                    if status
                    else None,
                },
                "network": {
                    "requested": True,
                    "success": network is not None,
                    "data": network,
                },
                "key_metadata": {"credits_consumed": 2},
            },
        )

    with ContextDev(
        api_key="fixture",
        http_client=httpx.Client(transport=httpx.MockTransport(handle)),
    ) as client:
        result = ContextPage(client).observe()
    assert result.status == status
    assert result.diff_available == (status == "changed")
    assert result.network_statuses == (
        None if network is None else (200,) if network else ()
    )
    assert ("changes" in result.errors) == (status is None)
    assert ("network" in result.errors) == (network is None)
    assert "private" not in json.dumps(asdict(result))
    assert result.credits == 2
