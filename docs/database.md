# Database

PostgreSQL in production (SQLite in tests and local development), accessed through SQLAlchemy (async). Tables are created automatically when the backend starts. Definitions: `backend/app/models.py`.

```mermaid
erDiagram
    DOMAINS ||--o{ DOMAIN_PRICES : "latest price per registrar"
    REGISTRARS ||--o{ DOMAIN_PRICES : ""
    DOMAINS ||--o{ PRICE_HISTORY : "every price seen in searches"
    REGISTRARS ||--o{ PRICE_HISTORY : ""
    REGISTRARS ||--o{ TLD_PRICE_SNAPSHOTS : "full price list, once a day"

    DOMAINS {
        int id PK
        string name UK "mybusiness.com"
        string label "mybusiness"
        string tld "com, co.uk"
        string status "available / registered / reserved / unavailable / unknown"
        datetime checked_at
        datetime created_at
    }
    REGISTRARS {
        int id PK
        string name UK "Porkbun"
        string source "porkbun, namesilo, dynadot, demo"
        string website
    }
    DOMAIN_PRICES {
        int id PK
        int domain_id FK
        int registrar_id FK
        decimal registration_price "null = not offered"
        decimal renewal_price
        decimal transfer_price
        string currency "USD"
        bool is_promotional
        datetime updated_at "when the registrar's list was fetched"
    }
    PRICE_HISTORY {
        int id PK
        int domain_id FK
        int registrar_id FK
        string tld
        decimal registration_price
        decimal renewal_price
        decimal transfer_price
        string currency
        string source
        datetime recorded_at
    }
    TLD_PRICE_SNAPSHOTS {
        int id PK
        int registrar_id FK
        string tld
        date collected_on
        decimal registration_price
        decimal renewal_price
        decimal transfer_price
        string currency
        string source
        datetime fetched_at
    }
    SEARCHES {
        int id PK
        string term "what the user typed"
        string domain "cleaned-up domain"
        string status
        int offer_count
        int error_count
        datetime searched_at
    }
    RECOMMENDATIONS {
        int id PK
        string requested_domain
        json suggestions
        string method "ai or rules"
        datetime created_at
    }
```

## Tables

| Table | Spec §7 entity | Written when | Rules |
|---|---|---|---|
| `domains` | Domains | Every search | One row per domain (`name` unique); status and time updated on each search |
| `registrars` | Registrars | First time a registrar's price is saved | `name` unique |
| `domain_prices` | Domain Prices | Every search | One row per domain and registrar (unique pair), always the latest |
| `price_history` | Price History | Every search | A new row for every price seen |
| `tld_price_snapshots` | Price History | Once a day (about 1,900 rows) | One row per registrar, extension and day (unique) |
| `searches` | Searches | Every search | What was typed, the result, how many registrars answered or failed |
| `recommendations` | Recommendations | Every suggestion request | The suggestions shown and whether they came from the AI or the rules |

Money columns are `NUMERIC(10, 2)`, never floating point. All times are stored in UTC.

## How the price-history chart is built

`GET /api/price-history/{domain}` takes the domain's extension (e.g. `.com`), reads both `price_history` (from searches) and `tld_price_snapshots` (daily), and returns the **lowest first-year price per month** over the last 12 months. Nothing is filled in: months without data are simply missing.

## Notes

- Saving is best-effort: if the database is down, searches still return results and `/api/health` reports `"database": "unavailable"`.
- Two simultaneous first-time searches for the same domain are handled: the second save retries once and updates the row the first one created.
- Schema changes are applied with `create_all`, which adds new tables but doesn't alter existing ones. Before changing an existing table on a database with real data, add migrations (Alembic).
