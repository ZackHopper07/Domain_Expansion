"""Performance test (spec §12): how long PriceMyDomain takes to answer.

Measures, against a running backend:
- new searches (names nobody searched before, so the registry lookup runs fresh)
- repeat searches (answered from the short-lived availability cache)
- 10 searches sent at the same time (several users at once)
- alternative-name suggestions (AI calls cost money, so only a few runs by default)

Usage:
    cd backend
    python scripts/speed_check.py --api http://localhost:8000 --out ../docs/testing/speed-report.md
"""

import argparse
import asyncio
import secrets
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent
TLDS = ["com", "net", "org", "xyz", "app", "dev"]


def stats(samples: list[float]) -> dict:
    ordered = sorted(samples)
    pick = lambda q: ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]  # noqa: E731
    return {
        "n": len(samples),
        "avg": statistics.mean(samples),
        "p50": pick(0.5),
        "p95": pick(0.95),
        "max": ordered[-1],
    }


def row(label: str, s: dict) -> str:
    ms = lambda x: f"{x * 1000:,.0f} ms"  # noqa: E731
    return f"| {label} | {s['n']} | {ms(s['avg'])} | {ms(s['p50'])} | {ms(s['p95'])} | {ms(s['max'])} |"


async def timed(client: httpx.AsyncClient, method: str, path: str, **kwargs) -> float:
    start = time.perf_counter()
    res = await client.request(method, path, **kwargs)
    res.raise_for_status()
    return time.perf_counter() - start


async def run(api: str, searches: int, ai_runs: int) -> tuple[list[str], dict]:
    tag = secrets.token_hex(3)
    async with httpx.AsyncClient(base_url=api, timeout=120) as client:
        health = (await client.get("/api/health")).json()

        new_names = [f"pmd-speed-{tag}-{i}.{TLDS[i % len(TLDS)]}" for i in range(searches)]
        cold = [await timed(client, "POST", "/api/domains/search", json={"domain": d}) for d in new_names]
        warm = [await timed(client, "POST", "/api/domains/search", json={"domain": d}) for d in new_names]

        burst_names = [f"pmd-burst-{tag}-{i}.com" for i in range(10)]
        burst_start = time.perf_counter()
        burst = await asyncio.gather(*(timed(client, "POST", "/api/domains/search", json={"domain": d}) for d in burst_names))
        burst_wall = time.perf_counter() - burst_start

        taken = ["coffeeshop.com", "bookstore.com", "travelblog.com", "fitnessclub.com", "petcare.com"][:ai_runs]
        suggest_cold = [await timed(client, "POST", "/api/recommendations", json={"domain": d}) for d in taken]
        suggest_warm = [await timed(client, "POST", "/api/recommendations", json={"domain": d}) for d in taken]
        method = (await client.post("/api/recommendations", json={"domain": taken[0]})).json().get("method") if taken else "n/a"

        history = [await timed(client, "GET", f"/api/price-history/example-{i}.com") for i in range(10)]

    results = {
        "New search (fresh registry lookup)": stats(cold),
        "Repeat search (cached availability)": stats(warm),
        "10 searches at the same time (each)": stats(list(burst)),
        f"Suggestions, first time ({method})": stats(suggest_cold) if suggest_cold else None,
        "Suggestions, repeated (cached)": stats(suggest_warm) if suggest_warm else None,
        "Price history": stats(history),
    }
    rows = [row(k, v) for k, v in results.items() if v]
    extra = {"burst_wall": burst_wall, "health": health, "method": method}
    return rows, extra


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8000")
    parser.add_argument("--searches", type=int, default=20)
    parser.add_argument("--ai-runs", type=int, default=3, help="AI suggestion calls (each costs about 1-2 US cents)")
    parser.add_argument("--out", default=str(BACKEND_DIR.parent / "docs" / "testing" / "speed-report.md"))
    args = parser.parse_args()

    print(f"Measuring {args.api} ...")
    rows, extra = asyncio.run(run(args.api, args.searches, args.ai_runs))
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    providers = ", ".join(extra["health"].get("providers", []))

    report = "\n".join([
        "# Speed test results",
        "",
        f"Run on **{now}** against `{args.api}` with `backend/scripts/speed_check.py`.",
        f"Setup: availability from `{extra['health'].get('availability_source')}`, prices from {providers}, "
        f"database `{extra['health'].get('database')}`. Times include the full HTTP round trip.",
        "",
        "| What | Requests | Average | Median | 95th percentile | Slowest |",
        "|---|---|---|---|---|---|",
        *rows,
        "",
        f"The 10 simultaneous searches all finished within **{extra['burst_wall'] * 1000:,.0f} ms** in total.",
        "",
        "## How to read this",
        "",
        "- **New search** includes the live registry lookup (RDAP) over the internet; registrar prices come from lists already in memory.",
        "- **Repeat search** is answered from the 5-minute availability cache, which is what most repeat visits hit.",
        "- **Suggestions, first time** includes the AI call plus availability checks for each idea; the result is cached for an hour.",
        "- The 95th percentile means 95 out of 100 requests were at least this fast.",
        "",
    ])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print("\n".join(rows))
    print(f"\nReport written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
