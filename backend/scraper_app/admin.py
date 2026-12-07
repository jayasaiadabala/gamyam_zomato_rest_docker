import json

from django import forms
from django.conf import settings
from django.contrib import admin
from django.utils.html import format_html
from django_celery_beat.admin import PeriodicTaskAdmin, PeriodicTaskForm
from django_celery_beat.models import PeriodicTask

from .constants import (
    DEFAULT_DISPATCH_BATCH_SIZE,
    DEFAULT_RETRY_INTERVAL_SECONDS,
    MAX_TASK_RETRIES,
    TASK_STATUS_PERMANENTLY_FAILED,
)
from .models import ScrapeJob, ScrapeRestaurant, ScrapeReview, ScrapeTask

DISPATCH_TASK_PATH = "scraper_app.producers.scheduler.dispatch_pending_scrape_tasks"
RETRY_TASK_PATH = "scraper_app.producers.scheduler.retry_failed_scrape_tasks"


def _default_batch_size():
    val = getattr(settings, "SCRAPER_DISPATCH_BATCH_SIZE", None)
    return int(val if val is not None else DEFAULT_DISPATCH_BATCH_SIZE)


def _default_cooldown_seconds():
    val = getattr(settings, "SCRAPER_RETRY_INTERVAL_SECONDS", None)
    return int(val if val is not None else DEFAULT_RETRY_INTERVAL_SECONDS)


def _default_max_retries():
    val = getattr(settings, "SCRAPER_MAX_TASK_RETRIES", None)
    return int(val if val is not None else MAX_TASK_RETRIES)


def _uuid_code(val):
    if not val:
        return "—"
    return format_html(
        '<code style="background:#f1f5f9;color:#0f172a;padding:2px 6px;border-radius:4px;'
        'font-size:11px;font-family:monospace;">{}</code>',
        val,
    )


class ScrapeTaskInline(admin.TabularInline):
    model = ScrapeTask
    fk_name = "restaurant"
    extra = 0
    can_delete = False
    show_change_link = True
    readonly_fields = (
        "task_uuid",
        "task_type",
        "scrape",
        "status",
        "retry_count",
        "details_completed",
        "completed",
        "error_message",
        "start_timing",
        "completed_timing",
        "scrape_time",
    )
    fields = readonly_fields


class ScrapeReviewInline(admin.TabularInline):
    model = ScrapeReview
    fk_name = "restaurant"
    extra = 0
    max_num = 25
    can_delete = False
    show_change_link = True
    readonly_fields = (
        "review_uuid",
        "review_id",
        "scrape",
        "name",
        "reviewer_id",
        "rating",
        "review_text",
        "review_time_stamp",
        "review_url",
        "scrape_time",
    )
    fields = readonly_fields


@admin.register(ScrapeJob)
class ScrapeJobAdmin(admin.ModelAdmin):
    list_display = (
        "scrap_uuid_display",
        "location",
        "started_by_email",
        "status_badge",
        "total_discovered",
        "total_completed",
        "task_progress",
        "total_reviews",
        "scrap_start_timing",
        "scrap_complete_timing",
    )
    list_display_links = ("scrap_uuid_display", "location")
    list_filter = ("status", "started_by")
    search_fields = (
        "scrap_uuid",
        "location",
        "entity_id",
        "source_url",
        "started_by__email",
        "started_by__first_name",
        "started_by__last_name",
    )
    list_select_related = ("started_by",)
    readonly_fields = (
        "scrap_uuid",
        "total_tasks",
        "completed_tasks",
        "failed_tasks",
        "task_progress",
        "failed_task_reasons",
    )

    @admin.display(description="Scrape UUID", ordering="scrap_uuid")
    def scrap_uuid_display(self, obj):
        return _uuid_code(obj.scrap_uuid)

    @admin.display(description="Started By", ordering="started_by__email")
    def started_by_email(self, obj):
        return obj.started_by.email if obj.started_by else "—"

    @admin.display(description="Tasks (Done / Failed / Total)")
    def task_progress(self, obj):
        return f"{obj.completed_tasks} completed, {obj.failed_tasks} failed / {obj.total_tasks} total"

    @admin.display(description="Failed Tasks & Reasons")
    def failed_task_reasons(self, obj):
        failed = list(
            obj.tasks.select_related("restaurant")
            .filter(status=TASK_STATUS_PERMANENTLY_FAILED)
            .order_by("task_type", "restaurant__name")
        )
        if not failed:
            return "None"
        lines = [
            f"{t.restaurant.name or t.restaurant.url} [{t.task_type}]: {t.error_message or 'Unknown error'}"
            for t in failed
        ]
        return "\n".join(lines)

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {
            "completed": "#10b981",
            "processing": "#0ea5e9",
            "discovering": "#6366f1",
            "terminated": "#f97316",
            "failed": "#ef4444",
            "queued": "#64748b",
        }
        color = colors.get(obj.status, "#64748b")
        return format_html(
            '<span style="background:{};color:#fff;padding:3px 8px;border-radius:999px;'
            'font-size:11px;font-weight:600;">{}</span>',
            color,
            obj.status,
        )


