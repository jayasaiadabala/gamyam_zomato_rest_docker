from scraper_app.constants import JOB_STATUS_TERMINATED
from scraper_app.models import ScrapeJob
from scraper_app.notifications.slack import (
    send_scrape_completed_slack,
    send_scrape_failed_slack,
    send_scrape_started_slack,
    send_scrape_terminated_slack,
)


def notify_job_started(job):
    claimed = ScrapeJob.objects.filter(scrap_uuid=job.scrap_uuid).exclude(last_slack_event="started").update(
        last_slack_event="started"
    )
    if claimed:
        job.refresh_from_db()
        send_scrape_started_slack(job)


def notify_job_completed(job, failure_summary=None):
    claimed = ScrapeJob.objects.filter(scrap_uuid=job.scrap_uuid).exclude(last_slack_event="completed").update(
        last_slack_event="completed"
    )
    if claimed:
        job.refresh_from_db()
        send_scrape_completed_slack(job, failure_summary=failure_summary)


def notify_job_failed(job, reason="", task_uuid="", task_type=""):
    claimed = ScrapeJob.objects.filter(scrap_uuid=job.scrap_uuid).exclude(last_slack_event="failed").update(
        last_slack_event="failed"
    )
    if claimed:
        job.refresh_from_db()
        send_scrape_failed_slack(job, reason=reason, task_uuid=task_uuid, task_type=task_type)


def notify_job_terminated(job):
    claimed = ScrapeJob.objects.filter(scrap_uuid=job.scrap_uuid).exclude(last_slack_event="terminated").update(
        last_slack_event="terminated"
    )
    if claimed:
        job.refresh_from_db()
        send_scrape_terminated_slack(job)


def is_job_terminated(scrap_uuid):
    return ScrapeJob.objects.filter(scrap_uuid=scrap_uuid, status=JOB_STATUS_TERMINATED).exists()
