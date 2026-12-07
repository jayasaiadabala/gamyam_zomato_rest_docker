import uuid
from django.db import models
from .job import ScrapeJob
from .restaurant import ScrapeRestaurant


class ScrapeTask(models.Model):
    task_uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    task_type = models.CharField(max_length=32, db_index=True)
    scrape = models.ForeignKey(
        ScrapeJob,
        to_field="scrap_uuid",
        db_column="scrape_uuid",
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    restaurant = models.ForeignKey(
        ScrapeRestaurant,
        to_field="restaurant_uuid",
        db_column="restaurant_uuid",
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    status = models.CharField(max_length=32, default="pending", db_index=True)
    retry_count = models.IntegerField(default=0)
    details_completed = models.BooleanField(default=False)
    completed = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, default="")
    start_timing = models.DateTimeField(null=True, blank=True)
    completed_timing = models.DateTimeField(null=True, blank=True)
    scrape_time = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["scrape", "restaurant", "task_type"],
                name="uniq_scrape_restaurant_task_type",
            ),
        ]

    def __str__(self):
        return f"{self.task_type} - {self.task_uuid}"
