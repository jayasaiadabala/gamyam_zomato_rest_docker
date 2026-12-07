# Zomato Scraper Platform

A containerized full-stack platform for discovering Zomato restaurants by location and scraping restaurant details and paginated reviews asynchronously, with real-time queue monitoring in **Grafana** backed by **Redis 8 (RedisTimeSeries)**.

---

## Architecture

```mermaid
flowchart LR
    U["Browser<br/>React UI (:5173)"] -->|"HTTP / Auth / API"| F["frontend (Vite :5173)"]
    F -->|"/api, /auth proxy"| B["backend (Django + DRF :8000)"]
    B -->|"Discovery thread<br/>writes jobs + pending tasks"| P[("postgres (PG 16 :5432)")]

    BT["beat (DatabaseScheduler)"] -->|"60s dispatch / 180s retry<br/>zomato_beat_queue"| RMQ["rabbitmq (:5672 / UI :15672)"]
    RMQ --> BW["beat_worker (c=1)"]
    BW -->|"Queries pending/failed tasks"| P
    BW -->|"Publishes process_restaurant<br/>zomato_scraper_queue"| RMQ
    BW -->|"+1 queued"| RDS["redis (Redis 8 TimeSeries :6380->6379)"]

    RMQ -->|"Consumes zomato_scraper_queue"| W["worker (Standalone Python, c=4)"]
    W -->|"Writes details & reviews directly"| P
    W -->|"+1 succeeded / +1 failed"| RDS

    RDS -->|"TS.RANGE (60s sum buckets)"| G["grafana (:3000)"]
```

### How It Works

1. **Discovery (`backend`):** Starting a scrape via `POST /api/scrape/start/` creates a `ScrapeJob` and runs restaurant discovery in a background daemon thread. Each discovered restaurant is persisted with one combined `ScrapeTask` (`task_type="restaurant"`, `status="pending"`).
2. **Scheduling & Dispatch (`beat` + `beat_worker`):**
   - `beat` uses `django_celery_beat.schedulers:DatabaseScheduler` and triggers periodic control tasks on `zomato_beat_queue`:
     - **`dispatch-pending-scrape-tasks` (every 60s):** Claims up to `30` pending tasks (`SCRAPER_DISPATCH_BATCH_SIZE`) for active jobs, marks them `queued`, and enqueues `zomato_worker.process_restaurant` onto `zomato_scraper_queue`.
     - **`retry-failed-scrape-tasks` (every 180s):** Marks tasks with `retry_count >= 2` (`SCRAPER_MAX_TASK_RETRIES`) as `permanently_failed`, and re-queues failed tasks past the 180s cooldown back onto `zomato_scraper_queue`.
   - Every successful publish to `zomato_scraper_queue` emits `+1` to `zomato:ts:scraper_queue:queued`.
3. **Scraping (`worker`):** Standalone Python Celery worker (no Django dependency) consuming `zomato_scraper_queue` (default concurrency `4`, `prefetch_multiplier=1`). It extracts restaurant details and paginated reviews, writes directly to PostgreSQL via `psycopg`, sends Slack completion notifications when configured, and records `+1` to `zomato:ts:scraper_queue:succeeded` or `zomato:ts:scraper_queue:failed`.
4. **Monitoring (`redis` + `grafana`):** Redis 8 stores per-attempt time-series events (`duplicate_policy="sum"`, 7-day retention). Grafana auto-provisions the `RedisTimeSeries` datasource and **Zomato Scraper Queue Monitor** dashboard with a per-minute line graph and side count tiles.

---

## Services & Ports

| Service | Tech / Image | Container Port | Host Port | Persistent Volume |
| :--- | :--- | :---: | :---: | :--- |
| **`frontend`** | Node 20 / React 19 + Vite 6 + Tailwind v4 | `5173` | `5173` | — |
| **`backend`** | Python 3.10 / Django + DRF | `8000` | `8000` | — |
| **`beat`** | Celery Beat (`DatabaseScheduler`) | — | — | — |
| **`beat_worker`** | Celery Worker (`zomato_beat_queue`, `-c 1`) | — | — | — |
| **`worker`** | Standalone Celery Worker (`zomato_scraper_queue`, `-c 4`) | — | — | — |
| **`postgres`** | `postgres:16-alpine` | `5432` | `5432` | `zomato_platform_postgres_data` |
| **`rabbitmq`** | `rabbitmq:3.13-management-alpine` | `5672`, `15672` | `5672`, `15672` | `zomato_platform_rabbitmq_data` |
| **`redis`** | `redis:8-alpine` (native RedisTimeSeries) | `6379` | `6380` (`REDIS_HOST_PORT`) | `zomato_platform_redis_data` |
| **`grafana`** | `grafana/grafana:latest` + `redis-datasource` | `3000` | `3000` | `zomato_platform_grafana_data` |

