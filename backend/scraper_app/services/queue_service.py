import logging

from django.conf import settings
from django.db import transaction

from config.celery import app as celery_app
from scraper_app.constants import (
    DEFAULT_SINGLE_QUEUE,
    QUEUE_PRIORITY_RESTAURANT,
    WORKER_RESTAURANT_TASK_NAME,
)
from scraper_app.services.metrics_service import increment_scraper_queue_metric

logger = logging.getLogger(__name__)

SINGLE_QUEUE = getattr(settings, "CELERY_SINGLE_QUEUE", DEFAULT_SINGLE_QUEUE)


def _enqueue_after_commit(task_name, args, priority, on_error=None):
    """Schedule Celery task publish after the active DB transaction commits."""

    def _publish():
        try:
            celery_app.send_task(
                task_name,
                args=args,
                queue=SINGLE_QUEUE,
                priority=priority,
            )
            increment_scraper_queue_metric("queued")
        except Exception as exc:
            logger.exception("Failed to enqueue %s with args=%s", task_name, args)
            if on_error is not None:
                on_error(exc)
            else:
                raise

    transaction.on_commit(_publish)


def enqueue_restaurant_task(task_uuid, on_error=None):
    """Enqueue a combined restaurant scrape task for the standalone Celery worker."""
    _enqueue_after_commit(
        WORKER_RESTAURANT_TASK_NAME,
        args=[str(task_uuid)],
        priority=QUEUE_PRIORITY_RESTAURANT,
        on_error=on_error,
    )
