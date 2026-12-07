from celery import shared_task
from django.conf import settings

from scraper_app.constants import DEFAULT_SCHEDULER_QUEUE, QUEUE_PRIORITY_CONTROL
from scraper_app.services.scheduler_service import dispatch_pending_tasks, retry_failed_tasks

SCHEDULER_QUEUE = getattr(settings, "CELERY_SCHEDULER_QUEUE", DEFAULT_SCHEDULER_QUEUE)


@shared_task(
    name="scraper_app.producers.scheduler.dispatch_pending_scrape_tasks",
    queue=SCHEDULER_QUEUE,
    priority=QUEUE_PRIORITY_CONTROL,
    ignore_result=True,
)
def dispatch_pending_scrape_tasks(batch_size=None):
    return dispatch_pending_tasks(batch_size=batch_size)


@shared_task(
    name="scraper_app.producers.scheduler.retry_failed_scrape_tasks",
    queue=SCHEDULER_QUEUE,
    priority=QUEUE_PRIORITY_CONTROL,
    ignore_result=True,
)
def retry_failed_scrape_tasks(cooldown_seconds=None, max_retries=None):
    return retry_failed_tasks(cooldown_seconds=cooldown_seconds, max_retries=max_retries)