---

## Project Structure

```text
zomato_platform/
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.example
│   ├── manage.py
│   ├── config/                 # Django settings, URLs, Celery app
│   └── scraper_app/
│       ├── api/                # API URL routing
│       ├── auth/               # Google OAuth & session authentication
│       ├── constants/          # Job, task, queue, and priority constants
│       ├── migrations/         # Schema + django_celery_beat periodic task seeds
│       ├── models/             # ScrapeJob, ScrapeRestaurant, ScrapeReview, ScrapeTask
│       ├── notifications/      # Slack webhook helpers
│       ├── producers/          # Beat producer tasks on zomato_beat_queue
│       ├── scraper/            # Location resolution & restaurant discovery
│       ├── serializers/
│       ├── services/           # Discovery, dispatch/retry, stats, export, Redis metrics
│       └── views/
├── worker/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .env.example
│   ├── celery_app.py           # Standalone Celery worker app (zomato_scraper_queue)
│   ├── config.py               # Worker env/config loader
│   ├── db.py                   # Direct psycopg PostgreSQL persistence
│   ├── metrics.py              # Standalone RedisTimeSeries outcome emitter
│   ├── notifications.py        # Direct Slack completion webhook
│   ├── tasks.py                # zomato_worker.process_restaurant
│   └── scraper/                # HTTP client, details & paginated review scrapers
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.js          # Dev server + /api & /auth proxy
│   └── src/
└── monitoring/
    └── grafana/
        ├── dashboards/
        │   └── scraper_queue_monitor.json
        └── provisioning/
            ├── dashboards/dashboards.yml
            └── datasources/redis.yml
```

---

## Quick Start (Docker Compose)

### 1. Configure Environment Files

Ensure `backend/.env` and `worker/.env` exist (you can copy from `.env.example` if setting up a fresh clone):

```bash
cp backend/.env.example backend/.env
cp worker/.env.example worker/.env
```

Update credentials/tokens as needed in `backend/.env` and `worker/.env` (both must share the same PostgreSQL credentials, `SCRAPER_MAX_TASK_RETRIES`, `SLACK_WEBHOOK_URL`, and `ZOMATO_COOKIE`).

### 2. Build and Start All Containers

```bash
COMPOSE_BAKE=false docker compose up --build -d
```

*(If your shell reports permission denied on `/var/run/docker.sock` after adding your user to the `docker` group, run `newgrp docker` in that terminal or log out and back in.)*

### 3. Create a Django Admin User

```bash
docker compose exec backend python manage.py createsuperuser
```

### 4. Access the Applications

- **Frontend App:** http://localhost:5173
- **Backend / Django Admin:** http://127.0.0.1:8000/admin/
- **Grafana Monitor:** http://localhost:3000 (`admin` / `admin` by default) → **Dashboards → Zomato Scraper → Zomato Scraper Queue Monitor**
- **RabbitMQ Management UI:** http://localhost:15672 (`guest` / `guest`)

---

## API & Auth Endpoints

### Auth (`/auth/`)
- `GET /auth/google/login/` — Initiate Google OAuth login
- `GET /auth/google/callback/` — Google OAuth callback
- `POST /auth/google/logout/` — Log out current session
- `GET /auth/me/` — Current authenticated user profile

### Scraper API (`/api/`)
- `GET /api/locations/search/` — Search Zomato locations
- `POST /api/locations/resolve/` — Resolve location metadata / coordinates
- `POST /api/scrape/start/` — Create job and start background discovery
- `POST /api/scrape/terminate/` — Terminate an active scrape job
- `GET /api/dashboard/stats/` — Job, task, restaurant, and Celery worker stats
- `GET /api/export/csv/` — Export scraped restaurant data as CSV

---

## Configuration & Tuning

### Key Environment Variables