@admin.register(ScrapeRestaurant)
class ScrapeRestaurantAdmin(admin.ModelAdmin):
    list_display = (
        "restaurant_uuid_display",
        "scrape_uuid_display",
        "started_by_email",
        "image_preview",
        "name",
        "zomato_id",
        "cuisines",
        "dining_rating",
        "delivery_rating",
        "cost_for_one",
        "reviews_collected",
        "scrape_time",
    )
    list_display_links = ("restaurant_uuid_display", "name")
    list_select_related = ("scrape__started_by",)
    list_filter = ("scrape",)
    search_fields = (
        "restaurant_uuid",
        "scrape__scrap_uuid",
        "scrape__started_by__email",
        "zomato_id",
        "name",
        "address",
        "cuisines",
        "url",
    )
    readonly_fields = ("restaurant_uuid", "image_preview_large")
    inlines = [ScrapeTaskInline, ScrapeReviewInline]

    @admin.display(description="Restaurant UUID", ordering="restaurant_uuid")
    def restaurant_uuid_display(self, obj):
        return _uuid_code(obj.restaurant_uuid)

    @admin.display(description="Scrape UUID", ordering="scrape__scrap_uuid")
    def scrape_uuid_display(self, obj):
        return _uuid_code(obj.scrape_id)

    @admin.display(description="Started By", ordering="scrape__started_by__email")
    def started_by_email(self, obj):
        return obj.scrape.started_by.email if obj.scrape.started_by else "—"

    @admin.display(description="Photo")
    def image_preview(self, obj):
        if obj.image_url:
            return format_html(
                '<img src="{}" style="width:40px;height:40px;object-fit:cover;border-radius:6px;" />',
                obj.image_url,
            )
        return "—"

    @admin.display(description="Image Preview")
    def image_preview_large(self, obj):
        if obj.image_url:
            return format_html(
                '<img src="{}" style="max-width:240px;max-height:150px;object-fit:cover;border-radius:8px;" />',
                obj.image_url,
            )
        return "—"


@admin.register(ScrapeTask)
class ScrapeTaskAdmin(admin.ModelAdmin):
    list_display = (
        "task_uuid_display",
        "scrape_uuid_display",
        "started_by_email",
        "restaurant",
        "task_type",
        "status",
        "retry_count",
        "details_completed",
        "completed",
        "failure_reason",
        "scrape_time",
    )
    list_select_related = ("scrape__started_by", "restaurant")
    list_filter = ("task_type", "status", "details_completed", "completed", "scrape", "scrape__started_by")
    search_fields = ("scrape__scrap_uuid", "scrape__started_by__email", "restaurant__name", "error_message")
    readonly_fields = ("task_uuid",)

    @admin.display(description="Failure Reason")
    def failure_reason(self, obj):
        if not obj.error_message:
            return "—"
        return obj.error_message[:120] + ("..." if len(obj.error_message) > 120 else "")

    @admin.display(description="Task UUID", ordering="task_uuid")
    def task_uuid_display(self, obj):
        return _uuid_code(obj.task_uuid)

    @admin.display(description="Scrape UUID", ordering="scrape__scrap_uuid")
    def scrape_uuid_display(self, obj):
        return _uuid_code(obj.scrape_id)

    @admin.display(description="Started By", ordering="scrape__started_by__email")
    def started_by_email(self, obj):
        return obj.scrape.started_by.email if obj.scrape.started_by else "—"


@admin.register(ScrapeReview)
class ScrapeReviewAdmin(admin.ModelAdmin):
    list_display = (
        "review_uuid_display",
        "review_id",
        "started_by_email",
        "restaurant",
        "name",
        "rating",
        "scrape_time",
    )
    list_select_related = ("scrape__started_by", "restaurant")
    list_filter = ("rating", "scrape", "restaurant", "scrape__started_by")
    search_fields = ("scrape__scrap_uuid", "scrape__started_by__email", "restaurant__name")
    readonly_fields = ("review_uuid",)

    @admin.display(description="Review UUID", ordering="review_uuid")
    def review_uuid_display(self, obj):
        return _uuid_code(obj.review_uuid)

    @admin.display(description="Started By", ordering="scrape__started_by__email")
    def started_by_email(self, obj):
        return obj.scrape.started_by.email if obj.scrape.started_by else "—"


