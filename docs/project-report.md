# PriceMyDomain: project report

*Domain Search and Price Comparison Platform*

## 1. Overview

PriceMyDomain lets someone type a domain name and see, in one place, whether it's available and what it costs at several registrars: the first-year price, the renewal price and the transfer price, side by side, with the cheapest option highlighted. When a name is taken, an AI suggests alternatives, and the site shows only those that are actually free, with real prices. A price-history chart shows how prices for each extension change over time.

The site compares; it doesn't sell. Visitors buy from the registrar they choose.

## 2. Objectives (from the specification)

| Objective | Delivered |
|---|---|
| Search a domain and check its availability | ✅ Live, from the official registries (RDAP) |
| Compare registration, renewal and transfer prices from multiple registrars | ✅ Porkbun, NameSilo and Dynadot, live |
| Identify the lowest-cost option | ✅ Cheapest per column, including 1–5 year total cost |
| Suggest alternatives when a name is unavailable | ✅ AI-generated, each one checked and priced |
| Store domain, price and account data | ✅ PostgreSQL, 12 tables |
| Personal dashboard | ✅ Edit display names, review searches, save domains and track price drops in the app |
| Show where each price comes from and how fresh it is | ✅ Registrar name and "updated X ago" on every price |
| Never fabricate availability or prices | ✅ Failures are shown as failures; sample data is labeled |
| Test functionality, integration, accuracy, performance, security, reliability, usability | ✅ All except usability, which is planned ([test report](testing/README.md)) |
| Deploy with Docker | ✅ On an Apache CloudStack VM |

## 3. Technology stack

| Area | Specified | Used |
|---|---|---|
| Frontend | React.js | React 19 (JavaScript), plain CSS, built with **Vite** |
| Backend | Python + FastAPI | FastAPI 0.165, async SQLAlchemy, httpx |
| Database | PostgreSQL | PostgreSQL 16 (SQLite for tests and local development) |
| Domain data | Registrar APIs (GoDaddy, Namecheap, etc.) | Porkbun (public price list), NameSilo and Dynadot (APIs with keys) |
| Registration data | ICANN RDAP | RDAP via the IANA bootstrap directory |
| AI | LLM API | Anthropic API, model `claude-opus-5-5`, structured JSON output |
| Testing | Postman + Pytest | Postman collection (run with Newman), pytest, Node's built-in test runner for website logic |
| Version control | Git + GitHub | Git + GitHub, pull requests, a CI workflow (see §8) |
| Deployment | Docker | Docker Compose: nginx + backend + PostgreSQL, on Apache CloudStack |

Extra libraries, each chosen for one job: **Vite** (React build tool; the spec names no build tool), **nginx** (serves the site and proxies the API), **tldextract** (Public Suffix List, to recognize registrable names such as `.co.uk` and reject subdomains), **pydantic-settings** (configuration).

**Why not GoDaddy and Namecheap**, the examples in the spec: GoDaddy restricts its availability and pricing API to accounts with many domains, and Namecheap requires an account with a minimum balance or number of domains plus a whitelisted server IP. Porkbun, NameSilo and Dynadot offer the same data with a free account (or none, for Porkbun). The adapter design means GoDaddy or Namecheap can be added later as one file each.

## 4. System design

- [Architecture](architecture.md): system diagram, search flow, design decisions, deployment
- [Database](database.md): tables and relationships
- [API reference](api.md): every endpoint with examples

## 5. Implementation, by specification phase

