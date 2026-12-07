from django.conf import settings
from django.db import migrations
from django.utils import timezone

from scraper_app.constants import DEFAULT_SINGLE_QUEUE, QUEUE_PRIORITY_CONTROL


def seed_periodic_tasks(apps, schema_editor):
    IntervalSchedule = apps.get_model("django_celery_beat", "IntervalSchedule")
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    queue_name = getattr(settings, "CELERY_SINGLE_QUEUE", DEFAULT_SINGLE_QUEUE)
    dispatch_seconds = int(getattr(settings, "SCRAPER_DISPATCH_INTERVAL_SECONDS", 60))
    retry_seconds = int(getattr(settings, "SCRAPER_RETRY_INTERVAL_SECONDS", 180))

    tasks = [
        (
            "dispatch-pending-scrape-tasks",
            "scraper_app.workers.scheduler.dispatch_pending_scrape_tasks",
            dispatch_seconds,
        ),
        (
            "retry-failed-scrape-tasks",
            "scraper_app.workers.scheduler.retry_failed_scrape_tasks",
            retry_seconds,
        ),
    ]

    for name, task_path, seconds in tasks:
        interval = IntervalSchedule.objects.filter(every=seconds, period="seconds").first()
        if not interval:
            interval = IntervalSchedule.objects.create(every=seconds, period="seconds")

        PeriodicTask.objects.update_or_create(
            name=name,
            defaults={
                "task": task_path,
                "interval": interval,
                "queue": queue_name,
                "priority": QUEUE_PRIORITY_CONTROL,
                "enabled": True,
            },
        )

    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


def unseed_periodic_tasks(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTask.objects.filter(
        name__in=["dispatch-pending-scrape-tasks", "retry-failed-scrape-tasks"]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("scraper_app", "0004_scrapetask_error_message_and_more"),
        ("django_celery_beat", "0019_alter_periodictasks_options"),
    ]

    operations = [
        migrations.RunPython(seed_periodic_tasks, unseed_periodic_tasks),
    ]
