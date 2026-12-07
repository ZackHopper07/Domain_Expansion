"""Porkbun adapter tests against a fake price list (same shape as the real one), so they run offline."""

import httpx
import pytest

from app.domain_utils import ParsedDomain, parse_domain
from app.providers.base import ProviderError
from app.providers.porkbun import PRICING_URL, PorkbunAdapter
from app.providers.price_list import PRICE_LIST_TTL_SECONDS

pytestmark = pytest.mark.asyncio

COUPONS = {"registration": {"code": "AWESOMENESS", "type": "amount", "amount": 1}}

PRICE_LIST = {
    "status": "SUCCESS",
    "pricing": {
        "com": {"registration": "11.81", "renewal": "11.81", "transfer": "11.81", "coupons": COUPONS},
        "io": {"registration": "28.12", "renewal": "51.80", "transfer": "51.80", "coupons": COUPONS},
        "co.uk": {"registration": "4.37", "renewal": "5.66", "transfer": "0.00"},
        "pricey": {"registration": "2,060.25", "renewal": "2,060.25", "transfer": "2,060.25"},
        "0z": {"registration": "5.00", "renewal": "5.00", "transfer": "5.00", "specialType": "handshake"},
    },
}


def make_adapter(handler=None):
    calls = []

    def respond(request: httpx.Request):
        calls.append(str(request.url))
        return handler(request) if handler else httpx.Response(200, json=PRICE_LIST)

    return PorkbunAdapter(client=httpx.AsyncClient(transport=httpx.MockTransport(respond))), calls


async def loaded_adapter(handler=None):
    """An adapter whose price list has been downloaded, as after startup."""
    adapter, calls = make_adapter(handler)
    await adapter.warm_up()
    return adapter, calls


async def test_regular_price():
    adapter, calls = await loaded_adapter()
    offer = await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)
    assert calls == [PRICING_URL]
    assert offer.registrar == "Porkbun"
    assert offer.source == "porkbun"
    assert (offer.registration_price, offer.renewal_price, offer.transfer_price) == (11.81, 11.81, 11.81)
    assert offer.currency == "USD"
    assert offer.is_promotional is False


async def test_intro_price_is_marked_promotional():
    adapter, _ = await loaded_adapter()
    offer = await adapter.get_offer(parse_domain("mybusiness.io"), can_register=True)
    assert offer.registration_price == 28.12
    assert offer.renewal_price == 51.80
    assert offer.is_promotional is True


async def test_taken_domain_has_no_first_year_price():
    adapter, _ = await loaded_adapter()
    offer = await adapter.get_offer(parse_domain("google.io"), can_register=False)
    assert offer.registration_price is None
    assert offer.renewal_price == 51.80
    assert offer.is_promotional is False


async def test_prices_with_thousands_separator():
    adapter, _ = await loaded_adapter()
    offer = await adapter.get_offer(ParsedDomain("name.pricey", "name", "pricey"), can_register=True)
    assert offer.registration_price == 2060.25


async def test_free_transfer_is_kept_as_zero():
    adapter, _ = await loaded_adapter()
    offer = await adapter.get_offer(parse_domain("my-business.co.uk"), can_register=True)
    assert offer.transfer_price == 0.0


async def test_unsold_and_handshake_extensions_return_none():
    adapter, _ = await loaded_adapter()
    assert await adapter.get_offer(ParsedDomain("mybusiness.zz", "mybusiness", "zz"), can_register=True) is None
    # Handshake extensions aren't on the regular internet, so they're skipped.
    assert "0z" not in await adapter._price_list()


async def test_price_list_is_downloaded_once_and_reused():
    adapter, calls = await loaded_adapter()
    await adapter.get_offer(parse_domain("a.com"), can_register=True)
    await adapter.get_offer(parse_domain("b.io"), can_register=True)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "response",
    [httpx.Response(503), httpx.Response(200, text="not json"), httpx.Response(200, json={"status": "ERROR"})],
)
async def test_unusable_price_list_is_reported_not_guessed(response):
    adapter, _ = await loaded_adapter(lambda r: response)
    with pytest.raises(ProviderError, match="Couldn’t load Porkbun’s price list"):
        await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)


async def test_search_during_first_download_says_loading():
    adapter, _ = make_adapter()  # no warm-up yet
    with pytest.raises(ProviderError, match="still loading"):
        await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)
    await adapter._download  # the search started the download in the background
    offer = await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)
    assert offer.registration_price == 11.81


async def test_expired_list_is_still_used_while_refreshing():
    responses = iter([httpx.Response(200, json=PRICE_LIST), httpx.Response(503)])
    adapter, calls = await loaded_adapter(lambda r: next(responses))
    adapter._loaded_at -= PRICE_LIST_TTL_SECONDS + 1  # pretend the list has expired
    offer = await adapter.get_offer(parse_domain("b.com"), can_register=True)
    assert offer.registration_price == 11.81  # answered at once from the old copy
    await adapter._download  # background refresh fails...
    offer = await adapter.get_offer(parse_domain("c.com"), can_register=True)
    assert offer.registration_price == 11.81  # ...and the old copy is kept
    assert len(calls) == 2
