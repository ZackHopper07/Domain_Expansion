"""Accuracy test (spec §12): compare what PriceMyDomain shows with independent sources.

Availability: our answer (RDAP via our API) vs the registrars' own availability
checks (NameSilo checkRegisterAvailability, Dynadot search).

Prices: what our API shows for each registrar vs
- NameSilo and Dynadot: the price their availability check quotes for that exact name
- Porkbun: a fresh download of its public price list

Usage (with the backend running; keys are read from backend/.env, never printed):
    cd backend
    python scripts/accuracy_check.py --api http://localhost:8000 --out ../docs/testing/accuracy-report.md
"""

import argparse
import re
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Well-known names that are certainly registered.
TAKEN = [
    "google.com", "wikipedia.org", "github.com", "amazon.com", "microsoft.com", "apple.com",
    "netflix.com", "cloudflare.com", "nytimes.com", "stackoverflow.com", "mozilla.org", "python.org",
    "debian.org", "bbc.co.uk", "openai.com", "google.dev", "x.ai", "getdomain.xyz",
]
# Made-up names on these extensions should be free.
FREE_TLDS = ["com", "net", "org", "xyz", "app", "dev", "ai", "co.uk", "online", "store", "tech", "shop"]

PORKBUN_PRICING = "https://api.porkbun.com/api/json/v3/pricing/get"
NAMESILO_CHECK = "https://www.namesilo.com/api/checkRegisterAvailability"
DYNADOT_API = "https://api.dynadot.com/api3.json"


def load_env() -> dict[str, str]:
    path = BACKEND_DIR / ".env"
    if not path.exists():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines() if "=" in line and not line.lstrip().startswith("#"))
    return {k.strip(): v.strip() for k, v in pairs}


def money(value) -> float | None:
    try:
        return round(float(str(value).replace(",", "")), 2)
    except (TypeError, ValueError):
        return None


def same_price(a, b) -> bool:
    return a is not None and b is not None and abs(a - b) <= 0.01


# --- Independent references ------------------------------------------------------------------


def namesilo_check(client: httpx.Client, key: str, domains: list[str]) -> dict[str, dict]:
    res = client.get(NAMESILO_CHECK, params={"version": "1", "type": "json", "key": key, "domains": ",".join(domains)})
    reply = res.json()["reply"]
    if int(reply.get("code", 0)) != 300:
        raise RuntimeError(f"NameSilo said {reply.get('code')} {reply.get('detail')}")

    def as_list(x):
        return x if isinstance(x, list) else [x] if x else []

    out = {}
    for item in as_list(reply.get("available")):
        out[item["domain"]] = {"available": True, "price": money(item.get("price")), "renew": money(item.get("renew")), "premium": bool(item.get("premium"))}
    for item in as_list(reply.get("unavailable")):
        name = item["domain"] if isinstance(item, dict) else item
        out[name] = {"available": False}
    return out


DYNADOT_PRICE = re.compile(r"Registration Price:\s*([\d.,]+).*?Renewal price:\s*([\d.,]+)", re.I | re.S)


def dynadot_check(client: httpx.Client, key: str, domain: str) -> dict:
    res = client.get(DYNADOT_API, params={"key": key, "command": "search", "domain0": domain, "show_price": "1", "currency": "USD"})
    result = (res.json().get("SearchResponse", {}).get("SearchResults") or [{}])[0]
    if result.get("Status") != "success":
        return {"available": None}
    entry = {"available": result.get("Available") == "yes"}
    match = DYNADOT_PRICE.search(result.get("Price", ""))
    if match:
        entry.update(price=money(match.group(1)), renew=money(match.group(2)))
    entry["premium"] = "not a premium" not in result.get("Price", "").lower() and bool(result.get("Price"))
    return entry


def porkbun_list(client: httpx.Client) -> dict[str, dict]:
    res = client.post(PORKBUN_PRICING, json={}, timeout=90)
    return res.json()["pricing"]


