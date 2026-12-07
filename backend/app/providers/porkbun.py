"""Real prices from Porkbun.

Porkbun publishes its standard price for every extension it sells at a public
endpoint that needs no account or API key:
    POST https://api.porkbun.com/api/json/v3/pricing/get

The list is ~260 KB and Porkbun can take 10+ seconds to send it; the shared
PriceListRegistrar logic downloads it in the background.

These are Porkbun's standard list prices in US dollars, before tax and before
optional coupon codes. Premium names can cost more.
"""

import httpx

from app.providers.price_list import ListPrice, PriceListRegistrar, money

PRICING_URL = "https://api.porkbun.com/api/json/v3/pricing/get"


class PorkbunAdapter(PriceListRegistrar):
    name = "Porkbun"
    source = "porkbun"
    website = "https://porkbun.com"

    async def download(self, client: httpx.AsyncClient) -> dict[str, ListPrice]:
        res = await client.post(PRICING_URL, json={})
        res.raise_for_status()
        body = res.json()
        if body.get("status") != "SUCCESS" or not isinstance(body.get("pricing"), dict):
            raise ValueError(f"unexpected status {body.get('status')!r}")

        prices = {}
        for tld, row in body["pricing"].items():
            # "handshake" extensions are blockchain names that don't work on the regular internet.
            if isinstance(row, dict) and not row.get("specialType"):
                prices[tld] = ListPrice(money(row.get("registration")), money(row.get("renewal")), money(row.get("transfer")))
        return prices
