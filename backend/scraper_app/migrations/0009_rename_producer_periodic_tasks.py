from django.db import migrations
from django.utils import timezone


def rename_producer_periodic_tasks(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    PeriodicTask.objects.filter(name="dispatch-pending-scrape-tasks").update(
        task="scraper_app.producers.scheduler.dispatch_pending_scrape_tasks"
    )
    PeriodicTask.objects.filter(name="retry-failed-scrape-tasks").update(
        task="scraper_app.producers.scheduler.retry_failed_scrape_tasks"
    )
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


def unrename_producer_periodic_tasks(apps, schema_editor):
    PeriodicTask = apps.get_model("django_celery_beat", "PeriodicTask")
    PeriodicTasks = apps.get_model("django_celery_beat", "PeriodicTasks")

    PeriodicTask.objects.filter(name="dispatch-pending-scrape-tasks").update(
        task="scraper_app.workers.scheduler.dispatch_pending_scrape_tasks"
    )
    PeriodicTask.objects.filter(name="retry-failed-scrape-tasks").update(
        task="scraper_app.workers.scheduler.retry_failed_scrape_tasks"
    )
    PeriodicTasks.objects.update_or_create(ident=1, defaults={"last_update": timezone.now()})


class Migration(migrations.Migration):

    dependencies = [
        ("scraper_app", "0008_scrapetask_details_completed"),
    ]

    operations = [
        migrations.RunPython(rename_producer_periodic_tasks, unrename_producer_periodic_tasks),
    ]
