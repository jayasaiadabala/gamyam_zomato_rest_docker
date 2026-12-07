import logging

import requests

import config

logger = logging.getLogger(__name__)


def _post_to_slack(payload: dict) -> bool:
    webhook_url = (config.SLACK_WEBHOOK_URL or "").strip()
    if not webhook_url:
        return False
    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        resp.raise_for_status()
        return True
    except Exception as exc:
        logger.error("Failed to send Slack notification: %s", exc)
        return False


def _fmt_dt(dt):
    if dt is None:
        return "N/A"
    if hasattr(dt, "strftime"):
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    return str(dt)[:19]


def send_scrape_completed_slack(job: dict, failure_summary: dict | None = None) -> bool:
    label = job.get("location") or job.get("source_url") or "Scrape Job"
    start_dt = job.get("scrap_start_timing")
    complete_dt = job.get("scrap_complete_timing")
    duration_str = "N/A"
    if start_dt and complete_dt and hasattr(complete_dt, "timestamp") and hasattr(start_dt, "timestamp"):
        secs = max(0, int(complete_dt.timestamp() - start_dt.timestamp()))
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
        f"{job.get('completed_tasks', 0)} completed, "
        f"{job.get('failed_tasks', 0)} failed out of {job.get('total_tasks', 0)}"
    )
    header_text = "Zomato Scrape Completed (With Failed Tasks)" if failed_count else "Zomato Scrape Completed"

    blocks = [
        {"type": "header", "text": {"type": "plain_text", "text": header_text}},
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Location:*\n{label}"},
                {"type": "mrkdwn", "text": f"*Scrape UUID:*\n`{job.get('scrap_uuid')}`"},
                {
                    "type": "mrkdwn",
                    "text": f"*Discovered / Completed:*\n{job.get('total_discovered', 0)} / {job.get('total_completed', 0)}",
                },
                {"type": "mrkdwn", "text": f"*Tasks (Done / Failed / Total):*\n{task_summary_text}"},
                {"type": "mrkdwn", "text": f"*Total Reviews:*\n{int(job.get('total_reviews', 0)):,}"},
                {"type": "mrkdwn", "text": f"*Failed Tasks:*\n{failed_summary_text}"},
                {"type": "mrkdwn", "text": f"*Duration:*\n{duration_str}"},
                {"type": "mrkdwn", "text": f"*Completed At:*\n{_fmt_dt(complete_dt)}"},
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
            f"Zomato Scrape Completed: {label} ({job.get('scrap_uuid')}) - Failed tasks: {failed_summary_text}"
        ),
        "blocks": blocks,
    }
    return _post_to_slack(payload)
