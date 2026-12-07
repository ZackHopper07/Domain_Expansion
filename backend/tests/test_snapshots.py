"""Daily price collection: saving snapshots, skipping repeats, and feeding the history chart."""

from datetime import date, datetime, timezone

import pytest

from app.db import SessionLocal
from app.providers.demo import DemoAvailability, demo_registrars
from app.providers.price_list import ListPrice
from app.providers.registry import Providers
from app.services.snapshots import collect_snapshot, seconds_until

pytestmark = pytest.mark.asyncio

FETCHED = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)


class FakeListRegistrar:
    """Stands in for Porkbun/NameSilo/Dynadot: a price list already in memory (or not loaded yet)."""

    def __init__(self, name, prices):
        self.name, self.source, self.website = name, name.lower(), None
        self._prices = prices

    def snapshot(self):
        return (dict(self._prices), FETCHED) if self._prices is not None else None


CHEAP = FakeListRegistrar("CheapReg", {
    "xyz": ListPrice(2.04, 14.21, 14.21),
    "com": ListPrice(11.62, 11.62, 11.62),
    "nothing": ListPrice(None, None, None),  # no prices at all: not saved
})
PRICEY = FakeListRegistrar("PriceyReg", {"xyz": ListPrice(2.79, 17.29, 14.75)})
NOT_LOADED = FakeListRegistrar("SlowReg", None)


def providers(*registrars):
    return Providers(availability=DemoAvailability(), registrars=list(registrars))


async def test_saves_every_extension_once_per_day(client):
    p = providers(CHEAP, PRICEY, NOT_LOADED, *demo_registrars())
    day = date(2026, 12, 7)

    first = await collect_snapshot(SessionLocal, p, day)
    assert first == {"CheapReg": 2, "PriceyReg": 1, "SlowReg": 0}  # demo registrars aren't saved

    again = await collect_snapshot(SessionLocal, p, day)
    assert again == {"CheapReg": 0, "PriceyReg": 0, "SlowReg": 0}  # already saved today

    next_day = await collect_snapshot(SessionLocal, p, date(2026, 12, 8))
    assert next_day["CheapReg"] == 2


async def test_history_chart_uses_snapshots(client):
    today = datetime.now(timezone.utc).date()
    await collect_snapshot(SessionLocal, providers(CHEAP, PRICEY), today)

    body = (await client.get("/api/price-history/anything.xyz")).json()
    assert body["tld"] == "xyz"
    assert body["source"] == "live"
    # Lowest first-year price across registrars this month: CheapReg's 2.04, not PriceyReg's 2.79
    assert body["points"] == [{"date": f"{today:%Y-%m}-01T00:00:00Z", "price": 2.04}]


async def test_health_reports_last_snapshot_day(client):
    assert (await client.get("/api/health")).json()["last_price_snapshot"] is None

    await collect_snapshot(SessionLocal, providers(CHEAP), date(2026, 12, 7))
    assert (await client.get("/api/health")).json()["last_price_snapshot"] == "2026-12-07"


@pytest.mark.parametrize(
    ("now", "hour", "expected_hours"),
    [
        (datetime(2026, 12, 7, 0, 0, tzinfo=timezone.utc), 1, 1),  # later today
        (datetime(2026, 12, 7, 1, 0, tzinfo=timezone.utc), 1, 24),  # exactly now -> tomorrow
        (datetime(2026, 12, 7, 23, 0, tzinfo=timezone.utc), 1, 2),  # tomorrow
    ],
)
async def test_seconds_until_next_run(now, hour, expected_hours):
    assert seconds_until(hour, now) == expected_hours * 3600


async def test_real_registrars_offer_snapshots():
    # Porkbun, NameSilo and Dynadot all share PriceListRegistrar, which provides snapshot().
    from app.providers.porkbun import PorkbunAdapter

    adapter = PorkbunAdapter()
    try:
        assert adapter.snapshot() is None  # nothing downloaded yet
    finally:
        await adapter.aclose()
