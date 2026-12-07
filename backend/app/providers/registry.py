"""Picks which data sources to use, based on the AVAILABILITY and PROVIDERS settings."""

from dataclasses import dataclass
from functools import lru_cache

from app.config import get_settings
from app.providers.base import AvailabilityChecker, RegistrarAdapter
import asyncio
import logging

from app.providers.demo import DemoAvailability, demo_registrars
from app.providers.dynadot import DynadotAdapter
from app.providers.namesilo import NameSiloAdapter
from app.providers.porkbun import PorkbunAdapter
from app.providers.rdap import RdapAvailability

log = logging.getLogger(__name__)


@dataclass
class Providers:
    availability: AvailabilityChecker
    registrars: list[RegistrarAdapter]

    @property
    def prices_are_demo(self) -> bool:
        return any(r.source == "demo" for r in self.registrars)

    @property
    def availability_source(self) -> str:
        return self.availability.name

    async def warm_up(self) -> None:
        """Load registrars' price lists in the background, so the first search isn't the slow one."""
        await asyncio.gather(*(r.warm_up() for r in self.registrars if hasattr(r, "warm_up")))

    async def aclose(self) -> None:
        for source in (self.availability, *self.registrars):
            close = getattr(source, "aclose", None)
            if close:
                await close()


@lru_cache
def get_providers() -> Providers:
    settings = get_settings()

    if settings.availability == "rdap":
        availability: AvailabilityChecker = RdapAvailability(timeout=settings.provider_timeout_seconds)
    elif settings.availability == "demo":
        availability = DemoAvailability()
    else:
        raise ValueError(f"Unknown AVAILABILITY setting '{settings.availability}'. Use 'rdap' or 'demo'.")

    registrars: list[RegistrarAdapter] = []
    for name in settings.provider_list:
        if name == "demo":
            registrars.extend(demo_registrars())
        elif name == "porkbun":
            registrars.append(PorkbunAdapter())
        elif name == "namesilo":
            if settings.namesilo_api_key:
                registrars.append(NameSiloAdapter(settings.namesilo_api_key.strip()))
            else:
                log.warning("Skipping NameSilo: NAMESILO_API_KEY isn't set in backend/.env")
        elif name == "dynadot":
            if settings.dynadot_api_key:
                registrars.append(DynadotAdapter(settings.dynadot_api_key.strip()))
            else:
                log.warning("Skipping Dynadot: DYNADOT_API_KEY isn't set in backend/.env")
        # More registrars go here, one adapter each.
        else:
            raise ValueError(f"Unknown provider '{name}' in PROVIDERS setting.")

    if not registrars:
        raise ValueError("PROVIDERS must include at least one registrar.")

    return Providers(availability=availability, registrars=registrars)
