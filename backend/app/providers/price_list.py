"""Shared logic for registrars that publish a full price list (Porkbun, NameSilo, Dynadot…).

Each subclass only says how to download its list and read one row. This class
handles the rest:
- the list downloads in the background (at startup and every few hours), so a
  search never waits on a registrar and only reads the copy in memory
- if a refresh fails, the last good copy keeps being used
- if there's no copy yet, the search reports "still loading" or "couldn't load";
  a price is never guessed
- API keys are scrubbed from every error message and log line
"""

import asyncio
import logging
import time
from abc import abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

from app.domain_utils import ParsedDomain
from app.providers.base import Offer, ProviderError, RegistrarAdapter

log = logging.getLogger(__name__)

USER_AGENT = "PriceMyDomain/0.1 (domain price comparison)"
PRICE_LIST_TTL_SECONDS = 6 * 60 * 60


@dataclass(frozen=True)
class ListPrice:
    registration: float | None
    renewal: float | None
    transfer: float | None
    on_sale: bool = False  # the registrar marks the first-year price as a sale/intro price


def money(value) -> float | None:
    """Read a price like "11.81", "2,060.25" or 9.5. Anything else ("--", "", None) means not offered."""
    if value is None or isinstance(value, bool):
        return None
    try:
        amount = float(str(value).replace(",", "").strip())
    except ValueError:
        return None
    return round(amount, 2) if amount >= 0 else None


class PriceListRegistrar(RegistrarAdapter):
    secrets: tuple[str, ...] = ()  # values to scrub from errors and logs (API keys)

    def __init__(self, client: httpx.AsyncClient | None = None, timeout: float = 60.0):
        self._client = client or httpx.AsyncClient(timeout=timeout, headers={"User-Agent": USER_AGENT})
        self._prices: dict[str, ListPrice] = {}
        self._loaded_at = 0.0  # time.monotonic() of the last successful download
        self._fetched_at: datetime | None = None  # wall-clock time of that download, shown to users
        self._download: asyncio.Task | None = None
        self._last_error: str | None = None

    @abstractmethod
    async def download(self, client: httpx.AsyncClient) -> dict[str, ListPrice]:
        """Fetch the registrar's list and return {extension: ListPrice}, e.g. {"com": ..., "co.uk": ...}.

        Raise httpx.HTTPError or ValueError if the response can't be used.
        """

    def scrub(self, text: str) -> str:
        for secret in self.secrets:
            if secret:
                text = text.replace(secret, "***")
        return text

    async def aclose(self) -> None:
        if self._download and not self._download.done():
            self._download.cancel()
        await self._client.aclose()

    async def warm_up(self) -> None:
        """Download the list now (called at startup); failures are logged, not raised."""
        await self._start_download()

    def _start_download(self) -> asyncio.Task:
        if self._download is None or self._download.done():
            self._download = asyncio.create_task(self._load())
        return self._download

    async def _load(self) -> None:
        try:
            prices = await self.download(self._client)
            if not prices:
                raise ValueError("the price list was empty")
        except httpx.HTTPStatusError as err:
            self._fail(f"HTTP {err.response.status_code}")  # the message would include the URL (and key)
            return
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as err:
            self._fail(f"{type(err).__name__}: {err}")
            return

        self._prices = {tld.lower().lstrip("."): price for tld, price in prices.items()}
        self._loaded_at = time.monotonic()
        self._fetched_at = datetime.now(timezone.utc)
        self._last_error = None
        log.info("Loaded %s prices for %d extensions", self.name, len(self._prices))

    def _fail(self, reason: str) -> None:
        self._last_error = self.scrub(reason)
        # Keep serving the last good list, if there is one.
        log.warning("Couldn't download %s prices (keeping copy from %s): %s", self.name, self._fetched_at, self._last_error)

    def snapshot(self) -> tuple[dict[str, ListPrice], datetime] | None:
        """The price list currently in memory and when it was downloaded, or None if not loaded yet."""
        if not self._prices or self._fetched_at is None:
            return None
        return dict(self._prices), self._fetched_at

    async def _price_list(self) -> dict[str, ListPrice]:
        if self._prices:
            if time.monotonic() - self._loaded_at >= PRICE_LIST_TTL_SECONDS:
                self._start_download()  # refresh in the background; answer from the current copy
            return self._prices

        downloading = self._download is not None and not self._download.done()
        self._start_download()
        if downloading or self._last_error is None:
            raise ProviderError(f"{self.name}’s prices are still loading. Try again in a few seconds.")
        raise ProviderError(f"Couldn’t load {self.name}’s price list. Trying again.")

    async def get_offer(self, domain: ParsedDomain, can_register: bool) -> Offer | None:
        price = (await self._price_list()).get(domain.tld)
        if price is None:
            return None  # this registrar doesn't sell the extension

        # A 0.00 registration or renewal price isn't real; treat it as unknown.
        # A 0.00 transfer is real for some extensions (e.g. .co.uk transfers are free).
        registration = price.registration or None
        renewal = price.renewal or None
        if registration is None and renewal is None and price.transfer is None:
            return None

        return Offer(
            registrar=self.name,
            registration_price=registration if can_register else None,
            renewal_price=renewal,
            transfer_price=price.transfer,
            currency="USD",
            # An intro price: flagged by the registrar, or a first year cheaper than renewal.
            is_promotional=bool(
                can_register and registration and (price.on_sale or (renewal and registration < renewal))
            ),
            updated_at=self._fetched_at or datetime.now(timezone.utc),
            source=self.source,
        )
