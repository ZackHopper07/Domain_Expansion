"""Saves search results to PostgreSQL.

Saving is best-effort: if the database is down, users still get their
search results and the failure is logged.
"""

import logging
import time
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain_utils import ParsedDomain
from app.models import Domain, DomainPrice, PersonalSearch, PriceHistory, Recommendation, Registrar, Search, UserSession, utcnow
from app.providers.base import Offer
from app.services.lookup import LookupResult

log = logging.getLogger(__name__)


def _money(value: float | None) -> Decimal | None:
    return None if value is None else Decimal(str(value))


async def _get_registrar(session: AsyncSession, offer: Offer) -> Registrar:
    registrar = await session.scalar(select(Registrar).where(Registrar.name == offer.registrar))
    if registrar is None:
        registrar = Registrar(name=offer.registrar, source=offer.source)
        session.add(registrar)
        await session.flush()
    return registrar


async def save_search(session: AsyncSession, term: str, domain: ParsedDomain, result: LookupResult,
                      digest: str | None = None) -> None:
    for attempt in (1, 2):
        try:
            await _save_search_once(session, term, domain, result, digest)
            return
        except IntegrityError:
            # Two searches for the same new domain (or registrar) at the same moment: the other one
            # saved it first. Roll back and try once more; the second attempt finds and updates its row.
            await session.rollback()
            if attempt == 2:
                log.exception("Couldn't save search for %s after a retry", domain.domain)
        except Exception:
            await session.rollback()
            log.exception("Couldn't save search for %s", domain.domain)
            return


async def _save_search_once(session: AsyncSession, term: str, domain: ParsedDomain, result: LookupResult,
                            digest: str | None) -> None:
    now = utcnow()
    row = await session.scalar(select(Domain).where(Domain.name == domain.domain))
    if row is None:
        row = Domain(name=domain.domain, label=domain.label, tld=domain.tld, status=result.status, checked_at=now)
        session.add(row)
        await session.flush()
    else:
        row.status = result.status
        row.checked_at = now

    for offer in result.offers:
        registrar = await _get_registrar(session, offer)
        values = dict(
            registration_price=_money(offer.registration_price),
            renewal_price=_money(offer.renewal_price),
            transfer_price=_money(offer.transfer_price),
            currency=offer.currency,
        )

        latest = await session.scalar(
            select(DomainPrice).where(DomainPrice.domain_id == row.id, DomainPrice.registrar_id == registrar.id)
        )
        if latest is None:
            latest = DomainPrice(domain_id=row.id, registrar_id=registrar.id)
            session.add(latest)
        for key, value in values.items():
            setattr(latest, key, value)
        latest.is_promotional = offer.is_promotional
        latest.updated_at = offer.updated_at

        session.add(
            PriceHistory(
                domain_id=row.id,
                registrar_id=registrar.id,
                tld=domain.tld,
                source=offer.source,
                recorded_at=now,
                **values,
            )
        )

    search = Search(
        term=term[:300],
        domain=domain.domain,
        status=result.status,
        offer_count=len(result.offers),
        error_count=len(result.errors),
        searched_at=now,
    )
    session.add(search)
    if digest:
        user_id = await session.scalar(select(UserSession.user_id).where(
            UserSession.digest == digest, UserSession.expires > int(time.time())
        ))
        if user_id is not None:
            await session.flush()
            session.add(PersonalSearch(user_id=user_id, search_id=search.id))
    await session.commit()


async def save_recommendation(session: AsyncSession, requested: str, suggestions: list[dict], method: str) -> None:
    try:
        session.add(Recommendation(requested_domain=requested, suggestions=suggestions, method=method))
        await session.commit()
    except Exception:
        await session.rollback()
        log.exception("Couldn't save recommendations for %s", requested)
