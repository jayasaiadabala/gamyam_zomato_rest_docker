import json

from django.conf import settings
from django.db import migrations
from django.utils import timezone

from scraper_app.constants import DEFAULT_DISPATCH_BATCH_SIZE, DEFAULT_RETRY_INTERVAL_SECONDS, MAX_TASK_RETRIES


def set_periodic_task_kwargs(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    batch_size = int(getattr(settings, "SCRAPER_DISPATCH_BATCH_SIZE", DEFAULT_DISPATCH_BATCH_SIZE))
    cooldown_seconds = int(getattr(settings, "SCRAPER_RETRY_INTERVAL_SECONDS", DEFAULT_RETRY_INTERVAL_SECONDS))
    max_retries = int(getattr(settings, "SCRAPER_MAX_TASK_RETRIES", MAX_TASK_RETRIES))

    PeriodicTask.objects.filter(name="dispatch-pending-scrape-tasks").update(
        kwargs=json.dumps({"batch_size": batch_size}),
    )
    PeriodicTask.objects.filter(name="retry-failed-scrape-tasks").update(
        kwargs=json.dumps({"cooldown_seconds": cooldown_seconds, "max_retries": max_retries}),
    )
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


def clear_periodic_task_kwargs(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    PeriodicTask.objects.filter(
        name__in=["dispatch-pending-scrape-tasks", "retry-failed-scrape-tasks"]
    ).update(kwargs="{}")
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


class Migration(migrations.Migration):

    dependencies = [
        ("scraper_app", "0005_seed_periodic_tasks"),
    ]

    operations = [
        migrations.RunPython(set_periodic_task_kwargs, clear_periodic_task_kwargs),
    ]