| Phase | What was built |
|---|---|
| **1. Requirements** | Specification document: scope, tech stack, rules ("never fabricate", "keys stay in the backend") |
| **2. System design** | Component layout, API contract, registrar adapters and 12 database tables |
| **3. Backend** | FastAPI app with 15 endpoints, input validation (Public Suffix List), PostgreSQL storage, readable errors, health check |
| **4. Domain & price integration** | RDAP availability (registry directory cached daily, answers cached 5 minutes, 4 parallel requests per registry). Price lists from Porkbun, NameSilo and Dynadot, downloaded in the background every 6 hours; each registrar's quirks handled ("--", empty and comma prices) |
| **5. Comparison & recommendation** | Cheapest per column and over 1–5 years, intro prices flagged, currencies never mixed. Price history from searches plus a **daily snapshot of every registrar's full price list** |
| **6. AI integration** | The AI suggests 15 names as structured JSON; each is cleaned, checked with RDAP and priced. Cached for an hour; falls back to rule-based ideas when the AI isn't available |
| **7. Frontend** | Search with validation, availability card, sortable comparison table (cards on phones), suggestions, price-history chart with a table view, dark mode, sign-up/log-in pages (interface only), FAQ, honest "demo"/"sample" labels driven by the backend |
| **8. Testing & security** | 106 backend tests, 18 website tests, 76 Postman checks, accuracy and speed scripts, 11 security tests, dependency audits. Three problems found and fixed ([test report](testing/README.md)) |
| **9. Deployment & evaluation** | Docker Compose with nginx (rate limit, security headers), deployed on an Apache CloudStack VM, reachable from other devices through VMware port forwarding |
| **Extra: Chrome extension** | Toolbar popup (search, all registrars' prices, cheapest first, "Check this site"), right-click "Check on PriceMyDomain", `pmd` address-bar shortcut, settings page. Uses the same API, so keys stay on the server ([extension/README.md](../extension/README.md)) |
| **10. Documentation & presentation** | This report, architecture, database and API docs, test report, deploy guide |

## 6. Key results

From the [test report](testing/README.md), 8 December 2026:

- **Accuracy:** availability matched NameSilo's and Dynadot's own checks for 30 of 30 domains; prices matched the registrars' own figures to the cent in 72 of 72 checks.
- **Speed:** a new search takes about 0.5 s (live registry check), a repeat about 0.03 s; 10 simultaneous searches each finished within about 1.2 s; AI suggestions about 6 s the first time, then cached.
- **Real-world price differences found:** for a `.com`, Dynadot $11.62, Porkbun $11.81, NameSilo $19.99. For a `.xyz`, the first year is $2.04–$2.79 but renewal is $14.21–$17.29, which is exactly why the site shows multi-year totals.

## 7. Security and ethics

- API keys (registrars, AI) are kept only in the backend's `.env`, which is git-ignored; they never reach the browser, responses or logs (tested).
- All input is validated in the website and again in the backend; hostile input gets a plain "invalid" message (tested).
- nginx rate-limits the API; the database isn't reachable from outside Docker; only GET and POST are allowed.
- Only official APIs and public data are used, within their terms. No scraping.
- No data is invented: a registrar that fails is shown as failed, an unsupported registry as "unknown", and sample data is always labeled as such.
- No personal data is collected. The sign-up and log-in pages only validate the form and say that accounts aren't available yet.

## 8. Limitations

| Limitation | Effect |
|---|---|
| Three registrars | GoDaddy and Namecheap aren't included (see §3) |
| `.io`, `.co`, `.me` have no RDAP service | Their availability shows as "unknown" (never guessed); suggestions skip them |
| Standard list prices | Premium names can cost more; prices exclude tax and coupon codes |
| Price history started in December 2026 | The chart fills in month by month, and only while the backend is running |
| Hosted on a home PC (CloudStack in VMware, NAT) | Reachable only on the same network, only while the PC is on; the VM must be started by hand after a restart; no HTTPS |
| CI can't run | The workflow is in the repository, but GitHub refuses to run it because of an account billing restriction; all checks were run manually before merging |
| No automated tests on PostgreSQL itself | Tests use SQLite with the same models; PostgreSQL was checked manually in Docker |
| No database migrations | New tables are added automatically, but changing an existing table needs Alembic first |
| Email and password accounts | Signup, login and logout implemented. Email verification and password recovery remain open |
| Chrome extension isn't on the Chrome Web Store | Installed with "Load unpacked" from the `extension` folder |
| Usability testing not yet done | Plan and template are in the test report |

## 9. Future work

1. Add GoDaddy and Namecheap adapters once API access is available.
2. WHOIS fallback for extensions without RDAP (`.io`, `.co`, `.me`).
3. Host publicly with HTTPS (a cloud server, or Cloudflare Tunnel from the current setup), with automatic VM start.
4. Run CI (after the billing restriction is lifted), including tests against PostgreSQL.
5. Alembic migrations.
6. Email verification, password recovery and email delivery for price alerts.
7. Compare several extensions side by side; publish the Chrome extension on the Chrome Web Store.

## 10. Running the project

| What | Where |
|---|---|
| Website only (sample data) | [README](../README.md): `npm install`, `npm run dev` |
| Backend | [backend/README.md](../backend/README.md) |
| Whole site on a server | [deploy/README.md](../deploy/README.md) |
| Tests | [docs/testing/README.md](testing/README.md) |
