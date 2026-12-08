# PriceMyDomain test report

This covers every test type in section 12 of the project specification: functional, API integration, database, accuracy, performance, security, reliability and usability. Results below are from **8 December 2026**.

## Summary

| Test type (spec §12) | How it's tested | Result |
|---|---|---|
| Functional | Backend tests (pytest) + website logic tests (`npm test`) | ✅ 106 backend + 18 website tests pass |
| API integration | Postman collection, 16 requests against the running API | ✅ 76 / 76 checks pass |
| Database | Backend tests save and read every table; daily snapshot checks | ✅ Pass (SQLite in tests; PostgreSQL in Docker, see notes) |
| Accuracy | `accuracy_check.py`: 30 real domains vs the registrars' own checks | ✅ 100% availability, 100% prices ([report](accuracy-report.md)) |
| Performance | `speed_check.py`: 66 timed requests incl. 10 at once | ✅ New search ~0.5 s, repeat ~0.03 s ([report](speed-report.md)) |
| Security | 11 security tests + dependency audits (npm audit, pip-audit) | ✅ Pass, 0 known vulnerabilities after fixes |
| Reliability | Tests with failing, slow and broken registrars, registries and AI | ✅ Pass: errors are reported, never guessed |
| Usability | Task-based sessions with real users | ⏳ To do by the team, [plan below](#usability-to-do) |

**Problems found and fixed by this testing:**
1. **Lost searches under load.** Two simultaneous first-time searches for the same domain clashed on a database unique key, and the second search wasn't saved. Fixed by retrying once; a regression test reproduces the bug and fails on the old code. 0 server errors in the load test afterwards.
2. **14 known security issues in Starlette** (the web framework under FastAPI). Fixed by upgrading FastAPI 0.115 → 0.165 (Starlette 1.10).
3. **Security issues in indirect libraries** (`filelock`, `certifi`) and **website build tools** (`vite`, `source-map-js`). All upgraded; both audits now report 0 known vulnerabilities.

---

## How to run the tests

| What | Command | Needs |
|---|---|---|
| Backend tests | `cd backend` then `pytest` | Nothing else: fake registrars, registry and AI, temporary SQLite database |
| Website logic tests | `npm test` | Nothing else |
| Postman collection | `npx newman run tests/postman/PriceMyDomain.postman_collection.json --env-var baseUrl=http://localhost:8000` (or import into Postman) | Running backend with internet access |
| Accuracy test | `cd backend` then `python scripts/accuracy_check.py` | Running backend, NameSilo and Dynadot keys in `backend/.env` |
| Speed test | `cd backend` then `python scripts/speed_check.py` | Running backend (3 AI calls ≈ a few US cents) |
| Dependency audits | `npm audit` and `pip-audit -r backend/requirements-dev.txt` | Internet access |

The backend and website tests also run automatically on GitHub for every pull request (`.github/workflows/ci.yml`), once GitHub Actions is available on the account.

---

## Functional and API tests

**Backend (pytest, 106 tests)** in `backend/tests/`:

| File | Covers |
|---|---|
| `test_api.py` | Every endpoint: search, saved results, prices, suggestions, history, health; taken, free and reserved names; readable errors |
| `test_domain_utils.py` | Cleaning up input, multi-part extensions (`.co.uk`), subdomains, invalid names |
| `test_rdap.py` | Real availability via RDAP against a fake registry: taken, free, unsupported extensions, timeouts, bad answers, caching |
| `test_porkbun.py`, `test_registrars.py` | Real price lists (Porkbun, NameSilo, Dynadot) against fake servers: odd values, failures, keys never leaking |
| `test_snapshots.py` | Daily price collection, no duplicates, history chart from snapshots |
| `test_ai_names.py` | AI suggestions with a fake AI: cleaning ideas, caching, every failure falls back to rules |
| `test_security.py` | See [Security](#security) |

**Website logic (18 tests)** in `tests/frontend/`: domain validation, price math (totals, cheapest, sorting, currency safety), "updated X ago" wording, sign-up/log-in form rules.

**Postman (16 requests, 76 checks)** in `tests/postman/`: health, searches for taken and free names, input clean-up, unknown availability for extensions without RDAP, 5 kinds of invalid input, saved results, 404s, price history, and suggestions (only available, no duplicates, never the searched name).

## Database

Every backend test runs against a real SQL database (a temporary SQLite file) using the same models and queries as production: domains, registrars, latest prices, price history, searches, recommendations and daily snapshots. Tests check saving, reading back, the one-row-per-day rule for snapshots, and simultaneous saves.

PostgreSQL itself was checked when the Docker setup was first run (6 October 2026): all tables were created and searches were saved. **Not yet automated:** running the test suite against PostgreSQL. A CI job with a PostgreSQL service is the recommended next step.

## Accuracy

Full results: [accuracy-report.md](accuracy-report.md).

18 well-known registered domains (google.com, bbc.co.uk, x.ai…) and 12 made-up names across 12 extensions were searched on PriceMyDomain and compared with independent sources:

| Check | Result |
|---|---|
| Availability matches the known answer | 30 / 30 (100%) |
| Availability agrees with NameSilo's own check | 30 / 30 (100%) |
| Availability agrees with Dynadot's own check | 30 / 30 (100%) |
| First-year and renewal prices match the registrar's own figure, to the cent | 72 / 72 (100%) |

Known limits: `.io`, `.co` and `.me` have no RDAP service, so their availability is shown as "unknown" (never guessed). Prices are standard prices before tax and coupons; premium names can cost more.

## Performance

Full results: [speed-report.md](speed-report.md). Measured on a development PC, backend on SQLite, live registries and registrars:

| What | Median | 95th percentile |
|---|---|---|
| New search (live registry lookup) | 505 ms | 658 ms |
| Repeat search (cached) | 29 ms | 33 ms |
| 10 searches at the same time, each | 1,188 ms | 2,040 ms |
| AI suggestions, first time | 6,008 ms | 6,388 ms |
| AI suggestions, repeated (cached 1 h) | 16 ms | 20 ms |
| Price history | 10 ms | 14 ms |

0 server errors during the run.

## Security

**Automated tests** (`backend/tests/test_security.py`, 11 tests):
- SQL-injection, script-injection, path-traversal, shell-injection, null-byte and over-long input are all rejected with a plain message, never a crash or stack trace
- Other websites can't call the API (CORS only allows the site's own address)
- Only reading and searching are allowed (DELETE, PUT and PATCH are refused)
- API keys never appear in any response, including errors and the API description
- (In other test files) API keys are scrubbed from registrar error messages and logs

**Dependency audits** (8 December 2026, after fixes): `npm audit`: 0 vulnerabilities. `pip-audit`: no known vulnerabilities.

**Other measures in place:** API keys only in `backend/.env` (git-ignored) and never in the website; input validated on both website and backend; nginx rate limit of ~10 API requests per second per visitor; database not reachable from outside Docker; security headers on every page. **Not yet in place:** HTTPS on the deployed site (needs a domain name or a tunnel such as Cloudflare Tunnel).

## Reliability

Covered by automated tests: a registrar that errors, times out, returns unreadable data or isn't configured is reported as "didn't respond" while the others still show; a registry that's down gives "unknown" with a reason; a failed price-list refresh keeps the last good copy; a down database still returns search results (saving is best-effort); an AI that fails, times out or declines falls back to rule-based suggestions; a failed daily snapshot never stops the next day's.

## Usability (to do)

Not automated: needs 3 to 5 people who haven't seen the site. Suggested session (about 10 minutes each):

1. "Find out whether **coolbakery.com** is free and which registrar is cheapest for the first year."
2. "Which registrar is cheapest over **3 years** for **brewbean.xyz**?"
3. "**coffeeshop.com** is taken. Find a free alternative and its price."
4. "How has the price of **.com** changed?"

For each person, record: finished each task (yes/no), time taken, where they hesitated, and anything they said was confusing. Summarize the top 3 problems and what was changed.

| Person | Task 1 | Task 2 | Task 3 | Task 4 | Main comments |
|---|---|---|---|---|---|
| P1 | | | | | |
| P2 | | | | | |
| P3 | | | | | |
