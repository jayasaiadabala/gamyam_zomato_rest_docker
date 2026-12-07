from django.db.models import Q
from rest_framework import serializers

from scraper_app.constants import (
    TASK_STATUS_PERMANENTLY_FAILED,
    TASK_TYPE_DETAILS,
    TASK_TYPE_RESTAURANT,
    TASK_TYPE_REVIEWS,
)
from scraper_app.models import ScrapeJob


class ScrapeJobSummarySerializer(serializers.ModelSerializer):
    scrap_uuid = serializers.UUIDField(read_only=True)
    started_by_email = serializers.SerializerMethodField()
    failed_tasks_count = serializers.SerializerMethodField()
    details_failed_count = serializers.SerializerMethodField()
    reviews_failed_count = serializers.SerializerMethodField()

    class Meta:
        model = ScrapeJob
        fields = [
            "scrap_uuid",
            "location",
            "status",
            "total_discovered",
            "total_completed",
            "total_reviews",
            "total_tasks",
            "completed_tasks",
            "failed_tasks",
            "failed_tasks_count",
            "details_failed_count",
            "reviews_failed_count",
            "started_by_email",
        ]

    def get_started_by_email(self, obj):
        return obj.started_by.email if obj.started_by else ""

    def get_failed_tasks_count(self, obj):
        return obj.tasks.filter(status=TASK_STATUS_PERMANENTLY_FAILED).count()

    def get_details_failed_count(self, obj):
        return obj.tasks.filter(status=TASK_STATUS_PERMANENTLY_FAILED).filter(
            Q(task_type=TASK_TYPE_DETAILS) | Q(task_type=TASK_TYPE_RESTAURANT, details_completed=False)
        ).count()

    def get_reviews_failed_count(self, obj):
        return obj.tasks.filter(status=TASK_STATUS_PERMANENTLY_FAILED).filter(
            Q(task_type=TASK_TYPE_REVIEWS) | Q(task_type=TASK_TYPE_RESTAURANT, details_completed=True)
        ).count()


class StartScrapeSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, allow_blank=True, default="")
    address = serializers.CharField(required=False, allow_blank=True, default="")
    city_name = serializers.CharField(required=False, allow_blank=True, default="")
    city_slug = serializers.CharField(required=False, allow_blank=True, default="")
    url = serializers.CharField(required=False, allow_blank=True, default="")
    entity_id = serializers.CharField(required=False, allow_blank=True, default="")
    entity_type = serializers.CharField(required=False, allow_blank=True, default="")
    city_id = serializers.CharField(required=False, allow_blank=True, default="")
    place_id = serializers.CharField(required=False, allow_blank=True, default="0")
    place_type = serializers.CharField(required=False, allow_blank=True, default="")
    place_name = serializers.CharField(required=False, allow_blank=True, default="")
    cell_id = serializers.CharField(required=False, allow_blank=True, default="0")
    delivery_subzone_id = serializers.CharField(required=False, allow_blank=True, default="0")
    lat = serializers.FloatField(required=False, allow_null=True, default=None)
    lng = serializers.FloatField(required=False, allow_null=True, default=None)
    resolved = serializers.BooleanField(required=False, default=False)


class TerminateJobSerializer(serializers.Serializer):
    job_id = serializers.UUIDField(required=False, allow_null=True)
    scrap_uuid = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        target_id = attrs.get("job_id") or attrs.get("scrap_uuid")
        if not target_id:
            raise serializers.ValidationError("job_id or scrap_uuid is required.")
        attrs["target_uuid"] = target_id
        return attrs
