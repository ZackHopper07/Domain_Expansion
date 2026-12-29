# PriceMyDomain frontend

React (JavaScript) + plain CSS, built with Vite. Uses the browser's built-in `fetch` to talk to the FastAPI backend.

**Project documentation** (report, architecture, database, API, tests): see [`docs/`](docs/README.md).

## Run it

```bash
npm install
npm run dev
```

## Demo data vs. the real backend

Accounts always require FastAPI, even with sample domain data. For local accounts, use the backend settings below and open the frontend at `http://localhost:5173`. Keep both URLs on localhost. The backend creates the user and session tables on startup.

For deployment, rebuild both web and backend containers and serve the website and its API together over HTTPS. Plain HTTP on a LAN IP disables the forms. See [account API](docs/api.md#accounts).

By default the site uses sample data from `src/api/mock.js` and shows a "Demo mode" banner. The FastAPI backend and PostgreSQL live in [`backend/`](backend/README.md); see its README to run them. To put the whole site on a server, see [`deploy/README.md`](deploy/README.md).

To switch to the backend, copy `.env.example` to `.env` and set:

```
VITE_USE_MOCK=false
VITE_API_BASE_URL=http://localhost:8000
```

## Endpoints the frontend expects

### Local dashboard

From the project root, start FastAPI with `backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000` and run `npm run dev` separately. For local SQLite use `DATABASE_URL=sqlite+aiosqlite:///./dev.db` in backend/.env. Open http://localhost:5173 and sign in with a local account. The Dashboard button opens saved domains, recent searches, price alerts and profile settings.

Enable price alerts per saved domain. With real providers and `PRICE_SNAPSHOTS=true`, the backend compares first-year USD extension prices at startup and daily while running. Each registrar's first known quote sets its baseline. A lower quote creates an in-app notification. Missing quotes and demo prices are ignored. The signed-in site refreshes notifications every minute while visible.

### Domain API

| Call | Endpoint |
|---|---|
| Search a domain | `POST /api/domains/search` with `{ "domain": "mybusiness.com" }` |
| Alternative names | `POST /api/recommendations` with `{ "domain": "mybusiness.com" }` |
| Price history | `GET /api/price-history/{domain}` |

The response shapes are exactly what `src/api/mock.js` returns. Match those fields in FastAPI and the UI works unchanged.

## Where things live

- `src/App.jsx`: page layout, search state, `?q=` shareable links
- `src/components/`: one component per section, each with its own CSS file
- `src/api/client.js`: switches between mock data and the real API
- `src/utils/`: domain validation and price math
- `src/index.css`: brand colors and shared styles