# --- Main ------------------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", default="http://localhost:8000", help="PriceMyDomain API base URL")
    parser.add_argument("--out", default=str(BACKEND_DIR.parent / "docs" / "testing" / "accuracy-report.md"))
    args = parser.parse_args()

    env = load_env()
    ns_key, dd_key = env.get("NAMESILO_API_KEY", ""), env.get("DYNADOT_API_KEY", "")
    if not (ns_key and dd_key):
        print("NAMESILO_API_KEY and DYNADOT_API_KEY must be set in backend/.env", file=sys.stderr)
        return 2

    tag = secrets.token_hex(3)
    free = [f"pmd-acc-{tag}-{i}.{tld}" for i, tld in enumerate(FREE_TLDS)]
    domains = TAKEN + free
    expected = {d: "registered" for d in TAKEN} | {d: "available" for d in free}

    api = httpx.Client(base_url=args.api, timeout=60)
    ref = httpx.Client(timeout=60, headers={"User-Agent": "PriceMyDomain accuracy check"})

    print(f"Checking {len(domains)} domains against {args.api} ...")
    ours = {}
    for d in domains:
        ours[d] = api.post("/api/domains/search", json={"domain": d}).json()

    namesilo = namesilo_check(ref, ns_key, domains)
    dynadot = {}
    for d in domains:
        dynadot[d] = dynadot_check(ref, dd_key, d)
        time.sleep(0.3)  # be polite: one name per request
    porkbun = porkbun_list(ref)

    # ---- Availability ----
    avail_rows, agree_ns, agree_dd, agree_expected, compared_ns, compared_dd = [], 0, 0, 0, 0, 0
    for d in domains:
        status = ours[d].get("status")
        ns = namesilo.get(d, {}).get("available")
        dd = dynadot.get(d, {}).get("available")
        ns_status = None if ns is None else ("available" if ns else "registered")
        dd_status = None if dd is None else ("available" if dd else "registered")
        if ns_status:
            compared_ns += 1
            agree_ns += ns_status == status
        if dd_status:
            compared_dd += 1
            agree_dd += dd_status == status
        agree_expected += status == expected[d]
        ok = all(s in (None, status) for s in (ns_status, dd_status)) and status == expected[d]
        avail_rows.append(f"| {d} | {expected[d]} | **{status}** | {ns_status or 'n/a'} | {dd_status or 'n/a'} | {'✅' if ok else '❌'} |")

    # ---- Prices (free names only: that's where first-year prices are shown) ----
    price_rows, price_checks, price_matches, premium_notes = [], 0, 0, []
    for d in free:
        offers = {o["registrar"]: o for o in ours[d].get("offers", [])}
        tld = d.split(".", 1)[1]

        checks = []
        pb = porkbun.get(tld)
        if pb and "Porkbun" in offers:
            checks.append(("Porkbun", offers["Porkbun"], money(pb.get("registration")), money(pb.get("renewal")), "price list"))
        ns = namesilo.get(d, {})
        if ns.get("available") and "NameSilo" in offers:
            checks.append(("NameSilo", offers["NameSilo"], ns.get("price"), ns.get("renew"), "name check"))
            if ns.get("premium"):
                premium_notes.append(f"{d} is premium at NameSilo")
        dd = dynadot.get(d, {})
        if dd.get("available") and "Dynadot" in offers and dd.get("price") is not None:
            checks.append(("Dynadot", offers["Dynadot"], dd.get("price"), dd.get("renew"), "name check"))
            if dd.get("premium"):
                premium_notes.append(f"{d} is premium at Dynadot")

        for registrar, offer, ref_reg, ref_renew, how in checks:
            for label, our_value, ref_value in (("1st yr", offer.get("registration_price"), ref_reg), ("renew", offer.get("renewal_price"), ref_renew)):
                if ref_value is None:
                    continue
                price_checks += 1
                match = same_price(our_value, ref_value)
                price_matches += match
                price_rows.append(f"| {d} | {registrar} | {label} | ${our_value} | ${ref_value} ({how}) | {'✅' if match else '❌'} |")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    pct = lambda a, b: f"{(100 * a / b):.1f}%" if b else "n/a"  # noqa: E731
    summary = [
        f"| Availability matches what it should be | {agree_expected}/{len(domains)} | {pct(agree_expected, len(domains))} |",
        f"| Availability agrees with NameSilo's own check | {agree_ns}/{compared_ns} | {pct(agree_ns, compared_ns)} |",
        f"| Availability agrees with Dynadot's own check | {agree_dd}/{compared_dd} | {pct(agree_dd, compared_dd)} |",
        f"| Prices match the registrar's own figure | {price_matches}/{price_checks} | {pct(price_matches, price_checks)} |",
    ]

    report = "\n".join([
        "# Accuracy test results",
        "",
        f"Run on **{now}** against `{args.api}` with `backend/scripts/accuracy_check.py`.",
        "",
        f"{len(TAKEN)} well-known registered domains and {len(free)} made-up names (which should be free) were searched on PriceMyDomain. "
        "Each answer was compared with the registrars' own availability checks (NameSilo, Dynadot), and each first-year and renewal price "
        "with the registrar's own figure: the price NameSilo and Dynadot quote for that exact name, and a fresh download of Porkbun's price list.",
        "",
        "## Summary",
        "",
        "| Check | Result | Accuracy |",
        "|---|---|---|",
        *summary,
        "",
        "## Availability",
        "",
        "| Domain | Expected | PriceMyDomain | NameSilo | Dynadot | |",
        "|---|---|---|---|---|---|",
        *avail_rows,
        "",
        "## Prices",
        "",
        "| Domain | Registrar | Price | PriceMyDomain | Registrar's own figure | |",
        "|---|---|---|---|---|---|",
        *price_rows,
        "",
        "## Notes",
        "",
        *(f"- {n}" for n in premium_notes),
        "- n/a means that registrar doesn't sell the extension, or its check didn't answer.",
        "- Prices are in US dollars, before tax and optional coupon codes.",
        "",
    ])

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print("\n".join(summary))
    print(f"\nReport written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
