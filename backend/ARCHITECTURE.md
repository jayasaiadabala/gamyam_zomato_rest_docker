# Backend architecture

The Django app keeps a strict separation between HTTP, business logic, scheduling,
and discovery internals, while a standalone Celery worker (`zomato_platform/worker/`)
executes combined restaurant scraping tasks and writes directly to PostgreSQL
without any Django imports.

```text
scraper_app/
├── views/                      # ALL DRF views (API + auth) in one folder
│   ├── dashboard.py
│   ├── exports.py
│   ├── google.py
│   ├── current_user.py
│   ├── jobs.py
│   └── locations.py
├── serializers/                # ALL serializers in one folder
│   ├── job.py
│   └── location.py
├── api/
│   └── urls.py                 # API routes only
├── auth/
│   ├── drf_auth.py             # Session auth
│   ├── permissions.py          # IsScraperAuthenticated
│   ├── session.py              # Scraper session helpers
│   └── urls.py                 # Auth routes only
├── constants/                  # Shared job/task statuses and queue defaults
├── models/                     # One model per module
├── notifications/              # Slack payloads and delivery
├── scraper/                    # Zomato location + discovery HTTP/parsing (no DB writes)
├── services/                   # Business logic used by views and Celery scheduler
│   ├── job_service.py          # Job lifecycle: create, terminate, totals, failures
│   ├── discovery_service.py    # Background-thread discovery orchestration
│   ├── notification_service.py # Slack event claims + terminated checks
│   ├── queue_service.py        # Celery send_task publisher (zomato_scraper_queue, on_commit)
│   ├── scheduler_service.py    # Batched pending dispatcher + 3m retry scheduler
│   ├── stats_service.py        # Dashboard payloads
│   ├── export_service.py       # CSV query/filename preparation
│   └── location_service.py     # View-facing location helpers
├── utils/                      # Small shared helpers (datetime, CSV rows)
└── producers/
    └── scheduler.py            # Beat-triggered producer tasks on zomato_beat_queue
```

## Execution flow

1. **Discovery (background thread in `backend/`):** Clicking Start Scrape launches
   `discovery_service.start_discovery_in_background` in a daemon thread and persists
   restaurants plus 1 combined `pending` task (`task_type="restaurant"`) per restaurant.
2. **Celery Beat (`DatabaseScheduler`):** Triggers `dispatch_pending_scrape_tasks` and
   `retry_failed_scrape_tasks` on schedule onto `zomato_beat_queue`.
3. **Backend Producer Celery (`zomato_beat_queue`):** Consumes Beat's trigger, reads
   PostgreSQL, and pushes `zomato_worker.process_restaurant` tasks into
   `zomato_scraper_queue`.
4. **Standalone Scraper Worker (`zomato_platform/worker/`, `zomato_scraper_queue`):**
   Consumes `zomato_worker.process_restaurant` from `zomato_scraper_queue`, extracts both
   details and paginated reviews, checks termination, and writes directly to PostgreSQL via
   `psycopg` (zero Django imports).

## Checks

```bash
./venv/bin/python manage.py check
USE_SQLITE=true ./venv/bin/python manage.py makemigrations --check --dry-run
```
