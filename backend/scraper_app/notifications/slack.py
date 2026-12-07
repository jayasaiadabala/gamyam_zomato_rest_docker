import logging
import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)


def _post_to_slack(payload: dict) -> bool:
    webhook_url = getattr(settings, "SLACK_WEBHOOK_URL", "").strip()
    if not webhook_url:
        logger.warning("SLACK_WEBHOOK_URL is not configured; skipping Slack notification.")
        return False
    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Failed to send Slack notification: %s", exc)
        return False


def _fmt_dt(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else "N/A"


def send_scrape_started_slack(job) -> bool:
    label = job.location or job.source_url or "Scrape Job"
    payload = {
        "text": f"Zomato Scrape Started: {label} ({job.scrap_uuid})",
        "blocks": [
            {"type": "header", "text": {"type": "plain_text", "text": "Zomato Scrape Started"}},
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Location:*\n{label}"},
                    {"type": "mrkdwn", "text": f"*Scrape UUID:*\n`{job.scrap_uuid}`"},
                    {"type": "mrkdwn", "text": f"*Entity ID:*\n`{job.entity_id or 'N/A'}`"},
                    {"type": "mrkdwn", "text": f"*Started At:*\n{_fmt_dt(job.scrap_start_timing)}"},
                ],
            },
        ],
    }
    return _post_to_slack(payload)


def send_scrape_terminated_slack(job) -> bool:
    label = job.location or job.source_url or "Scrape Job"
    payload = {
        "text": f"Zomato Scrape Terminated: {label} ({job.scrap_uuid})",
        "blocks": [
            {"type": "header", "text": {"type": "plain_text", "text": "Zomato Scrape Terminated"}},
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Location:*\n{label}"},
                    {"type": "mrkdwn", "text": f"*Scrape UUID:*\n`{job.scrap_uuid}`"},
                    {"type": "mrkdwn", "text": f"*Discovered / Completed:*\n{job.total_discovered} / {job.total_completed}"},
                    {"type": "mrkdwn", "text": f"*Total Reviews:*\n{job.total_reviews:,}"},
                    {"type": "mrkdwn", "text": f"*Terminated At:*\n{_fmt_dt(timezone.now())}"},
                ],
            },
        ],
    }
    return _post_to_slack(payload)


def send_scrape_completed_slack(job, failure_summary=None) -> bool:
    label = job.location or job.source_url or "Scrape Job"
    duration_str = "N/A"
    if job.scrap_start_timing and job.scrap_complete_timing:
        secs = max(0, int((job.scrap_complete_timing - job.scrap_start_timing).total_seconds()))
        mins, rem = divmod(secs, 60)
        hrs, mins = divmod(mins, 60)
        duration_str = f"{hrs}h {mins}m {rem}s" if hrs else f"{mins}m {rem}s"

    summary = failure_summary or {}
    failed_count = summary.get("failed_tasks_count", 0)
    details_failed = summary.get("details_failed_count", 0)
    reviews_failed = summary.get("reviews_failed_count", 0)
    failed_tasks = summary.get("failed_tasks") or []

    failed_summary_text = (
        f"{failed_count} ({details_failed} details, {reviews_failed} reviews)"
        if failed_count
        else "0"
    )
    task_summary_text = (
        f"{job.completed_tasks} completed, {job.failed_tasks} failed out of {job.total_tasks}"
    )
    header_text = "Zomato Scrape Completed (With Failed Tasks)" if failed_count else "Zomato Scrape Completed"

    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": header_text}},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Location:*\n{label}"},
                {"type": "mrkdwn", "text": f"*Scrape UUID:*\n`{job.scrap_uuid}`"},
                {"type": "mrkdwn", "text": f"*Discovered / Completed:*\n{job.total_discovered} / {job.total_completed}"},
                {"type": "mrkdwn", "text": f"*Tasks (Done / Failed / Total):*\n{task_summary_text}"},
                {"type": "mrkdwn", "text": f"*Total Reviews:*\n{job.total_reviews:,}"},
                {"type": "mrkdwn", "text": f"*Failed Tasks:*\n{failed_summary_text}"},
                {"type": "mrkdwn", "text": f"*Duration:*\n{duration_str}"},
                {"type": "mrkdwn", "text": f"*Completed At:*\n{_fmt_dt(job.scrap_complete_timing)}"},
            ],
        },
    ]

    if failed_tasks:
        lines = []
        for item in failed_tasks[:15]:
            name = item.get("restaurant_name") or item.get("restaurant_uuid") or "Unknown"
            t_type = item.get("task_type") or "task"
            err = (item.get("error_message") or "Unknown error").replace("\n", " ")[:140]
            lines.append(f"• *{name}* (`{t_type}`): `{err}`")
        if len(failed_tasks) > 15:
            lines.append(f"• _...and {len(failed_tasks) - 15} more failed task(s)_")
        blocks.append(
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "*Failed Task Details:*\n" + "\n".join(lines)},
            }
        )

    payload = {
        "text": (
            f"Zomato Scrape Completed: {label} ({job.scrap_uuid}) - Failed tasks: {failed_summary_text}"
        ),
        "blocks": blocks,
    }
    return _post_to_slack(payload)


def send_scrape_failed_slack(job, reason: str = "", task_uuid: str = "", task_type: str = "") -> bool:
    label = job.location or job.source_url or "Scrape Job"
    fields = [
        {"type": "mrkdwn", "text": f"*Location:*\n{label}"},
        {"type": "mrkdwn", "text": f"*Scrape UUID:*\n`{job.scrap_uuid}`"},
        {"type": "mrkdwn", "text": f"*Discovered / Completed:*\n{job.total_discovered} / {job.total_completed}"},
        {"type": "mrkdwn", "text": f"*Failed At:*\n{_fmt_dt(timezone.now())}"},
    ]
    if task_type or task_uuid:
        fields.append({"type": "mrkdwn", "text": f"*Task:*\n{task_type or 'job'} (`{task_uuid or 'N/A'}`)"})
    if reason:
        fields.append({"type": "mrkdwn", "text": f"*Reason:*\n`{reason[:300]}`"})

    payload = {
        "text": f"Zomato Scrape Failed: {label} ({job.scrap_uuid})",
        "blocks": [
            {"type": "header", "text": {"type": "plain_text", "text": "Zomato Scrape Failed"}},
            {"type": "section", "fields": fields},
        ],
    }
    return _post_to_slack(payload)
