"""Price history built from prices we've actually recorded. Nothing is invented:
if we haven't saved enough prices yet, the list is short or empty."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PriceHistory, TldPriceSnapshot


async def monthly_lowest_registration(session: AsyncSession, tld: str, months: int = 12) -> tuple[list[dict], set[str]]:
    since = datetime.now(timezone.utc) - timedelta(days=31 * months)
    rows = await session.execute(
        select(PriceHistory.recorded_at, PriceHistory.registration_price, PriceHistory.source).where(
            PriceHistory.tld == tld,
            PriceHistory.registration_price.is_not(None),
            PriceHistory.currency == "USD",
            PriceHistory.recorded_at >= since,
        )
    )

    # Daily snapshots of every registrar's full price list (see services/snapshots.py).
    snapshot_rows = await session.execute(
        select(TldPriceSnapshot.collected_on, TldPriceSnapshot.registration_price, TldPriceSnapshot.source).where(
            TldPriceSnapshot.tld == tld,
            TldPriceSnapshot.registration_price.is_not(None),
            TldPriceSnapshot.currency == "USD",
            TldPriceSnapshot.collected_on >= since.date(),
        )
    )

    lowest: dict[datetime, float] = {}
    sources: set[str] = set()

    def add(day, price, source):
        month = datetime(day.year, day.month, 1, tzinfo=timezone.utc)
        value = float(price)
        if month not in lowest or value < lowest[month]:
            lowest[month] = value
        sources.add(source)

    for recorded_at, price, source in rows:  # prices saved during searches
        add(recorded_at, price, source)
    for collected_on, price, source in snapshot_rows:
        add(collected_on, price, source)

    points = [{"date": m, "price": round(p, 2)} for m, p in sorted(lowest.items())]
    return points, sources