class CustomPeriodicTaskForm(PeriodicTaskForm):
    batch_size = forms.IntegerField(
        required=False,
        min_value=1,
        label="Batch size (tasks per interval)",
        help_text="Max pending tasks pushed to the queue each time the dispatcher runs.",
    )
    cooldown_seconds = forms.IntegerField(
        required=False,
        min_value=1,
        label="Retry cooldown (seconds)",
        help_text="Minimum seconds to wait after failure before retrying a task.",
    )
    max_retries = forms.IntegerField(
        required=False,
        min_value=0,
        label="Max retries",
        help_text="Maximum retry attempts per task after the initial attempt.",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        default_batch = _default_batch_size()
        default_cooldown = _default_cooldown_seconds()
        default_retries = _default_max_retries()

        self.fields["batch_size"].widget.attrs["placeholder"] = f"Default: {default_batch}"
        self.fields["batch_size"].help_text = (
            f"Max pending tasks pushed per run. Leave empty to use default ({default_batch})."
        )
        self.fields["cooldown_seconds"].widget.attrs["placeholder"] = f"Default: {default_cooldown}"
        self.fields["cooldown_seconds"].help_text = (
            f"Minimum seconds to wait after failure before retrying. Leave empty to use default ({default_cooldown})."
        )
        self.fields["max_retries"].widget.attrs["placeholder"] = f"Default: {default_retries}"
        self.fields["max_retries"].help_text = (
            f"Maximum retry attempts per task after initial failure. Leave empty to use default ({default_retries})."
        )

        kw = self._parse_kwargs(self.instance.kwargs if self.instance and self.instance.pk else "{}")
        if "batch_size" in kw:
            self.fields["batch_size"].initial = kw["batch_size"]
        if "cooldown_seconds" in kw:
            self.fields["cooldown_seconds"].initial = kw["cooldown_seconds"]
        if "max_retries" in kw:
            self.fields["max_retries"].initial = kw["max_retries"]

    @staticmethod
    def _parse_kwargs(raw_kwargs):
        try:
            parsed = json.loads(raw_kwargs or "{}")
            return parsed if isinstance(parsed, dict) else {}
        except (TypeError, ValueError):
            return {}

    def clean(self):
        data = super().clean()
        kw = self._parse_kwargs(data.get("kwargs"))
        task_name = data.get("task") or ""

        if task_name == DISPATCH_TASK_PATH or data.get("batch_size") is not None:
            if data.get("batch_size") is not None:
                kw["batch_size"] = data["batch_size"]
            elif task_name == DISPATCH_TASK_PATH:
                kw.pop("batch_size", None)

        if task_name == RETRY_TASK_PATH or data.get("cooldown_seconds") is not None:
            if data.get("cooldown_seconds") is not None:
                kw["cooldown_seconds"] = data["cooldown_seconds"]
            elif task_name == RETRY_TASK_PATH:
                kw.pop("cooldown_seconds", None)

        if task_name == RETRY_TASK_PATH or data.get("max_retries") is not None:
            if data.get("max_retries") is not None:
                kw["max_retries"] = data["max_retries"]
            elif task_name == RETRY_TASK_PATH:
                kw.pop("max_retries", None)

        data["kwargs"] = json.dumps(kw)
        return data


class CustomPeriodicTaskAdmin(PeriodicTaskAdmin):
    form = CustomPeriodicTaskForm
    list_display = (
        "name",
        "enabled",
        "scheduler",
        "interval",
        "task_settings_summary",
        "start_time",
        "last_run_at",
        "one_off",
    )

    def get_fieldsets(self, request, obj=None):
        base_fieldsets = list(super().get_fieldsets(request, obj))
        task_name = obj.task if obj else ""

        if task_name == DISPATCH_TASK_PATH:
            extra = (
                "Dispatcher Settings",
                {"fields": ("batch_size",), "classes": ("extrapretty", "wide")},
            )
            return base_fieldsets[:2] + [extra] + base_fieldsets[2:]

        if task_name == RETRY_TASK_PATH:
            extra = (
                "Retry Settings",
                {
                    "fields": ("cooldown_seconds", "max_retries"),
                    "classes": ("extrapretty", "wide"),
                },
            )
            return base_fieldsets[:2] + [extra] + base_fieldsets[2:]

        if obj is None:
            extra = (
                "Scraper Task Settings",
                {
                    "fields": ("batch_size", "cooldown_seconds", "max_retries"),
                    "classes": ("extrapretty", "wide", "collapse"),
                },
            )
            return base_fieldsets[:2] + [extra] + base_fieldsets[2:]

        return base_fieldsets

    @admin.display(description="Task Settings")
    def task_settings_summary(self, obj):
        kw = CustomPeriodicTaskForm._parse_kwargs(obj.kwargs)
        parts = []
        if obj.task == DISPATCH_TASK_PATH:
            if "batch_size" in kw and kw["batch_size"] is not None:
                parts.append(f"batch: {kw['batch_size']}")
            else:
                parts.append(f"batch: {_default_batch_size()} (default)")
        if obj.task == RETRY_TASK_PATH:
            if "cooldown_seconds" in kw and kw["cooldown_seconds"] is not None:
                parts.append(f"cooldown: {kw['cooldown_seconds']}s")
            else:
                parts.append(f"cooldown: {_default_cooldown_seconds()}s (default)")
            if "max_retries" in kw and kw["max_retries"] is not None:
                parts.append(f"max retries: {kw['max_retries']}")
            else:
                parts.append(f"max retries: {_default_max_retries()} (default)")
        return ", ".join(parts) if parts else "—"


if admin.site.is_registered(PeriodicTask):
    admin.site.unregister(PeriodicTask)
admin.site.register(PeriodicTask, CustomPeriodicTaskAdmin)
