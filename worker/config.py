import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent


def _load_env_file(env_path):
    if load_dotenv is not None:
        load_dotenv(env_path, override=False)
        return
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key:
            os.environ.setdefault(key, value)


_load_env_file(BASE_DIR / ".env")

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "pyamqp://guest:guest@localhost:5672//")
CELERY_SINGLE_QUEUE = os.environ.get("CELERY_SINGLE_QUEUE", "zomato_scraper_queue")
CELERY_QUEUE_MAX_PRIORITY = int(os.environ.get("CELERY_QUEUE_MAX_PRIORITY", 10))
CELERY_TASK_DEFAULT_PRIORITY = int(os.environ.get("CELERY_TASK_DEFAULT_PRIORITY", 5))
CELERY_WORKER_CONCURRENCY = int(os.environ.get("CELERY_WORKER_CONCURRENCY", 4))
CELERY_WORKER_PREFETCH_MULTIPLIER = int(os.environ.get("CELERY_WORKER_PREFETCH_MULTIPLIER", 1))

POSTGRES_DB = os.environ.get("POSTGRES_DB", "zomato_scraper")
POSTGRES_USER = os.environ.get("POSTGRES_USER", "postgres")
POSTGRES_PASSWORD = os.environ.get("POSTGRES_PASSWORD", "jay")
POSTGRES_HOST = os.environ.get("POSTGRES_HOST", "127.0.0.1")
POSTGRES_PORT = int(os.environ.get("POSTGRES_PORT", "5432"))

SCRAPER_MAX_TASK_RETRIES = int(os.environ.get("SCRAPER_MAX_TASK_RETRIES", 2))
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL", "")
ZOMATO_COOKIE = os.environ.get("ZOMATO_COOKIE", "")

REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
METRICS_ENABLED = os.environ.get("METRICS_ENABLED", "True").lower() == "true"
METRICS_RETENTION_MS = int(os.environ.get("METRICS_RETENTION_MS", 604800000))
