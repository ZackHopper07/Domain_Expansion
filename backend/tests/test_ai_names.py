"""AI name ideas, tested with a fake AI (no real API calls, no key, no cost)."""

from types import SimpleNamespace

import anthropic
import pytest

from app.domain_utils import parse_domain
from app.providers.registry import get_providers
from app.services.ai_names import AiNameGenerator, Idea, Ideas
from app.services.recommendations import suggest

pytestmark = pytest.mark.asyncio

ORIGINAL = parse_domain("google.com")


def fake_reply(ideas, stop_reason="end_turn"):
    parsed = Ideas(ideas=[Idea(domain=d, reason=r) for d, r in ideas]) if ideas is not None else None
    return SimpleNamespace(stop_reason=stop_reason, parsed_output=parsed)


def generator_returning(reply_or_error):
    gen = AiNameGenerator(api_key="test-key-not-real", model="test-model")
    calls = []

    async def fake_ask(domain):
        calls.append(domain.domain)
        if isinstance(reply_or_error, Exception):
            raise reply_or_error
        return reply_or_error

    gen._ask = fake_ask
    return gen, calls


async def test_ideas_are_cleaned_before_use():
    gen, _ = generator_returning(fake_reply([
        ("GoogleHQ.com", "Adds hq   at the end"),  # normalized and whitespace tidied
        ("google.com", "the original"),  # dropped: same as the search
        ("googlehq.com", "duplicate"),  # dropped: already listed
        ("shop.google.com", "subdomain"),  # dropped: can't be registered
        ("not a domain", "junk"),  # dropped: invalid
        ("google.zzzz", "fake extension"),  # dropped: not a real extension
        ("trygoogle.app", ""),  # kept, with a default reason
    ]))
    ideas = await gen.ideas(ORIGINAL)
    assert [(d.domain, r) for d, r in ideas] == [
        ("googlehq.com", "Adds hq at the end"),
        ("trygoogle.app", "AI suggestion"),
    ]


async def test_ideas_are_cached_per_domain():
    gen, calls = generator_returning(fake_reply([("googlehq.com", "Adds hq")]))
    await gen.ideas(ORIGINAL)
    await gen.ideas(ORIGINAL)
    assert calls == ["google.com"]


@pytest.mark.parametrize(
    "reply",
    [
        fake_reply(None, stop_reason="refusal"),  # the AI declined
        fake_reply(None, stop_reason="max_tokens"),  # no usable output
        fake_reply([("not a domain", "junk")]),  # nothing valid left after cleaning
        TimeoutError(),
        anthropic.APIConnectionError(request=None),
    ],
)
async def test_ai_problems_mean_no_ideas(reply):
    gen, _ = generator_returning(reply)
    assert await gen.ideas(ORIGINAL) is None


async def test_suggest_uses_ai_ideas_and_only_shows_available_ones():
    providers = get_providers()  # demo availability and prices in tests
    ideas = [(f"brewbean{i}xq.com", f"Idea {i}") for i in range(10)]
    gen, _ = generator_returning(fake_reply(ideas))

    suggestions, method = await suggest(providers, parse_domain("brewbean.com"), gen)
    assert method == "ai"
    assert 0 < len(suggestions) <= 6
    for s in suggestions:
        assert s["status"] == "available"
        assert s["domain"] in {d for d, _ in ideas}


async def test_suggest_falls_back_to_rules_without_ai_or_when_ai_fails():
    providers = get_providers()
    suggestions, method = await suggest(providers, parse_domain("brewbean.com"), None)
    assert method == "rules" and suggestions

    gen, _ = generator_returning(TimeoutError())
    suggestions, method = await suggest(providers, parse_domain("brewbean.com"), gen)
    assert method == "rules" and suggestions


async def test_suggest_falls_back_to_rules_when_every_ai_idea_is_taken():
    providers = get_providers()
    # In demo data these names are all "registered" on popular extensions.
    gen, _ = generator_returning(fake_reply([("google.com", "x"), ("facebook.com", "y"), ("amazon.com", "z")]))
    suggestions, method = await suggest(providers, parse_domain("brewbean.com"), gen)
    assert method == "rules"


async def test_endpoint_reports_where_ideas_came_from(client):
    body = (await client.post("/api/recommendations", json={"domain": "google.com"})).json()
    assert body["method"] == "rules"  # no AI key in tests
