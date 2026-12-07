from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from scraper_app.constants import (
    DEFAULT_DISPATCH_BATCH_SIZE,
    DEFAULT_RETRY_INTERVAL_SECONDS,
    JOB_STATUS_PROCESSING,
    MAX_TASK_RETRIES,
    TASK_STATUS_FAILED,
    TASK_STATUS_PENDING,
    TASK_STATUS_PERMANENTLY_FAILED,
    TASK_STATUS_QUEUED,
    TASK_TYPE_RESTAURANT,
)
from scraper_app.models import ScrapeTask
from scraper_app.services.job_service import refresh_job_totals
from scraper_app.services.queue_service import enqueue_restaurant_task


def _with_row_lock(queryset):
    if connection.features.has_select_for_update_skip_locked:
        return queryset.select_for_update(skip_locked=True)
    return queryset


def _enqueue_task(task, revert_status, revert_retry_count=None):
    def _revert(_exc):
        update_kwargs = {"status": revert_status}
        if revert_retry_count is not None:
            update_kwargs["retry_count"] = revert_retry_count
        ScrapeTask.objects.filter(
            task_uuid=task.task_uuid,
            status=TASK_STATUS_QUEUED,
        ).update(**update_kwargs)

    enqueue_restaurant_task(task.task_uuid, on_error=_revert)


def _resolve_setting(override_value, setting_name, default_value):
    if override_value is not None:
        return int(override_value)
    configured = getattr(settings, setting_name, None)
    return int(configured if configured is not None else default_value)


def dispatch_pending_tasks(batch_size=None):
    """Claim up to `batch_size` pending combined tasks for active processing jobs and enqueue them."""
    limit = _resolve_setting(batch_size, "SCRAPER_DISPATCH_BATCH_SIZE", DEFAULT_DISPATCH_BATCH_SIZE)
    if limit <= 0:
        return {"queued": 0, "restaurant": 0}

    now = timezone.now()

    with transaction.atomic():
        qs = (
            _with_row_lock(ScrapeTask.objects)
            .filter(
                scrape__status=JOB_STATUS_PROCESSING,
                task_type=TASK_TYPE_RESTAURANT,
                status=TASK_STATUS_PENDING,
                completed=False,
            )
            .order_by("scrape_time", "task_uuid")
        )
        claimed = list(qs[:limit])
        if not claimed:
            return {"queued": 0, "restaurant": 0}

        claimed_ids = [t.task_uuid for t in claimed]
        ScrapeTask.objects.filter(task_uuid__in=claimed_ids).update(
            status=TASK_STATUS_QUEUED,
            scrape_time=now,
        )

        for task in claimed:
            _enqueue_task(task, revert_status=TASK_STATUS_PENDING)

    return {
        "queued": len(claimed),
        "restaurant": len(claimed),
    }


def retry_failed_tasks(cooldown_seconds=None, max_retries=None):
    """Requeue failed combined restaurant tasks for active processing jobs after the configured cooldown."""
    cooldown = _resolve_setting(
        cooldown_seconds,
        "SCRAPER_RETRY_INTERVAL_SECONDS",
        DEFAULT_RETRY_INTERVAL_SECONDS,
    )
    retries_limit = _resolve_setting(max_retries, "SCRAPER_MAX_TASK_RETRIES", MAX_TASK_RETRIES)
    now = timezone.now()
    cutoff = now - timedelta(seconds=cooldown)

    requeued = 0
    exhausted_job_ids = set()

    with transaction.atomic():
        exhausted = list(
            _with_row_lock(ScrapeTask.objects).filter(
                scrape__status=JOB_STATUS_PROCESSING,
                task_type=TASK_TYPE_RESTAURANT,
                status=TASK_STATUS_FAILED,
                completed=False,
                retry_count__gte=retries_limit,
            )
        )
        if exhausted:
            exhausted_ids = [t.task_uuid for t in exhausted]
            ScrapeTask.objects.filter(task_uuid__in=exhausted_ids).update(
                status=TASK_STATUS_PERMANENTLY_FAILED,
                scrape_time=now,
            )
            exhausted_job_ids.update(t.scrape_id for t in exhausted)

        eligible = list(
            _with_row_lock(ScrapeTask.objects)
            .filter(
                scrape__status=JOB_STATUS_PROCESSING,
                task_type=TASK_TYPE_RESTAURANT,
                status=TASK_STATUS_FAILED,
                completed=False,
                retry_count__lt=retries_limit,
                scrape_time__lte=cutoff,
            )
            .order_by("scrape_time", "task_uuid")
        )
        for task in eligible:
            prev_retry_count = task.retry_count
            task.retry_count = prev_retry_count + 1
            task.status = TASK_STATUS_QUEUED
            task.scrape_time = now
            task.save(update_fields=["retry_count", "status", "scrape_time"])
            _enqueue_task(
                task,
                revert_status=TASK_STATUS_FAILED,
                revert_retry_count=prev_retry_count,
            )
            requeued += 1

    for scrap_uuid in exhausted_job_ids:
        refresh_job_totals(scrap_uuid)

    return {
        "requeued": requeued,
        "permanently_failed": len(exhausted_job_ids),
    }
