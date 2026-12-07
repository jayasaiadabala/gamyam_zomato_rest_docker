from django.db import migrations


def terminate_paused_jobs(apps, schema_editor):
    ScrapeJob = apps.get_model("scraper_app", "ScrapeJob")
    ScrapeJob.objects.filter(status="paused").update(status="terminated")


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("scraper_app", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(terminate_paused_jobs, noop),
    ]
