import logging
import threading
import time

import redis

import config

logger = logging.getLogger(__name__)

SCRAPER_QUEUE_METRIC_KEYS = {
    "succeeded": "zomato:ts:scraper_queue:succeeded",
    "failed": "zomato:ts:scraper_queue:failed",
}

_client = None
_client_lock = threading.Lock()
_keys_ensured = False
_last_error_logged_at = 0.0
_LOG_COOLDOWN_SECONDS = 60.0


def _ensure_series_keys(client):
    global _keys_ensured
    if _keys_ensured:
        return
    for evt, evt_key in SCRAPER_QUEUE_METRIC_KEYS.items():
        try:
            client.ts().create(
                evt_key,
                retention_msecs=config.METRICS_RETENTION_MS,
                labels={
                    "app": "zomato_platform",
                    "queue": config.CELERY_SINGLE_QUEUE,
                    "event": evt,
                },
                duplicate_policy="sum",
            )
        except redis.exceptions.ResponseError as exc:
            if "already exists" not in str(exc).lower():
                raise
    _keys_ensured = True


def _get_client():
    global _client
    if _client is not None:
        return _client
    with _client_lock:
        if _client is None:
            if not config.REDIS_URL:
                return None
            _client = redis.Redis.from_url(
                config.REDIS_URL,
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
    """Record a discrete worker task outcome in RedisTimeSeries without blocking callers."""
    if not config.METRICS_ENABLED:
        return False

    key = SCRAPER_QUEUE_METRIC_KEYS.get(event)
    if not key:
        return False

    try:
        client = _get_client()
        if client is None:
            return False

        _ensure_series_keys(client)

        labels = {
            "app": "zomato_platform",
            "queue": config.CELERY_SINGLE_QUEUE,
            "event": event,
        }
        client.ts().add(
            key,
            "*",
            int(count),
            retention_msecs=config.METRICS_RETENTION_MS,
            labels=labels,
            duplicate_policy="sum",
            on_duplicate="sum",
        )
        return True
    except Exception as exc:
        _log_metric_error(f"Failed to record RedisTimeSeries metric '{key}'", exc)
        return False
