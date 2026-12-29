"""Daily price collection.

Once a day, every registrar's full price list (the copy already in memory) is
saved to the tld_price_snapshots table. The price-history chart is built from
these rows, so history grows for every extension, not only searched ones.

Safe to run more than once a day: a registrar that already has today's
snapshot is skipped, and the table itself allows only one row per registrar,
extension and day.
"""

import asyncio
import logging
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models import Registrar, TldPriceSnapshot
from app.providers.registry import Providers
from app.services.alerts import check_alerts

log = logging.getLogger(__name__)

WAIT_FOR_PRICE_LISTS_SECONDS = 180  # how long to wait after startup for registrars' lists to download


def _money(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


async def _registrar_row(session: AsyncSession, name: str, source: str, website: str | None) -> Registrar:
    row = await session.scalar(select(Registrar).where(Registrar.name == name))
    if row is None:
        row = Registrar(name=name, source=source, website=website)
        session.add(row)
        await session.flush()
    return row


async def collect_snapshot(
    sessions: async_sessionmaker[AsyncSession], providers: Providers, day: date | None = None
) -> dict[str, int]:
    """Save today's prices for every registrar that has a list loaded.

    Returns {registrar name: rows saved}; 0 means it was skipped (already saved, or no list yet).
    """
    day = day or datetime.now(timezone.utc).date()
    saved: dict[str, int] = {}

    for registrar in providers.registrars:
        snapshot = getattr(registrar, "snapshot", None)
        if snapshot is None or registrar.source == "demo":
            continue  # only registrars with a real price list
        current = snapshot()
        if current is None:
            log.warning("No %s price list loaded yet; skipping today's snapshot for it", registrar.name)
            saved[registrar.name] = 0
            continue
        prices, fetched_at = current

        async with sessions() as session:
            try:
                row = await _registrar_row(session, registrar.name, registrar.source, registrar.website)
                already = await session.scalar(
                    select(func.count())
                    .select_from(TldPriceSnapshot)
                    .where(TldPriceSnapshot.registrar_id == row.id, TldPriceSnapshot.collected_on == day)
                )
                if already:
                    saved[registrar.name] = 0
                    continue

                rows = [
                    TldPriceSnapshot(
                        registrar_id=row.id,
                        tld=tld,
                        collected_on=day,
                        registration_price=_money(p.registration or None),
                        renewal_price=_money(p.renewal or None),
                        transfer_price=_money(p.transfer),
                        currency="USD",
                        source=registrar.source,
                        fetched_at=fetched_at,
                    )
                    for tld, p in prices.items()
                    if p.registration or p.renewal or p.transfer is not None
                ]
                session.add_all(rows)
                await session.commit()
                saved[registrar.name] = len(rows)
            except Exception:
                await session.rollback()
                log.exception("Couldn't save today's %s price snapshot", registrar.name)
                saved[registrar.name] = 0

    log.info("Daily price snapshot for %s: %s", day, saved)
    await check_alerts(sessions, providers)
    return saved


def seconds_until(hour_utc: int, now: datetime | None = None) -> float:
    """Seconds from now until the next HH:00 UTC."""
    now = now or datetime.now(timezone.utc)
    next_run = datetime.combine(now.date(), time(hour_utc % 24), tzinfo=timezone.utc)
    if next_run <= now:
        next_run += timedelta(days=1)
    return (next_run - now).total_seconds()


async def _wait_for_price_lists(providers: Providers) -> None:
    for _ in range(WAIT_FOR_PRICE_LISTS_SECONDS // 5):
        lists = [r.snapshot() for r in providers.registrars if hasattr(r, "snapshot") and r.source != "demo"]
        if all(lists):
            return
        await asyncio.sleep(5)


async def run_daily(sessions: async_sessionmaker[AsyncSession], providers: Providers, hour_utc: int) -> None:
    """Background loop: save today's snapshot soon after startup (if missing), then once a day."""
    await _wait_for_price_lists(providers)
    first = True
    while True:
        try:
            if not first:
                await providers.warm_up()
            first = False
            await collect_snapshot(sessions, providers)
        except Exception:  # never let the loop die; try again tomorrow
            log.exception("Daily price snapshot failed")
        await asyncio.sleep(seconds_until(hour_utc))


async def last_snapshot_day(session: AsyncSession) -> date | None:
    return await session.scalar(select(func.max(TldPriceSnapshot.collected_on)))
