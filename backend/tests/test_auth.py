from sqlalchemy import select, update

from app.db import SessionLocal
from app.models import User, UserSession

SIGNUP = {"name": " Ada ", "email": "Ada@example.org", "password": "Example!456"}
LOGIN = {"email": "ada@example.org", "password": SIGNUP["password"]}
HEADERS = {"X-PMD-Auth": "1"}


async def test_account_lifecycle(client):
    client.base_url = "https://test"
    client.headers.update(HEADERS)
    assert (await client.get("/api/auth/me")).json() is None
    result = await client.post("/api/auth/signup", json=SIGNUP)
    assert result.status_code == 201
    assert result.json() == {"id": result.json()["id"], "name": "Ada", "email": LOGIN["email"]}
    assert all(flag in result.headers["set-cookie"] for flag in ("Secure", "HttpOnly", "SameSite=lax"))
    token = client.cookies["pmd_session"]
    async with SessionLocal() as db:
        assert LOGIN["password"] not in await db.scalar(select(User.password_hash))
        assert token != await db.scalar(select(UserSession.digest))
    assert (await client.get("/api/auth/me")).json() == result.json()
    assert (await client.post("/api/auth/signup", json={**SIGNUP, **LOGIN})).status_code == 409
    assert (await client.post("/api/auth/logout")).status_code == 200
    assert "pmd_session" not in client.cookies
    assert (await client.get("/api/auth/me", headers={"Cookie": f"pmd_session={token}"})).json() is None
    for field in ({"password": "Wrong!!123"}, {"email": "other@example.org"}):
        failed = await client.post("/api/auth/login", json={**LOGIN, **field})
        assert failed.status_code == 401
        assert failed.json() == {"detail": "Incorrect email or password."}
    assert (await client.post("/api/auth/login", json=LOGIN)).json() == result.json()
    assert client.cookies["pmd_session"] != token
    assert (await client.get("/api/auth/me")).json() == result.json()
    async with SessionLocal() as db:
        await db.execute(update(UserSession).values(expires=0))
        await db.commit()
    assert (await client.get("/api/auth/me")).json() is None


async def test_signup_validation(client):
    assert (await client.post("/api/auth/signup", json=SIGNUP)).status_code == 403
    for field in ({"name": " "}, {"email": "invalid"}, {"password": "weak"}, {"password": "A!" * 150}):
        response = await client.post("/api/auth/signup", headers=HEADERS, json={**SIGNUP, **field})
        assert response.status_code == 422
    assert (await client.get("/api/auth/me")).json() is None


async def test_local_browser(client):
    client.base_url = "http://localhost:8000"
    origin = "http://localhost:5173"
    preflight = await client.options("/api/auth/signup", headers={
        "Origin": origin, "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type,x-pmd-auth",
    })
    assert preflight.headers["access-control-allow-origin"] == origin
    assert preflight.headers["access-control-allow-credentials"] == "true"
    assert (await client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP)).status_code == 201
    assert (await client.get("/api/auth/me")).json()["name"] == "Ada"
