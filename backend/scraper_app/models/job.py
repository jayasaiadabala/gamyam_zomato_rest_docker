import uuid

from django.conf import settings
from django.db import models


class ScrapeJob(models.Model):
    scrap_uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="scrape_jobs",
        db_index=True,
    )
    lat = models.FloatField(null=True, blank=True)
    long = models.FloatField(null=True, blank=True)
    location = models.TextField(blank=True, default="")
    status = models.CharField(max_length=32, default="queued", db_index=True)
    last_slack_event = models.CharField(max_length=32, blank=True, default="")
    scrap_start_timing = models.DateTimeField(null=True, blank=True)
    scrap_complete_timing = models.DateTimeField(null=True, blank=True)
    total_discovered = models.IntegerField(default=0)
    total_completed = models.IntegerField(default=0)
    total_reviews = models.IntegerField(default=0)
    total_tasks = models.IntegerField(default=0)
    completed_tasks = models.IntegerField(default=0)
    failed_tasks = models.IntegerField(default=0)
    entity_id = models.CharField(max_length=128, blank=True, default="")
    source_url = models.URLField(max_length=500, blank=True, default="")

    def __str__(self):
        return f"{self.location or self.source_url} ({self.scrap_uuid})"
