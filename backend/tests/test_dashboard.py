from app.db import SessionLocal
from app.main import app
from app.providers.price_list import ListPrice
from app.providers.registry import get_providers
from app.services.snapshots import collect_snapshot
from tests.test_auth import SIGNUP, HEADERS
from tests.test_snapshots import FakeListRegistrar, providers


async def test_personal_data(client):
    client.base_url = "https://test"
    client.headers.update(HEADERS)
    for path in ["profile", "saved", "history/clear", "alerts/read"]:
        assert (await client.post("/api/auth/" + path, json={})).status_code == 401
    dashboard = "/api/auth/dashboard"
    assert (await client.get(dashboard)).status_code == 401
    await client.post("/api/domains/search", json={"domain": "anonymous.com"})
    await client.post("/api/auth/signup", json=SIGNUP)
    assert (await client.get(dashboard)).json()["history"] == []
    assert (await client.post("/api/auth/profile", json={"name": " "})).status_code == 422
    assert (await client.post("/api/auth/profile", json={"name": " Bea "})).json()["name"] == "Bea"
    await client.post("/api/domains/search", json={"domain": "example.com"})
    save = {"domain": "EXAMPLE.COM", "saved": True}
    for _ in range(2):
        assert (await client.post("/api/auth/saved", json=save)).is_success
    data = (await client.get(dashboard)).json()
    assert data["user"]["name"] == "Bea"
    assert len(data["saved"]) == 1 and data["saved"][0]["domain"] == "example.com"
    assert [item["domain"] for item in data["history"]] == ["example.com"]
    await client.post("/api/auth/signup", json={**SIGNUP, "email": "two@example.org"})
    other = (await client.get(dashboard)).json()
    assert other["history"] == other["saved"] == other["alerts"] == []
    await client.post("/api/auth/saved", json={**save, "saved": False})
    await client.post("/api/auth/history/clear")
    await client.post("/api/auth/login", json=SIGNUP)
    data = (await client.get(dashboard)).json()
    assert len(data["history"]) == len(data["saved"]) == 1
    await client.post("/api/auth/history/clear")
    await client.post("/api/auth/saved", json={**save, "saved": False})
    data = (await client.get(dashboard)).json()
    assert data["history"] == data["saved"] == []


async def test_price_drop(client):
    client.base_url = "https://test"
    client.headers.update(HEADERS)
    await client.post("/api/auth/signup", json=SIGNUP)
    registrar = FakeListRegistrar("TestReg", {"com": ListPrice(10, 15, 15)})
    sources = providers(registrar)
    watch = {"domain": "example.com", "saved": True, "watching": True}
    app.dependency_overrides[get_providers] = lambda: sources
    try:
        assert (await client.post("/api/auth/saved", json=watch)).is_success
        for amount in [None, 8, 8, 11, 9]:
            registrar._prices["com"] = ListPrice(amount, 15, 15)
            await collect_snapshot(SessionLocal, sources)
        dashboard = "/api/auth/dashboard"
        alerts = (await client.get(dashboard)).json()["alerts"]
        assert [(a["previous"], a["current"]) for a in alerts] == [(11, 9), (10, 8)]
        assert not alerts[0]["seen"]
        await client.post("/api/auth/alerts/read")
        await client.post("/api/auth/saved", json={**watch, "watching": False})
        registrar._prices["com"] = ListPrice(5, 15, 15)
        await collect_snapshot(SessionLocal, sources)
        alerts = (await client.get(dashboard)).json()["alerts"]
        assert len(alerts) == 2 and all(a["seen"] for a in alerts)
    finally:
        app.dependency_overrides.pop(get_providers)
