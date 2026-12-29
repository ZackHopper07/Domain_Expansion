"""Compare each registrar's live USD list price to its own previous observation."""
from decimal import Decimal

from sqlalchemy import select

from app.models import PriceAlert, SavedDomain


def registration_prices(providers, tld):
    prices = {}
    for registrar in providers.registrars:
        if registrar.source == "demo" or not hasattr(registrar, "snapshot"):
            continue
        snapshot = registrar.snapshot()
        entry = snapshot[0].get(tld) if snapshot else None
        if entry and entry.registration and entry.registration > 0:
            prices[registrar.name] = str(Decimal(str(entry.registration)).quantize(Decimal("0.01")))
    return prices


async def check_alerts(sessions, providers):
    async with sessions() as db:
        watches = await db.scalars(select(SavedDomain).where(SavedDomain.watching).with_for_update())
        by_extension = {}
        for watch in watches:
            if watch.tld not in by_extension:
                by_extension[watch.tld] = registration_prices(providers, watch.tld)
            prices = by_extension[watch.tld]
            for registrar, price in prices.items():
                previous = watch.prices.get(registrar)
                if previous and Decimal(price) < Decimal(previous):
                    db.add(PriceAlert(user_id=watch.user_id, domain=watch.domain, registrar=registrar,
                                      previous=Decimal(previous), current=Decimal(price)))
            # A missing quote must not erase the last known comparison point.
            watch.prices = {**watch.prices, **prices}
        await db.commit()
