# API reference

Base URL: `http://localhost:8000` when running the backend alone, or the website's own address in production (nginx forwards `/api`). Interactive docs, where every endpoint can be tried, are at **`/docs`**.

All responses are JSON. Errors have a `detail` field with a plain-English sentence the website shows as-is.

| Method | Path | What it does |
|---|---|---|
| GET | `/api/health` | Is the API and database up; which data sources are in use |
| POST | `/api/domains/search` | Availability plus every registrar's prices |
| GET | `/api/domains/{domain}` | Last saved availability result |
| GET | `/api/domains/{domain}/prices` | Last saved price from each registrar |
| POST | `/api/recommendations` | Alternative names, each confirmed available |
| GET | `/api/price-history/{domain}` | Lowest first-year price for the extension, by month |

---

## `GET /api/health`

```json
{
  "status": "ok",
  "database": "ok",
  "providers": ["Porkbun", "NameSilo", "Dynadot"],
  "demo_mode": false,
  "availability_source": "rdap",
  "last_price_snapshot": "2026-12-08"
}
```

`demo_mode` is true when any registrar is sample data; the website then shows a "sample prices" banner. `status` is `"degraded"` when the database can't be reached.

## `POST /api/domains/search`

Request: `{"domain": "brewbeanxq.xyz"}`. Accepts messy input (`https://www.Brand.com/page`), adds `.com` when there's no extension.

```json
{
  "domain": "brewbeanxq.xyz",
  "name": "brewbeanxq",
  "tld": "xyz",
  "status": "available",
  "status_note": null,
  "availability_source": "rdap",
  "checked_at": "2026-12-08T05:42:45Z",
  "offers": [
    {
      "registrar": "Porkbun",
      "registration_price": 2.04,
      "renewal_price": 14.21,
      "transfer_price": 14.21,
      "currency": "USD",
      "is_promotional": true,
      "updated_at": "2026-12-08T05:20:11Z",
      "source": "porkbun"
    }
  ],
  "errors": [],
  "source": "live"
}
```

- `status`: `available`, `registered`, `reserved`, `unavailable` or `unknown`. `unknown` comes with a `status_note`, for example *"The .io registry doesn't offer online availability checks yet."*
- `registration_price` is `null` when the name can't be registered (taken or unknown); renewal and transfer prices are still shown.
- `errors` lists registrars that failed or didn't answer in time, for example `{"registrar": "Dynadot", "message": "Didn't respond within 5 seconds."}`. Their prices are never guessed.
- `422` for invalid input: spaces, invalid characters, subdomains (`shop.google.com` → *"Search for google.com instead"*), made-up extensions, or a missing/malformed body.

## `GET /api/domains/{domain}` and `/prices`

The last saved result for a domain that has been searched before; `404` otherwise. `/prices` returns `{"domain": ..., "offers": [...]}` in the same offer format as search.

## `POST /api/recommendations`

Request: `{"domain": "coffeeshop.com"}`.

```json
{
  "requested": "coffeeshop.com",
  "suggestions": [
    {
      "domain": "coffeehouse.shop",
      "reason": "Close synonym on .shop",
      "status": "available",
      "lowest_price": 1.49,
      "registrar": "Dynadot",
      "currency": "USD"
    }
  ],
  "generated_at": "2026-12-08T05:50:02Z",
  "source": "live",
  "method": "ai"
}
```

Up to 6 suggestions, all confirmed available by RDAP and priced from real registrar lists. `method` says whether ideas came from the AI or the simple rules (used when the AI isn't configured or fails). AI ideas are cached per name for an hour.

## `GET /api/price-history/{domain}`

```json
{
  "domain": "anything.com",
  "tld": "com",
  "metric": "lowest_registration",
  "currency": "USD",
  "points": [{"date": "2026-12-01T00:00:00Z", "price": 11.62}],
  "source": "live"
}
```

One point per month with saved data, oldest first. Only prices actually recorded are used; the list is short while history builds up.

## Limits

In production, nginx allows about 10 API requests per second per visitor (bursts up to 30); more get `429 Too Many Requests`. Each registrar has 5 seconds to answer before it's reported as failed.
## Accounts

Send JSON and the header `X-PMD-Auth: 1` on all account POST requests. Browser clients must include cookies. The web app uses the same origin in production and an explicitly allowed localhost origin during development.

| Method | Path | Result |
|---|---|---|
| POST | `/api/auth/signup` | Accepts name, email and password. Creates an account and signs in (201). Duplicate email returns 409. |
| POST | `/api/auth/login` | Accepts email and password. Returns the profile or 401. |
| GET | `/api/auth/me` | Returns id, name and email, or null for an absent or expired session. |
| POST | `/api/auth/logout` | Revokes the current session and clears its cookie. |
| GET | `/api/auth/dashboard` | Profile, saved domains, latest 50 searches and latest 100 notifications for this session's user. |
| POST | `/api/auth/profile` | Update the display name with `{"name":"Taylor"}`. |
| POST | `/api/auth/saved` | Set saved and tracking preferences with `{"domain":"example.com","saved":true,"watching":true}`. Removing a saved domain stops tracking. |
| POST | `/api/auth/history/clear` | Remove personal history links. Anonymous search records stay in the shared search log. |
| POST | `/api/auth/alerts/read` | Mark this user's notifications read. |

To include a search in personal history, send the session cookie and `X-PMD-Auth: 1` with the domain search POST. Earlier anonymous searches are never assigned to a user.

Sessions expire after seven days. The browser receives an HttpOnly cookie. The database stores a digest of the token. Email addresses are normalized to lowercase and have not been independently verified.
