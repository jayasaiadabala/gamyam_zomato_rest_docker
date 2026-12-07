import logging
import threading
import time

from django.conf import settings
import redis

logger = logging.getLogger(__name__)

SCRAPER_QUEUE_METRIC_KEYS = {
    "queued": "zomato:ts:scraper_queue:queued",
}

_client = None
_client_lock = threading.Lock()
_last_error_logged_at = 0.0
_LOG_COOLDOWN_SECONDS = 60.0


def _get_client():
    global _client
    if _client is not None:
        return _client
    with _client_lock:
        if _client is None:
            redis_url = getattr(settings, "REDIS_URL", "")
            if not redis_url:
                return None
            _client = redis.Redis.from_url(
                redis_url,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
    return _client


def _log_metric_error(message, exc):
    global _last_error_logged_at
    now = time.monotonic()
    if now - _last_error_logged_at >= _LOG_COOLDOWN_SECONDS:
        _last_error_logged_at = now
        logger.warning("%s: %s", message, exc)


def increment_scraper_queue_metric(event, count=1):
    """Record a discrete event count in RedisTimeSeries without blocking callers."""
    if not getattr(settings, "METRICS_ENABLED", True):
        return False

    key = SCRAPER_QUEUE_METRIC_KEYS.get(event)
    if not key:
        return False

    try:
        client = _get_client()
        if client is None:
            return False

        retention_msecs = int(getattr(settings, "METRICS_RETENTION_MS", 604800000))
        labels = {
            "app": "zomato_platform",
            "queue": getattr(settings, "CELERY_SINGLE_QUEUE", "zomato_scraper_queue"),
            "event": event,
        }
        client.ts().add(
            key,
            "*",
            int(count),
            retention_msecs=retention_msecs,
            labels=labels,
            duplicate_policy="sum",
            on_duplicate="sum",
        )
        return True
    except Exception as exc:
        _log_metric_error(f"Failed to record RedisTimeSeries metric '{key}'", exc)
        return False
