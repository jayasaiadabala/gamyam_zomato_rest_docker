import json

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from scraper_app.constants import (
    ACTIVE_JOB_STATUSES,
    JOB_STATUS_COMPLETED,
    JOB_STATUS_DISCOVERING,
    JOB_STATUS_PROCESSING,
    JOB_STATUS_QUEUED,
    JOB_STATUS_TERMINATED,
    MAX_TASK_RETRIES,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    TASK_STATUS_PENDING,
    TASK_STATUS_PERMANENTLY_FAILED,
    TASK_TYPE_DETAILS,
    TASK_TYPE_RESTAURANT,
    TASK_TYPE_REVIEWS,
    TERMINAL_TASK_STATUSES,
)
from scraper_app.models import ScrapeJob, ScrapeRestaurant, ScrapeTask
from scraper_app.services.access_service import user_can_access_job
from scraper_app.services.notification_service import (
    notify_job_completed,
    notify_job_terminated,
)


def get_job_failure_summary(scrap_uuid):
    failed_qs = (
        ScrapeTask.objects.select_related("restaurant")
        .filter(scrape_id=scrap_uuid, status=TASK_STATUS_PERMANENTLY_FAILED)
        .order_by("task_type", "restaurant__name", "task_uuid")
    )
    failed_tasks = []
    details_failed = 0
    reviews_failed = 0

    for task in failed_qs:
        if task.task_type == TASK_TYPE_DETAILS:
            details_failed += 1
        elif task.task_type == TASK_TYPE_REVIEWS:
            reviews_failed += 1
        elif task.task_type == TASK_TYPE_RESTAURANT:
            if task.details_completed:
                reviews_failed += 1
            else:
                details_failed += 1

        stage = "reviews" if (task.task_type == TASK_TYPE_REVIEWS or task.details_completed) else "details"
        failed_tasks.append(
            {
                "task_uuid": str(task.task_uuid),
                "task_type": task.task_type,
                "stage": stage,
                "restaurant_uuid": str(task.restaurant_id),
                "restaurant_name": (task.restaurant.name or task.restaurant.url) if task.restaurant else "",
                "restaurant_url": task.restaurant.url if task.restaurant else "",
                "retry_count": task.retry_count,
                "error_message": task.error_message,
            }
        )

    return {
        "failed_tasks_count": len(failed_tasks),
        "details_failed_count": details_failed,
        "reviews_failed_count": reviews_failed,
        "failed_tasks": failed_tasks,
    }


def refresh_job_totals(scrap_uuid):
    job = ScrapeJob.objects.filter(scrap_uuid=scrap_uuid).first()
    if not job:
        return

    has_combined = ScrapeTask.objects.filter(
        scrape_id=scrap_uuid,
        task_type=TASK_TYPE_RESTAURANT,
    ).exists()

    if has_combined:
        completed_restaurants = (
            ScrapeTask.objects.filter(
                scrape_id=scrap_uuid,
                task_type=TASK_TYPE_RESTAURANT,
                status=TASK_STATUS_COMPLETED,
            )
            .values("restaurant_id")
            .distinct()
            .count()
        )
    else:
        completed_restaurants = (
            ScrapeRestaurant.objects.filter(
                scrape_id=scrap_uuid,
                tasks__task_type=TASK_TYPE_DETAILS,
                tasks__status=TASK_STATUS_COMPLETED,
            )
            .filter(
                tasks__task_type=TASK_TYPE_REVIEWS,
                tasks__status=TASK_STATUS_COMPLETED,
            )
            .distinct()
            .count()
        )

    total_reviews = (
        ScrapeRestaurant.objects.filter(scrape_id=scrap_uuid)
        .aggregate(total=Sum("reviews_collected"))
        .get("total")
        or 0
    )

    task_counts = ScrapeTask.objects.filter(scrape_id=scrap_uuid).aggregate(
        total_tasks=Count("task_uuid"),
        completed_tasks=Count("task_uuid", filter=Q(status=TASK_STATUS_COMPLETED)),
        failed_tasks=Count("task_uuid", filter=Q(status=TASK_STATUS_PERMANENTLY_FAILED)),
    )

    update_fields = [
        "total_completed",
        "total_reviews",
        "total_tasks",
        "completed_tasks",
        "failed_tasks",
    ]
    job.total_completed = completed_restaurants
    job.total_reviews = total_reviews
    job.total_tasks = task_counts.get("total_tasks") or 0
    job.completed_tasks = task_counts.get("completed_tasks") or 0
    job.failed_tasks = task_counts.get("failed_tasks") or 0

    just_completed = False
    if job.status not in (
        JOB_STATUS_QUEUED,
        JOB_STATUS_DISCOVERING,
        JOB_STATUS_TERMINATED,
        JOB_STATUS_COMPLETED,
    ):
        has_unfinished = (
            ScrapeTask.objects.filter(scrape_id=scrap_uuid)
            .exclude(status__in=TERMINAL_TASK_STATUSES)
            .exists()
        )
        if not has_unfinished and job.total_discovered > 0:
            job.status = JOB_STATUS_COMPLETED
            job.scrap_complete_timing = timezone.now()
            update_fields.extend(["status", "scrap_complete_timing"])
            just_completed = True

    job.save(update_fields=update_fields)

    if just_completed:
        notify_job_completed(job, failure_summary=get_job_failure_summary(job.scrap_uuid))