| Variable | Default | Where | Purpose |
| :--- | :--- | :--- | :--- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `zomato_scraper` / `postgres` | `backend/.env`, `worker/.env` | PostgreSQL connection & container initialization |
| `CELERY_WORKER_CONCURRENCY` | `4` | `worker/.env` | Concurrent worker processes on `zomato_scraper_queue` |
| `CELERY_WORKER_PREFETCH_MULTIPLIER` | `1` | `backend` & `worker` | Tasks prefetched per worker process |
| `SCRAPER_DISPATCH_BATCH_SIZE` | `30` | `backend/config/settings.py` | Pending tasks claimed per 60s Beat tick |
| `SCRAPER_DISPATCH_INTERVAL_SECONDS` | `60` | `backend/config/settings.py` | Dispatch interval |
| `SCRAPER_RETRY_INTERVAL_SECONDS` | `180` | `backend/config/settings.py` | Cooldown & retry sweep interval |
| `SCRAPER_MAX_TASK_RETRIES` | `2` | `backend` & `worker` | Retries before marking `permanently_failed` |
| `REDIS_URL` | `redis://redis:6379/0` (Compose) | `docker-compose.yml` | RedisTimeSeries connection URL |
| `REDIS_HOST_PORT` | `6380` | Host env | Host port mapped to Redis `6379` (avoids host `6379` clash) |
| `METRICS_ENABLED` | `True` | `backend` & `worker` | Toggle RedisTimeSeries recording |
| `METRICS_RETENTION_MS` | `604800000` (7 days) | `backend` & `worker` | Sample retention window in milliseconds |
| `GRAFANA_ADMIN_USER`, `GRAFANA_ADMIN_PASSWORD` | `admin` / `admin` | Host env | Grafana login credentials |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI` | — | `backend/.env` | Google OAuth settings |
| `SLACK_WEBHOOK_URL` | — | `backend/.env`, `worker/.env` | Optional Slack job notifications |
| `ZOMATO_COOKIE` | — | `backend/.env`, `worker/.env` | Optional Zomato cookie header |

### Changing Celery Concurrency

1. Update `CELERY_WORKER_CONCURRENCY` in `worker/.env` (for example, `CELERY_WORKER_CONCURRENCY=8`).
2. Recreate the `worker` container so Compose reloads `env_file` (no image rebuild required):
   ```bash
   docker compose up -d worker
   ```
   Or scale horizontally across multiple worker containers:
   ```bash
   docker compose up -d --scale worker=2
   ```
3. To change `beat_worker` concurrency, adjust `-c 1` in `docker-compose.yml` and run `docker compose up -d beat_worker`.

---

## Monitoring & Common Operations

### Inspect RedisTimeSeries Metrics Directly

```bash
docker compose exec redis redis-cli TS.RANGE zomato:ts:scraper_queue:queued - + AGGREGATION sum 60000
docker compose exec redis redis-cli TS.RANGE zomato:ts:scraper_queue:succeeded - + AGGREGATION sum 60000
docker compose exec redis redis-cli TS.RANGE zomato:ts:scraper_queue:failed - + AGGREGATION sum 60000
```

### Useful Docker Compose Commands

```bash
# View live logs
docker compose logs -f backend beat beat_worker worker

# Restart Grafana after editing monitoring/grafana/dashboards/scraper_queue_monitor.json
docker compose restart grafana

# Stop containers (preserves containers and volumes)
docker compose stop

# Stop and remove containers + network (preserves postgres/rabbitmq/redis/grafana volumes)
docker compose down

# Full reset including all persisted volumes (destructive)
docker compose down -v
```

---

## Local Development (Without Docker)

Assuming PostgreSQL, RabbitMQ, and Redis 8 (for TimeSeries) are running locally:

```bash
# 1. Backend API
cd backend
venv/bin/python manage.py migrate
venv/bin/python manage.py runserver

# 2. Celery Beat & Beat Producer Worker (separate terminals in backend/)
venv/bin/celery -A config beat -l info
venv/bin/celery -A config worker -Q zomato_beat_queue -c 1 -n beat_worker@%h -l info

# 3. Standalone Scraper Worker (in worker/)
cd ../worker
venv/bin/celery -A celery_app worker -Q zomato_scraper_queue -n scraper@%h -l info

# 4. Frontend (in frontend/)
cd ../frontend
npm run dev
```
