import json
from types import SimpleNamespace as Item

import pytest

from wil_observe import Observer
from wil_temporal.quality import assess, single_response

URL = "https://example.org/api/products"
PRODUCT = {
    "product": "42",
    "currency": "XAF",
    "market": "CM",
    "variant": "S",
    "price": 0,
}
HTML = '<main data-product="42" data-currency="XAF" data-market="CM" data-variant="S"><span class="price">0</span></main>'


def capture(number=1, more=False, **updates):
    body = {"products": [PRODUCT], "page": number, "has_next": more, **updates}
    return Item(url=URL, status=200, encoding="utf8", body=json.dumps(body))


def report(*items):
    return assess(
        Item(
            network=Item(success=True, data=list(items)),
            html=Item(success=True, data=HTML),
            key_metadata=Item(credits_consumed=2),
        ),
        URL,
    )


def test_unknown_is_not_empty():
    result = report()
    assert result.reasons == ("coverage_mismatch", "no_capture")
    assert result.completeness == "unknown" and result.cost == 2
    assert result.cost_per_verified is None and result.has_next is None


def test_gap_and_limit():
    assert report(capture(10)).completeness == "incomplete"
    assert report(capture(1, True)).requires_follow_up
    capped = [capture()] * 20
    assert "possible_truncation" in report(*capped).reasons
    assert (
        single_response(Item(success=True, data=capped), URL)[1]
        == "possible_truncation"
    )


def test_duplicates_and_versions():
    result = report(capture(), capture())
    assert (
        result.verified == 1
        and result.duplicates == 1
        and result.cost_per_verified == 2
    )
    assert (
        result.completeness == "complete_for_contract"
        and result.capture_complete is None
    )
    result = report(capture(), capture(products=[{**PRODUCT, "price": 1}]))
    assert (
        result.verified == 0
        and len(result.conflicts) == 1
        and result.requires_follow_up
    )
    assert report(capture(products=[{**PRODUCT, "variant": "M"}])).verified == 0


@pytest.mark.parametrize(
    "bad",
    [{"price": False}, {"price": None}, {"price": {"amount": 0}}, {"currency": ""}],
)
def test_broken_shape(bad):
    result = report(capture(products=[PRODUCT, {**PRODUCT, **bad}]))
    assert result.schema_changed and not result.verified and result.has_next is None


@pytest.mark.parametrize("body", ["NaN", "[1]", "{", None])
def test_unusable_payload(body):
    item = capture()
    item.body = body
    assert report(item).completeness == "unknown"


def test_pagination():
    assert report(capture(2), capture(1, True)).completeness == "complete_for_contract"
    assert report(capture(1), capture(2)).has_next is None


def test_reject_bad_configuration_before_request():
    with pytest.raises(ValueError):
        Observer().inspect("https://example.org", endpoint="https://other.example/data")
