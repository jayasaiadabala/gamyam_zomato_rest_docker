import logging
import threading

from django.db import close_old_connections, transaction
from django.utils import timezone

from scraper_app.constants import (
    JOB_STATUS_COMPLETED,
    JOB_STATUS_DISCOVERING,
    JOB_STATUS_FAILED,
    JOB_STATUS_PROCESSING,
    JOB_STATUS_TERMINATED,
    TASK_STATUS_PENDING,
    TASK_TYPE_RESTAURANT,
)
from scraper_app.models import ScrapeJob, ScrapeRestaurant, ScrapeTask
from scraper_app.scraper.discovery import discover_restaurants_paginated
from scraper_app.scraper.text_utils import city_name_to_slug
from scraper_app.services.job_service import get_job_failure_summary, refresh_job_totals
from scraper_app.services.notification_service import (
    is_job_terminated,
    notify_job_completed,
    notify_job_failed,
    notify_job_started,
)

logger = logging.getLogger(__name__)


def execute_discovery_job(scrap_uuid, location_payload=None):
    job = ScrapeJob.objects.get(scrap_uuid=scrap_uuid)
    if is_job_terminated(scrap_uuid):
        return {"scrap_uuid": str(scrap_uuid), "status": "terminated"}

    now = timezone.now()
    first_start = job.scrap_start_timing is None
    job.status = JOB_STATUS_DISCOVERING
    if first_start:
        job.scrap_start_timing = now
    job.save(update_fields=["status", "scrap_start_timing"])

    if first_start:
        notify_job_started(job)

    city_slug = city_name_to_slug(job.location)
    loc_payload = dict(location_payload or {})
    loc_payload.setdefault("title", job.location)
    loc_payload.setdefault("lat", job.lat)
    loc_payload.setdefault("lng", job.long)
    loc_payload.setdefault("entity_id", job.entity_id or "0")
    loc_payload.setdefault("url", job.source_url)

    discovered_count = 0

    def handle_found_restaurant(url, name, card_meta=None):
        nonlocal discovered_count
        if is_job_terminated(scrap_uuid):
            raise InterruptedError("Scrape terminated.")

        discovered_count += 1
        meta = card_meta or {}
        now_ts = timezone.now()

        restaurant = ScrapeRestaurant.objects.filter(scrape_id=scrap_uuid, url=url).first()
        if not restaurant:
            restaurant = ScrapeRestaurant.objects.create(
                scrape=job,
                zomato_id=meta.get("zomato_id", ""),
                url=url,
                name=name or meta.get("name", ""),
                lat=job.lat,
                long=job.long,
                address=meta.get("address", ""),
                mobile_number="",
                cuisines=meta.get("cuisines", ""),
                dining_rating=meta.get("dining_rating"),
                delivery_rating=meta.get("delivery_rating"),
                dining_rating_count=meta.get("dining_rating_count"),
                delivery_rating_count=meta.get("delivery_rating_count"),
                cost_for_one=meta.get("cost_for_one", ""),
                distance=meta.get("distance", ""),
                rating_subtitle=meta.get("rating_subtitle", ""),
                image_url=meta.get("image_url", ""),
                reviews_collected=0,
                scrape_time=now_ts,
            )

        # Discovery persists 1 combined pending restaurant task; Beat dispatches it to the worker.
        rest_task, _ = ScrapeTask.objects.get_or_create(
            scrape=job,
            restaurant=restaurant,
            task_type=TASK_TYPE_RESTAURANT,
            defaults={
                "status": TASK_STATUS_PENDING,
                "completed": False,
                "details_completed": False,
                "scrape_time": now_ts,
            },
        )
        if not rest_task.completed and rest_task.status != TASK_STATUS_PENDING:
            rest_task.status = TASK_STATUS_PENDING
            rest_task.completed = False
            rest_task.scrape_time = now_ts
            rest_task.save(update_fields=["status", "completed", "scrape_time"])

        if discovered_count % 20 == 0:
            ScrapeJob.objects.filter(scrap_uuid=scrap_uuid).exclude(status=JOB_STATUS_TERMINATED).update(
                total_discovered=discovered_count,
                total_tasks=discovered_count,
            )

    try:
        total = discover_restaurants_paginated(
            city_name=job.location,
            city_slug=city_slug,
            target_url=job.source_url,
            on_restaurant_found=handle_found_restaurant,
            location_payload=loc_payload,
        )
        job.refresh_from_db()
        if job.status == JOB_STATUS_TERMINATED:
            job.total_discovered = total
            job.save(update_fields=["total_discovered"])
            return {"scrap_uuid": str(scrap_uuid), "status": "terminated"}

        job.total_discovered = total
        if total == 0:
            job.status = JOB_STATUS_COMPLETED
            job.scrap_complete_timing = timezone.now()
            job.save(update_fields=["total_discovered", "status", "scrap_complete_timing"])
            notify_job_completed(job, failure_summary=get_job_failure_summary(job.scrap_uuid))
        else:
            job.status = JOB_STATUS_PROCESSING
            job.save(update_fields=["total_discovered", "status"])
            refresh_job_totals(scrap_uuid)

        return {"scrap_uuid": str(scrap_uuid), "discovered": total}

    except InterruptedError:
        ScrapeJob.objects.filter(scrap_uuid=scrap_uuid).update(total_discovered=discovered_count)
        return {"scrap_uuid": str(scrap_uuid), "status": "terminated"}

    except Exception as exc:
        job.refresh_from_db()
        if job.status == JOB_STATUS_TERMINATED:
            ScrapeJob.objects.filter(scrap_uuid=scrap_uuid).update(total_discovered=discovered_count)
            return {"scrap_uuid": str(scrap_uuid), "status": "terminated"}

        job.status = JOB_STATUS_FAILED
        job.scrap_complete_timing = timezone.now()
        job.save(update_fields=["status", "scrap_complete_timing"])
        notify_job_failed(job, reason=repr(exc), task_type="discovery")
        raise


def _run_discovery_thread(scrap_uuid, location_payload=None):
    close_old_connections()
    try:
        execute_discovery_job(scrap_uuid, location_payload=location_payload)
    except Exception:
        logger.exception("Background discovery failed for scrap_uuid=%s", scrap_uuid)
    finally:
        close_old_connections()


def start_discovery_in_background(scrap_uuid, location_payload=None):
    """Run restaurant discovery in a backend daemon thread once the DB transaction commits."""
    payload_copy = dict(location_payload) if location_payload else None

    def _spawn():
        thread = threading.Thread(
            target=_run_discovery_thread,
            args=(scrap_uuid, payload_copy),
            name=f"discovery-{scrap_uuid}",
            daemon=True,
        )
        thread.start()

    transaction.on_commit(_spawn)
