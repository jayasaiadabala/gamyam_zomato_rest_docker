import uuid
from django.db import models
from .job import ScrapeJob
from .restaurant import ScrapeRestaurant


class ScrapeReview(models.Model):
    review_uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    review_id = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=255, blank=True, default="")
    reviewer_id = models.CharField(max_length=64, blank=True, default="")
    reviewer_profile = models.URLField(max_length=500, blank=True, default="")
    rating = models.FloatField(null=True, blank=True)
    review_text = models.TextField(blank=True, default="")
    review_time_stamp = models.CharField(max_length=120, blank=True, default="")
    review_url = models.URLField(max_length=500, blank=True, default="")
    scrape_time = models.DateTimeField(null=True, blank=True)
    scrape = models.ForeignKey(
        ScrapeJob,
        to_field="scrap_uuid",
        db_column="scrape_uuid",
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    restaurant = models.ForeignKey(
        ScrapeRestaurant,
        to_field="restaurant_uuid",
        db_column="restaurant_uuid",
        on_delete=models.CASCADE,
        related_name="reviews",
    )

    def __str__(self):
        return f"{self.review_id} ({self.review_uuid})"
