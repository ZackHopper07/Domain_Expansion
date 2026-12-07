"""Real prices from NameSilo.

Needs a NameSilo account and API key (NAMESILO_API_KEY in backend/.env, never
in the frontend). Uses the getPrices operation, which returns every extension:
    GET https://www.namesilo.com/api/getPrices?version=1&type=json&key=...
    {"reply": {"code": 300, "detail": "success",
               "com": {"registration": "19.99", "renew": "19.99", "transfer": "11.50"}, ...}}
"""

import httpx

from app.providers.price_list import ListPrice, PriceListRegistrar, money

PRICES_URL = "https://www.namesilo.com/api/getPrices"
SUCCESS = 300


class NameSiloAdapter(PriceListRegistrar):
    name = "NameSilo"
    source = "namesilo"
    website = "https://www.namesilo.com"

    def __init__(self, api_key: str, **kwargs):
        super().__init__(**kwargs)
        self._api_key = api_key
        self.secrets = (api_key,)

    async def download(self, client: httpx.AsyncClient) -> dict[str, ListPrice]:
        res = await client.get(PRICES_URL, params={"version": "1", "type": "json", "key": self._api_key})
        res.raise_for_status()
        reply = res.json().get("reply") or {}
        if int(reply.get("code", 0)) != SUCCESS:
            raise ValueError(f"NameSilo said: {reply.get('code')} {reply.get('detail')}")

        return {
            tld: ListPrice(money(row.get("registration")), money(row.get("renew")), money(row.get("transfer")))
            for tld, row in reply.items()
            if isinstance(row, dict)  # skips "code" and "detail"
        }
