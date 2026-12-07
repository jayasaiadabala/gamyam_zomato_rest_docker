import logging

from celery_app import app
from db import WorkerDatabase
from metrics import increment_scraper_queue_metric
from scraper.details import extract_restaurant_details
from scraper.reviews import scrape_reviews_paginated

logger = logging.getLogger(__name__)


class JobTerminatedError(Exception):
    """Raised when the parent scrape job has been terminated mid-task."""


@app.task(
    name="zomato_worker.process_restaurant",
    bind=True,
    ignore_result=True,
    soft_time_limit=1800,
    time_limit=1860,
)
def process_restaurant(self, task_uuid):
    db = WorkerDatabase()

    start_info = db.start_task(task_uuid)
    if start_info.get("terminated"):
        return {"status": "terminated"}

    scrap_uuid = start_info["scrap_uuid"]
    url = start_info["url"]
    city_slug = start_info.get("city_slug", "")
    fallback_name = start_info.get("name", "")
    fallback_res_id = start_info.get("zomato_id", "")
    existing_defaults = start_info.get("existing_defaults") or {}

    details_saved = False

    try:
        # 1. Extract and persist restaurant details directly to DB
        details_data = extract_restaurant_details(
            url=url,
            city_slug=city_slug,
            fallback_name=fallback_name,
            existing_defaults=existing_defaults,
        )
        details_resp = db.save_details(task_uuid, details_data)
        if details_resp.get("terminated"):
            return {"status": "terminated"}
        if details_resp.get("already_completed"):
            increment_scraper_queue_metric("succeeded")
            return {"status": "completed", "merged": True}

        details_saved = True
        fallback_res_id = details_resp.get("zomato_id") or details_data.get("zomato_id") or fallback_res_id

        # 2. Extract and persist review batches directly to DB
        def on_batch_saved(reviews_batch):
            if reviews_batch:
                batch_resp = db.save_reviews_batch(task_uuid, reviews_batch)
                if batch_resp.get("terminated"):
                    raise JobTerminatedError("Scrape terminated mid-reviews.")
            elif db.is_job_terminated(scrap_uuid):
                raise JobTerminatedError("Scrape terminated mid-reviews.")

        scrape_reviews_paginated(
            info_url=url,
            city_slug=city_slug,
            fallback_res_id=fallback_res_id,
            on_batch_saved=on_batch_saved,
        )

        # 3. Check termination and mark task completed directly in DB
        if db.is_job_terminated(scrap_uuid):
            return {"status": "terminated"}

        complete_resp = db.complete_task(task_uuid)
        if complete_resp.get("terminated"):
            return {"status": "terminated"}

        increment_scraper_queue_metric("succeeded")
        return {
            "status": "completed",
            "reviews_collected": complete_resp.get("reviews_collected", 0),
        }

    except JobTerminatedError:
        return {"status": "terminated"}

    except Exception as exc:
        try:
            if db.is_job_terminated(scrap_uuid):
                return {"status": "terminated"}
        except Exception:
            logger.exception("Failed to check job termination for scrap_uuid=%s after error", scrap_uuid)

        stage = "reviews" if details_saved else "details"
        try:
            db.fail_task(task_uuid, exc, stage=stage)
        except Exception:
            logger.exception("Failed to record task failure in DB for task_uuid=%s", task_uuid)
        increment_scraper_queue_metric("failed")
        raise
