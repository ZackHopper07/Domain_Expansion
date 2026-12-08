# Deploying PriceMyDomain on a Linux server (e.g. a CloudStack VM)

Everything runs in Docker: nginx (website + `/api` proxy), FastAPI and PostgreSQL. Only port 80 is opened.

## 1. Install Docker on the VM (Ubuntu)

```bash
sudo apt update
sudo apt install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```

Log out and back in so `docker` works without `sudo`, then check:

```bash
docker --version
docker compose version
```

## 2. Get the code

```bash
git clone https://github.com/ZackHopper07/Domain_Expansion.git
cd Domain_Expansion
git switch feat/backend-fastapi     # until it's merged into main
```

## 3. Set the database password

```bash
echo "POSTGRES_PASSWORD=$(openssl rand -hex 24)" > .env
chmod 600 .env
```

Add the registrar API keys to the same file (`.env` is git-ignored; don't commit it):

```bash
nano .env      # add NAMESILO_API_KEY=..., DYNADOT_API_KEY=... and AI_API_KEY=...
```

Some registrars only accept API calls from IP addresses you've allowed in their API settings. If a registrar shows "Couldn't load … price list", check that the server's public IP is allowed.

## 4. Start it

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

The first build takes a few minutes. Check it:

```bash
docker compose -f docker-compose.prod.yml ps
curl http://localhost/api/health
```

The site is now at `http://<VM-IP>/`, and the API docs are at `http://<VM-IP>/docs`.

## Updating after new commits

```bash
git pull
docker compose -f docker-compose.prod.yml up -d --build
```

## Useful commands

| What | Command |
|---|---|
| See logs | `docker compose -f docker-compose.prod.yml logs -f --tail 100` |
| Stop | `docker compose -f docker-compose.prod.yml down` |
| Stop **and delete the database** | `docker compose -f docker-compose.prod.yml down -v` |

The containers restart on their own after a reboot.

## Settings (in `.env`)

| Setting | Default | Meaning |
|---|---|---|
| `POSTGRES_PASSWORD` | (required) | Database password |
| `WEB_PORT` | `80` | Port the site listens on |
| `AVAILABILITY` | `rdap` | `rdap` = real registry lookups, `demo` = sample data |
| `PROVIDERS` | `porkbun,namesilo,dynadot` | Registrars to compare. `demo` = sample data |
| `PRICE_SNAPSHOTS` | `true` | Save every registrar's prices once a day for the price-history chart |
| `PRICE_SNAPSHOT_HOUR_UTC` | `1` | Hour of the day (UTC) the daily price snapshot runs |
| `AI_API_KEY` | (empty) | Anthropic API key for AI name suggestions. Empty = simple rule-based ideas |
| `AI_MODEL` | `claude-opus-5-5` | Model used for name suggestions |
| `NAMESILO_API_KEY` | (empty) | NameSilo API key. Empty = NameSilo is skipped |
| `DYNADOT_API_KEY` | (empty) | Dynadot API key. Empty = Dynadot is skipped |

The VM needs outbound internet access for the RDAP availability checks.
