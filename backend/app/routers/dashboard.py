from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import PersonalSearch, PriceAlert, SavedDomain, Search
from app.providers.registry import get_providers
from app.routers.auth import current_user, profile, protect
from app.routers.domains import parse_or_422
from app.services.alerts import registration_prices

router = APIRouter(prefix="/api/auth", tags=["dashboard"], dependencies=[Depends(protect)])


def member(user=Depends(current_user)):
    if not user:
        raise HTTPException(401, "Your session has expired. Please log in again.")
    return user


def timestamp(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


@router.get("/dashboard")
async def dashboard(user=Depends(member), db: AsyncSession = Depends(get_session)):
    saved = await db.scalars(select(SavedDomain).where(SavedDomain.user_id == user.id)
                             .order_by(SavedDomain.saved_at.desc()))
    history = await db.scalars(select(Search).join(PersonalSearch).where(PersonalSearch.user_id == user.id)
                               .order_by(Search.id.desc()).limit(50))
    alerts = await db.scalars(select(PriceAlert).where(PriceAlert.user_id == user.id)
                              .order_by(PriceAlert.id.desc()).limit(100))
    return {
        "user": profile(user),
        "saved": [{"domain": s.domain, "watching": s.watching, "at": timestamp(s.saved_at)} for s in saved],
        "history": [{"domain": h.domain, "status": h.status, "at": timestamp(h.searched_at)} for h in history],
        "alerts": [{"id": a.id, "domain": a.domain, "registrar": a.registrar, "previous": float(a.previous),
                    "current": float(a.current), "at": timestamp(a.created_at), "seen": a.seen} for a in alerts],
    }


class ProfileEdit(BaseModel):
    name: str


@router.post("/profile")
async def edit(body: ProfileEdit, user=Depends(member), db: AsyncSession = Depends(get_session)):
    name = body.name.strip()
    if not 1 <= len(name) <= 100:
        raise HTTPException(422, "Enter a name of up to 100 characters.")
    user.name = name
    await db.commit()
    return profile(user)


class SaveEdit(BaseModel):
    domain: str
    saved: bool
    watching: bool | None = None


@router.post("/saved")
async def save(body: SaveEdit, user=Depends(member), db: AsyncSession = Depends(get_session),
               providers=Depends(get_providers)):
    parsed = parse_or_422(body.domain)
    key = (user.id, parsed.domain)
    entry = await db.get(SavedDomain, key, with_for_update=True)
    if not body.saved:
        if entry:
            await db.delete(entry)
    else:
        if not entry:
            entry = SavedDomain(user_id=user.id, domain=parsed.domain, tld=parsed.tld, watching=False, prices={})
            db.add(entry)
        if body.watching is not None and entry.watching != body.watching:
            entry.watching = body.watching
            entry.prices = registration_prices(providers, parsed.tld) if entry.watching else {}
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Your saved domains changed. Refresh and try again.") from None
    return {"ok": True}


@router.post("/history/clear")
async def clear(user=Depends(member), db: AsyncSession = Depends(get_session)):
    await db.execute(delete(PersonalSearch).where(PersonalSearch.user_id == user.id))
    await db.commit()
    return {"ok": True}


@router.post("/alerts/read")
async def read(user=Depends(member), db: AsyncSession = Depends(get_session)):
    await db.execute(update(PriceAlert).where(PriceAlert.user_id == user.id).values(seen=True))
    await db.commit()
    return {"ok": True}
