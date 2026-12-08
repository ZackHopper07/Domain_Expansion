# Architecture

PriceMyDomain is a React website in front of a FastAPI backend. The backend checks availability with the official domain registries, reads prices from several registrars, asks an AI for alternative names, and saves everything in PostgreSQL. In production, nginx serves the website and forwards API calls, all inside Docker.

## System overview

```mermaid
flowchart LR
    user([Visitor's browser])

    subgraph server["Server (Docker Compose)"]
        nginx["nginx<br/>website files + /api proxy<br/>rate limit, security headers"]
        api["FastAPI backend<br/>validation, comparison,<br/>suggestions, daily snapshots"]
        db[("PostgreSQL<br/>7 tables")]
    end

    subgraph outside["Outside services (internet)"]
        iana["IANA RDAP directory"]
        rdap["Registry RDAP servers<br/>(Verisign, PIR, Nominet…)"]
        porkbun["Porkbun<br/>public price list"]
        namesilo["NameSilo API"]
        dynadot["Dynadot API"]
        ai["Anthropic API<br/>(AI name ideas)"]
    end

    user -- "HTTP :80" --> nginx
    nginx -- "/api/*" --> api
    api --> db
    api -- "which server for .com?" --> iana
    api -- "is this name registered?" --> rdap
    api -- "price lists, every 6 h" --> porkbun
    api -- "price lists, every 6 h" --> namesilo
    api -- "price lists, every 6 h" --> dynadot
    api -- "suggest names" --> ai
```

**Key rule from the spec:** the browser never talks to registrars, registries or the AI directly. Every API key lives only in the backend (`backend/.env` or the server's `.env`), never in the website.

## Code layout

| Part | Folder | What it does |
|---|---|---|
| Website | `src/` | React (JavaScript) + plain CSS, built with Vite. `src/api/client.js` calls the backend; `src/components/` has one component per page section |
| Backend | `backend/app/` | FastAPI app |
| ↳ Routes | `routers/` | The HTTP endpoints ([API reference](api.md)) |
| ↳ Data sources | `providers/` | One adapter per source: `rdap.py` (availability), `porkbun.py`, `namesilo.py`, `dynadot.py` (prices, sharing `price_list.py`), `demo.py` (sample data for tests) |
| ↳ Logic | `services/` | Search (`lookup.py`), saving (`storage.py`), suggestions (`recommendations.py`, `ai_names.py`), price history (`history.py`), daily snapshots (`snapshots.py`) |
| ↳ Data | `models.py`, `db.py` | Database tables ([database](database.md)) and connection |
| Chrome extension | `extension/` | Toolbar popup, right-click and `pmd` shortcut, calling the same API ([extension guide](../extension/README.md)) |
| Deployment | `docker-compose.prod.yml`, `deploy/` | nginx + backend + PostgreSQL ([deploy guide](../deploy/README.md)) |
| Tests | `backend/tests/`, `tests/` | [Test report](testing/README.md) |

## What happens when someone searches

```mermaid
sequenceDiagram
    autonumber
    actor U as Visitor
    participant W as Website (React)
    participant B as Backend (FastAPI)
    participant R as Registry (RDAP)
    participant M as Price lists in memory
    participant D as PostgreSQL

    U->>W: types "https://www.MyBusiness.com/about"
    W->>W: validates input
    W->>B: POST /api/domains/search {"domain": ...}
    B->>B: cleans it to mybusiness.com<br/>(rejects subdomains, fake extensions)
    B->>R: GET /domain/mybusiness.com
    R-->>B: 200 = registered, 404 = available
    par every registrar at once (5 s limit each)
        B->>M: Porkbun price for .com
        B->>M: NameSilo price for .com
        B->>M: Dynadot price for .com
    end
    B->>D: save search, latest prices, price history
    B-->>W: status + offers + any registrar errors
    W-->>U: availability card, comparison table, cheapest tag
```

Then, for a taken name, the website asks for alternatives (`POST /api/recommendations`) and price history (`GET /api/price-history/...`) in parallel.

## Design decisions

| Decision | Why |
|---|---|
| **Registrar price lists are downloaded in the background** (at startup and every 6 hours) and kept in memory | Porkbun takes ~11 s to send its list. Searches only read memory, so they stay under a second |
| **Availability comes from RDAP, the registries' official service**, not from registrars | It's the source of truth, free, and needs no account. Answers are cached for 5 minutes |
| **One adapter per data source** behind a shared interface (`providers/base.py`) | A new registrar is one new file; nothing else changes |
| **Never invent data.** A failed registrar is listed as "didn't respond"; an unsupported registry gives "unknown" with a reason; demo data is labeled | Spec §13: "show an error or unavailable status rather than inventing a price" |
| **The AI only suggests.** Every idea is re-checked with RDAP and priced from real lists | The model can't be trusted on availability or price. Spec §10 |
| **AI falls back to simple rules** when it has no key, fails, times out or declines | Suggestions never break |
| **Saving is best-effort** | If the database is down, users still get results |
| **Daily snapshot of every registrar's full price list** | Price history grows for every extension, not only searched ones |
| **nginx in front of everything** | One address for the site and API (no CORS issues), rate limiting, security headers, database never exposed |

## Deployment

```mermaid
flowchart TB
    subgraph pc["Windows PC (VMware Workstation, NAT)"]
        subgraph csvm["CloudStack VM (Ubuntu, 192.168.176.128)"]
            cs["CloudStack management<br/>+ KVM host"]
            subgraph net["Isolated network Domain-net"]
                vr["Virtual router<br/>public IP 192.168.176.152<br/>firewall + port forwarding 22, 80"]
                subgraph vm["VM domaincompare (Ubuntu, 10.1.1.150)"]
                    compose["docker compose<br/>web (nginx) · backend · db"]
                end
            end
        end
    end
    lan([Other devices on the same Wi-Fi]) -- "PC address, port 80<br/>(VMware NAT port forward)" --> vr
    vr --> compose
```

Production uses `docker-compose.prod.yml`: three containers, `restart: unless-stopped`, only port 80 published. See the [deploy guide](../deploy/README.md) for setup and updates.
