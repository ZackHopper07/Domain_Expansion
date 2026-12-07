"""Real prices from Dynadot.

Needs a Dynadot account and API key (DYNADOT_API_KEY in backend/.env, never in
the frontend). Uses the tld_price command, which returns every extension:
    GET https://api.dynadot.com/api3.json?key=...&command=tld_price&currency=USD
    {"TldPriceResponse": {"ResponseCode": "0", "Currency": "USD", "TldPrice": [
        {"Tld": ".com", "OnSale": "No",
         "Price": {"Register": "11.62", "Renew": "11.62", "Transfer": "11.62"}}, ...]}}
"--" means the price isn't offered.
"""

import httpx

from app.providers.price_list import ListPrice, PriceListRegistrar, money

API_URL = "https://api.dynadot.com/api3.json"


class DynadotAdapter(PriceListRegistrar):
    name = "Dynadot"
    source = "dynadot"
    website = "https://www.dynadot.com"

    def __init__(self, api_key: str, **kwargs):
        super().__init__(**kwargs)
        self._api_key = api_key
        self.secrets = (api_key,)

    async def download(self, client: httpx.AsyncClient) -> dict[str, ListPrice]:
        res = await client.get(API_URL, params={"key": self._api_key, "command": "tld_price", "currency": "USD"})
        res.raise_for_status()
        body = res.json().get("TldPriceResponse") or {}
        if str(body.get("ResponseCode")) != "0":
            raise ValueError(f"Dynadot said: {body.get('Error') or body.get('Status') or body.get('ResponseCode')}")
        if body.get("Currency", "USD") != "USD":
            raise ValueError(f"expected USD prices, got {body.get('Currency')}")

        prices = {}
        for row in body.get("TldPrice") or []:
            price = row.get("Price") or {}
            prices[str(row.get("Tld", ""))] = ListPrice(
                money(price.get("Register")),
                money(price.get("Renew")),
                money(price.get("Transfer")),
                on_sale=row.get("OnSale") == "Yes",
            )
        prices.pop("", None)
        return prices
