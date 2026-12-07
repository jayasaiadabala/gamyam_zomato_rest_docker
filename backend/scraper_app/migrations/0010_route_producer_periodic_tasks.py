from django.conf import settings
from django.db import migrations
from django.utils import timezone

from scraper_app.constants import DEFAULT_SCHEDULER_QUEUE, DEFAULT_SINGLE_QUEUE


def route_producer_periodic_tasks(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    scheduler_queue = getattr(settings, "CELERY_SCHEDULER_QUEUE", DEFAULT_SCHEDULER_QUEUE)
    PeriodicTask.objects.filter(
        name__in=["dispatch-pending-scrape-tasks", "retry-failed-scrape-tasks"]
    ).update(queue=scheduler_queue)
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


def unroute_producer_periodic_tasks(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    single_queue = getattr(settings, "CELERY_SINGLE_QUEUE", DEFAULT_SINGLE_QUEUE)
    PeriodicTask.objects.filter(
        name__in=["dispatch-pending-scrape-tasks", "retry-failed-scrape-tasks"]
    ).update(queue=single_queue)
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


class Migration(migrations.Migration):

    dependencies = [
        ("scraper_app", "0009_rename_producer_periodic_tasks"),
    ]

    operations = [
        migrations.RunPython(route_producer_periodic_tasks, unroute_producer_periodic_tasks),
    ]
