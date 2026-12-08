"""Security checks (spec §12, §13): bad input, other websites, and secrets."""

import pytest

pytestmark = pytest.mark.asyncio

FAKE_SECRET = "sk-test-secret-should-never-appear-123456"


@pytest.mark.parametrize(
    "attack",
    [
        "' OR 1=1 --.com",  # SQL injection style
        "<script>alert(1)</script>.com",  # script injection
        "../../etc/passwd",  # path traversal
        "example.com; rm -rf /",  # shell injection style
        "%00null.com",  # encoded null byte
        "a" * 301,  # longer than any domain can be
    ],
)
async def test_hostile_input_is_rejected_with_a_plain_message(client, attack):
    res = await client.post("/api/domains/search", json={"domain": attack})
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "Traceback" not in detail and "sqlalchemy" not in detail.lower()


@pytest.mark.parametrize("path", ["/api/domains/..%2f..%2fetc%2fpasswd", "/api/price-history/%3Cscript%3E.com"])
async def test_hostile_paths_never_cause_a_server_error(client, path):
    res = await client.get(path)
    assert res.status_code in (404, 422)


async def test_other_websites_cannot_call_the_api(client):
    res = await client.options(
        "/api/domains/search",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in res.headers


async def test_only_reading_and_searching_are_allowed(client):
    for method in ("DELETE", "PUT", "PATCH"):
        res = await client.request(method, "/api/domains/search", json={"domain": "google.com"})
        assert res.status_code == 405, method


async def test_api_keys_never_appear_in_responses(client, monkeypatch):
    from app.config import get_settings
    from app.services.ai_names import get_ai_generator

    for name in ("AI_API_KEY", "NAMESILO_API_KEY", "DYNADOT_API_KEY"):
        monkeypatch.setenv(name, FAKE_SECRET)
    get_settings.cache_clear()
    get_ai_generator.cache_clear()
    try:
        bodies = [
            (await client.get("/api/health")).text,
            (await client.post("/api/domains/search", json={"domain": "google.com"})).text,
            (await client.post("/api/domains/search", json={"domain": "bad domain"})).text,
            (await client.get("/openapi.json")).text,
        ]
    finally:
        get_settings.cache_clear()
        ai = get_ai_generator()
        get_ai_generator.cache_clear()
        if ai:
            await ai.aclose()
    for body in bodies:
        assert FAKE_SECRET not in body
