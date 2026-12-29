import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import SessionLocal, create_tables
from app.providers.registry import get_providers
from app.routers import auth, dashboard, domains, health, history, recommendations
from app.services.ai_names import get_ai_generator
from app.services.snapshots import run_daily

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("pricemydomain")
# httpx logs each request's full URL, and some registrar APIs take the API key in the URL.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    providers = get_providers()  # fail fast on a bad PROVIDERS setting
    warm_up = asyncio.create_task(providers.warm_up())  # don't hold up startup
    try:
        await create_tables()
    except Exception:
        # Keep serving searches; /api/health reports the database as unavailable.
        log.exception("Couldn't reach the database at startup")

    settings = get_settings()
    snapshots = None
    if settings.price_snapshots:
        snapshots = asyncio.create_task(run_daily(SessionLocal, providers, settings.price_snapshot_hour_utc))
    yield
    if snapshots:
        snapshots.cancel()
    warm_up.cancel()
    await providers.aclose()
    ai = get_ai_generator()
    if ai:
        await ai.aclose()


app = FastAPI(
    title="PriceMyDomain API",
    description="Domain availability and registrar price comparison.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["GET", "POST"],
    allow_credentials=True,
    allow_headers=["Content-Type", "X-PMD-Auth"],
)


# The frontend shows `detail` to the user when it's a string, so malformed
# requests get one plain sentence instead of FastAPI's field-by-field list.
@app.exception_handler(RequestValidationError)
async def bad_request(request: Request, __: RequestValidationError):
    if request.url.path.startswith("/api/auth/"):
        return JSONResponse(status_code=422, content={"detail": "Check your account details and try again."})
    return JSONResponse(status_code=422, content={"detail": "Send a JSON body like {\"domain\": \"mybusiness.com\"}."})


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(domains.router)
app.include_router(recommendations.router)
app.include_router(history.router)