def get_effective_max_retries():
    """Return max_retries from Admin PeriodicTask kwargs if set, else settings/constants."""
    try:
        from django_celery_beat.models import PeriodicTask

        raw_kwargs = (
            PeriodicTask.objects.filter(
                task__in=[
                    "scraper_app.producers.scheduler.retry_failed_scrape_tasks",
                    "scraper_app.workers.scheduler.retry_failed_scrape_tasks",
                    "retry_failed_tasks",
                ],
                enabled=True,
            )
            .values_list("kwargs", flat=True)
            .first()
        )
        if raw_kwargs:
            parsed = json.loads(raw_kwargs)
            if isinstance(parsed, dict) and parsed.get("max_retries") is not None:
                return int(parsed["max_retries"])
    except Exception:
        pass

    val = getattr(settings, "SCRAPER_MAX_TASK_RETRIES", None)
    return int(val if val is not None else MAX_TASK_RETRIES)


def _format_error_message(exc_or_message):
    if isinstance(exc_or_message, BaseException):
        msg = str(exc_or_message).strip()
        formatted = f"{type(exc_or_message).__name__}: {msg}" if msg else repr(exc_or_message)
    else:
        formatted = str(exc_or_message or "").strip() or "Unknown worker error"
    return formatted[:2000]


def record_task_failure(task, exc_or_message, stage=""):
    """Record a task failure; mark permanently failed once max retries are exhausted."""
    max_retries = get_effective_max_retries()
    now = timezone.now()

    task.completed = False
    task.error_message = _format_error_message(exc_or_message)
    task.scrape_time = now
    if stage == "reviews":
        task.details_completed = True
    elif stage == "details":
        task.details_completed = False
    task.status = (
        TASK_STATUS_PERMANENTLY_FAILED
        if task.retry_count >= max_retries
        else TASK_STATUS_FAILED
    )
    task.save(update_fields=["status", "completed", "details_completed", "error_message", "scrape_time"])
    refresh_job_totals(task.scrape_id)
    return task.status


def create_and_start_scrape_job(location_data, user=None):
    from scraper_app.services.discovery_service import start_discovery_in_background

    location_str = (
        location_data.get("address")
        or location_data.get("title")
        or location_data.get("city_name")
        or ""
    ).strip()
    source_url = (location_data.get("url") or "").strip()
    entity_id = str(location_data.get("entity_id") or "").strip()
    lat = location_data.get("lat")
    lng = location_data.get("lng")

    if not location_str and not source_url and not entity_id:
        raise ValueError("Please select a valid location first.")

    with transaction.atomic():
        active_jobs = ScrapeJob.objects.select_for_update().filter(status__in=ACTIVE_JOB_STATUSES)
        if user is not None:
            active_jobs = active_jobs.filter(started_by=user)
        else:
            active_jobs = active_jobs.filter(started_by__isnull=True)
        active_job = active_jobs.first()
        if active_job:
            return None, active_job

        job = ScrapeJob.objects.create(
            started_by=user,
            lat=lat,
            long=lng,
            location=location_str,
            status=JOB_STATUS_QUEUED,
            total_discovered=0,
            total_completed=0,
            total_reviews=0,
            entity_id=entity_id,
            source_url=source_url,
        )

        start_discovery_in_background(job.scrap_uuid, location_payload=location_data)

    return job, None


def terminate_job(scrap_uuid, user=None):
    job = ScrapeJob.objects.filter(scrap_uuid=scrap_uuid).first()
    if not job or not user_can_access_job(user, job):
        return {"error": "Scrape job not found.", "http_status": 404}

    if job.status not in ACTIVE_JOB_STATUSES:
        return {"error": "Job is not currently running.", "http_status": 400}

    job.status = JOB_STATUS_TERMINATED
    job.scrap_complete_timing = timezone.now()
    job.save(update_fields=["status", "scrap_complete_timing"])

    # Preserve unfinished work for a later requeue without touching completed rows.
    ScrapeTask.objects.filter(scrape=job, completed=False).update(status=TASK_STATUS_PENDING)

    notify_job_terminated(job)

    return {
        "data": {"status": "terminated", "scrap_uuid": str(job.scrap_uuid)},
        "http_status": 200,
    }


def mark_task_permanently_failed(task_uuid, task_type, exc):
    task = ScrapeTask.objects.select_related("scrape").filter(task_uuid=task_uuid).first()
    if task:
        task.status = TASK_STATUS_PERMANENTLY_FAILED
        task.completed = False
        task.error_message = _format_error_message(exc)
        task.scrape_time = timezone.now()
        task.save(update_fields=["status", "completed", "error_message", "scrape_time"])
        if task.scrape:
            refresh_job_totals(task.scrape.scrap_uuid)
