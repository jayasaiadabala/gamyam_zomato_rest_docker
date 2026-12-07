import uuid
from django.db import models
from .job import ScrapeJob


class ScrapeRestaurant(models.Model):
    restaurant_uuid = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scrape = models.ForeignKey(
        ScrapeJob,
        to_field="scrap_uuid",
        db_column="scrape_uuid",
        on_delete=models.CASCADE,
        related_name="restaurants",
    )
    zomato_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    url = models.URLField(max_length=500)
    name = models.CharField(max_length=255, blank=True, default="")
    lat = models.FloatField(null=True, blank=True)
    long = models.FloatField(null=True, blank=True)
    address = models.TextField(blank=True, default="")
    mobile_number = models.CharField(max_length=120, blank=True, default="")
    cuisines = models.TextField(blank=True, default="")
    dining_rating = models.FloatField(null=True, blank=True)
    delivery_rating = models.FloatField(null=True, blank=True)
    dining_rating_count = models.IntegerField(null=True, blank=True)
    delivery_rating_count = models.IntegerField(null=True, blank=True)
    cost_for_one = models.CharField(max_length=120, blank=True, default="")
    distance = models.CharField(max_length=64, blank=True, default="")
    rating_subtitle = models.CharField(max_length=120, blank=True, default="")
    image_url = models.URLField(max_length=600, blank=True, default="")
    reviews_collected = models.IntegerField(default=0)
    scrape_time = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.name or self.url} ({self.restaurant_uuid})"
