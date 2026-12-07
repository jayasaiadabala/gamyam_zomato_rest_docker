from django.conf import settings
from django.db import migrations
from django.utils import timezone

from scraper_app.constants import DEFAULT_SCHEDULER_QUEUE


def rename_beat_queue(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    beat_queue = getattr(settings, "CELERY_SCHEDULER_QUEUE", DEFAULT_SCHEDULER_QUEUE)
    PeriodicTask.objects.filter(
        name__in=["dispatch-pending-scrape-tasks", "retry-failed-scrape-tasks"]
    ).update(queue=beat_queue)
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


def unrename_beat_queue(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    PeriodicTask.objects.filter(
        name__in=["dispatch-pending-scrape-tasks", "retry-failed-scrape-tasks"]
    ).update(queue="zomato_scheduler_queue")
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


class Migration(migrations.Migration):

    dependencies = [
        ("scraper_app", "0010_route_producer_periodic_tasks"),
    ]

    operations = [
        migrations.RunPython(rename_beat_queue, unrename_beat_queue),
    ]
