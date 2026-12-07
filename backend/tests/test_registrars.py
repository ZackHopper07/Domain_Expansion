"""NameSilo and Dynadot adapters, tested against fake servers shaped like the real APIs (offline)."""

import httpx
import pytest

from app.domain_utils import parse_domain
from app.providers.base import ProviderError
from app.providers.dynadot import DynadotAdapter
from app.providers.namesilo import NameSiloAdapter

pytestmark = pytest.mark.asyncio

FAKE_KEY = "secret-test-key-1234567890"

NAMESILO_OK = {
    "request": {"operation": "getPrices"},
    "reply": {
        "code": 300,
        "detail": "success",
        "com": {"registration": "19.99", "renew": "19.99", "transfer": "11.50"},
        "xyz": {"registration": "2.79", "renew": "17.29", "transfer": "14.75"},
        "co.uk": {"registration": "6.49", "renew": "6.49", "transfer": "5.99"},
        "odd": {"registration": None, "renew": "9.99", "transfer": "9.99"},
    },
}

DYNADOT_OK = {
    "TldPriceResponse": {
        "ResponseCode": "0",
        "Status": "success",
        "Currency": "USD",
        "TldPrice": [
            {"Tld": ".com", "OnSale": "No", "Price": {"Register": "11.62", "Renew": "11.62", "Transfer": "11.62"}},
            {"Tld": ".xyz", "OnSale": "Yes", "Price": {"Register": "2.54", "Renew": "14.45", "Transfer": "14.45"}},
            {"Tld": ".dev", "OnSale": "Yes", "Price": {"Register": "12.00", "Renew": "12.00", "Transfer": "--"}},
            {"Tld": ".ac.nz", "OnSale": "No", "Price": {"Register": "--", "Renew": "--", "Transfer": "--"}},
        ],
    }
}


async def loaded(adapter_cls, body=None, status=200):
    calls = []

    def respond(request: httpx.Request):
        calls.append(request)
        return httpx.Response(status, json=body) if body is not None else httpx.Response(status)

    adapter = adapter_cls(FAKE_KEY, client=httpx.AsyncClient(transport=httpx.MockTransport(respond)))
    await adapter.warm_up()
    return adapter, calls


# --- NameSilo ---------------------------------------------------------------


async def test_namesilo_prices_and_request():
    adapter, calls = await loaded(NameSiloAdapter, NAMESILO_OK)
    offer = await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)
    assert (offer.registrar, offer.source) == ("NameSilo", "namesilo")
    assert (offer.registration_price, offer.renewal_price, offer.transfer_price) == (19.99, 19.99, 11.50)
    assert offer.is_promotional is False
    assert calls[0].url.params["key"] == FAKE_KEY
    assert calls[0].url.params["type"] == "json"


async def test_namesilo_intro_price_and_multi_part_extension():
    adapter, _ = await loaded(NameSiloAdapter, NAMESILO_OK)
    xyz = await adapter.get_offer(parse_domain("brand.xyz"), can_register=True)
    assert xyz.registration_price == 2.79 and xyz.is_promotional is True
    uk = await adapter.get_offer(parse_domain("brand.co.uk"), can_register=True)
    assert uk.registration_price == 6.49


async def test_namesilo_missing_price_is_not_guessed():
    adapter, _ = await loaded(NameSiloAdapter, NAMESILO_OK)
    from app.domain_utils import ParsedDomain

    offer = await adapter.get_offer(ParsedDomain("brand.odd", "brand", "odd"), can_register=True)
    assert offer.registration_price is None
    assert offer.renewal_price == 9.99


async def test_namesilo_error_reply_is_reported():
    adapter, _ = await loaded(NameSiloAdapter, {"reply": {"code": 110, "detail": "Invalid API key"}})
    with pytest.raises(ProviderError, match="Couldn’t load NameSilo’s price list"):
        await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)
    assert "Invalid API key" in adapter._last_error


# --- Dynadot ----------------------------------------------------------------


async def test_dynadot_prices_and_request():
    adapter, calls = await loaded(DynadotAdapter, DYNADOT_OK)
    offer = await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)
    assert (offer.registrar, offer.source) == ("Dynadot", "dynadot")
    assert (offer.registration_price, offer.renewal_price, offer.transfer_price) == (11.62, 11.62, 11.62)
    assert calls[0].url.params["command"] == "tld_price"
    assert calls[0].url.params["key"] == FAKE_KEY


async def test_dynadot_on_sale_flag_marks_intro_price():
    adapter, _ = await loaded(DynadotAdapter, DYNADOT_OK)
    xyz = await adapter.get_offer(parse_domain("brand.xyz"), can_register=True)
    assert xyz.is_promotional is True
    # Dynadot flags .dev as on sale even though first year equals renewal; trust the registrar's flag.
    dev = await adapter.get_offer(parse_domain("brand.dev"), can_register=True)
    assert dev.is_promotional is True


async def test_dynadot_dashes_mean_not_offered():
    adapter, _ = await loaded(DynadotAdapter, DYNADOT_OK)
    dev = await adapter.get_offer(parse_domain("brand.dev"), can_register=True)
    assert dev.transfer_price is None
    # An extension with no prices at all is treated as not sold.
    assert await adapter.get_offer(parse_domain("brand.ac.nz"), can_register=True) is None


async def test_dynadot_error_and_wrong_currency_are_reported():
    adapter, _ = await loaded(DynadotAdapter, {"TldPriceResponse": {"ResponseCode": "-1", "Error": "invalid key"}})
    with pytest.raises(ProviderError, match="Couldn’t load Dynadot’s price list"):
        await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)

    eur = {"TldPriceResponse": {**DYNADOT_OK["TldPriceResponse"], "Currency": "EUR"}}
    adapter, _ = await loaded(DynadotAdapter, eur)
    with pytest.raises(ProviderError):
        await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)


# --- Keys never leak ---------------------------------------------------------


@pytest.mark.parametrize("adapter_cls", [NameSiloAdapter, DynadotAdapter])
async def test_api_key_is_scrubbed_from_errors(adapter_cls, caplog):
    adapter, _ = await loaded(adapter_cls, status=500)  # an HTTP error's message contains the full URL
    with pytest.raises(ProviderError) as info:
        await adapter.get_offer(parse_domain("mybusiness.com"), can_register=True)
    assert FAKE_KEY not in str(info.value)
    assert FAKE_KEY not in (adapter._last_error or "")
    assert FAKE_KEY not in caplog.text


async def test_registry_skips_registrar_without_key(monkeypatch):
    from app.config import get_settings
    from app.providers.registry import get_providers

    monkeypatch.setenv("PROVIDERS", "demo,namesilo,dynadot")
    monkeypatch.setenv("NAMESILO_API_KEY", "")
    monkeypatch.setenv("DYNADOT_API_KEY", FAKE_KEY)
    get_settings.cache_clear()
    get_providers.cache_clear()
    try:
        names = [r.name for r in get_providers().registrars]
    finally:
        get_settings.cache_clear()
        get_providers.cache_clear()
    assert "NameSilo" not in names
    assert "Dynadot" in names
