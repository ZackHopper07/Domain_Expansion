"""AI-generated name ideas (spec Phase 6).

The model only *suggests* names. Every idea is then checked by the real
availability lookup and priced from the real registrar lists before anyone
sees it (see services/recommendations.py), so the model is never trusted on
availability or price.

If the AI isn't configured, times out, fails or declines, this returns None
and the caller falls back to the rule-based ideas, so suggestions never break.
"""

import asyncio
import logging
import time
from functools import lru_cache

import anthropic
from pydantic import BaseModel, Field

from app.config import get_settings
from app.domain_utils import InvalidDomain, ParsedDomain, parse_domain

log = logging.getLogger(__name__)

IDEA_COUNT = 15
CACHE_TTL_SECONDS = 60 * 60  # the same search within an hour reuses the ideas instead of a new AI call

# Extensions our availability check and registrars handle well. .io, .co and .me are
# left out on purpose: their registries don't offer RDAP, so we could never confirm them.
SUGGESTED_EXTENSIONS = "com, net, org, app, dev, ai, xyz, tech, online, store, site, shop, studio, io"

SYSTEM_PROMPT = f"""You suggest alternative domain names for a domain price comparison website.
The user searched for a domain that is taken. Suggest names they could register instead.

Good suggestions:
- keep the spirit and main word of the original, so the brand still makes sense
- are short, easy to spell and say out loud, with no hyphens or numbers unless the original had them
- mix approaches: a short prefix or suffix (get, try, hq, app, hub), a close synonym, or the same name on another extension
- use these extensions: {SUGGESTED_EXTENSIONS}

For each idea give a reason of at most 8 plain words that a non-technical user understands, for example "Adds \\"hq\\" at the end" or "Same name on .app".
Return exactly {IDEA_COUNT} different ideas, none of them the original domain."""


class Idea(BaseModel):
    domain: str = Field(description="A full domain name, e.g. brewbeanhq.com")
    reason: str = Field(description="Why it's a good alternative, at most 8 words")


class Ideas(BaseModel):
    ideas: list[Idea]


class AiNameGenerator:
    def __init__(self, api_key: str, model: str, timeout_seconds: float = 20.0):
        self._client = anthropic.AsyncAnthropic(api_key=api_key, timeout=timeout_seconds, max_retries=1)
        self._model = model
        self._timeout = timeout_seconds
        self._cache: dict[str, tuple[float, list[tuple[ParsedDomain, str]]]] = {}

    async def aclose(self) -> None:
        await self._client.close()

    async def ideas(self, domain: ParsedDomain) -> list[tuple[ParsedDomain, str]] | None:
        """Up to IDEA_COUNT valid (domain, reason) ideas, or None if the AI couldn't help."""
        cached = self._cache.get(domain.domain)
        if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
            return cached[1]

        try:
            response = await asyncio.wait_for(self._ask(domain), self._timeout + 5)
        except TimeoutError:
            log.warning("AI name ideas timed out for %s; using rule-based ideas", domain.domain)
            return None
        except anthropic.AuthenticationError:
            log.error("AI name ideas: the API key was rejected; check AI_API_KEY in backend/.env")
            return None
        except anthropic.RateLimitError:
            log.warning("AI name ideas: rate limited; using rule-based ideas")
            return None
        except anthropic.APIStatusError as err:
            log.warning("AI name ideas failed (HTTP %s); using rule-based ideas", err.status_code)
            return None
        except anthropic.APIConnectionError:
            log.warning("AI name ideas: couldn't reach the AI service; using rule-based ideas")
            return None

        if response.stop_reason == "refusal" or response.parsed_output is None:
            log.info("AI declined or returned no ideas for %s (stop_reason=%s)", domain.domain, response.stop_reason)
            return None

        ideas = self._clean(domain, response.parsed_output.ideas)
        if not ideas:
            return None
        self._cache[domain.domain] = (time.monotonic(), ideas)
        return ideas

    async def _ask(self, domain: ParsedDomain):
        return await self._client.beta.messages.parse(
            model=self._model,
            max_tokens=4000,
            # Brainstorming short names doesn't need deep reasoning; low effort keeps it fast and cheap.
            output_config={"effort": "low"},
            # If this model declines a request, the API retries it on a suitable fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": f"The domain {domain.domain} is taken. Suggest alternatives."}],
            output_format=Ideas,
        )

    @staticmethod
    def _clean(original: ParsedDomain, ideas: list[Idea]) -> list[tuple[ParsedDomain, str]]:
        """Keep only real, registrable, distinct names. The model's text is never trusted as-is."""
        seen = {original.domain}
        cleaned = []
        for idea in ideas:
            try:
                parsed = parse_domain(idea.domain)
            except InvalidDomain:
                continue
            if parsed.domain in seen:
                continue
            seen.add(parsed.domain)
            reason = " ".join(idea.reason.split())[:80] or "AI suggestion"
            cleaned.append((parsed, reason))
            if len(cleaned) == IDEA_COUNT:
                break
        return cleaned


@lru_cache
def get_ai_generator() -> AiNameGenerator | None:
    """The shared AI generator, or None when no AI key is set (rule-based ideas are used then)."""
    settings = get_settings()
    if not settings.ai_api_key.strip():
        log.info("No AI_API_KEY set; alternative names use simple rules")
        return None
    return AiNameGenerator(settings.ai_api_key.strip(), settings.ai_model, settings.ai_timeout_seconds)
