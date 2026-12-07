from django.db.models import Q, Sum
from config.celery import app as celery_app
from scraper_app.constants import (
    TASK_STATUS_COMPLETED,
    TASK_STATUS_PENDING,
    TASK_STATUS_PERMANENTLY_FAILED,
    TASK_STATUS_PROCESSING,
    TASK_STATUS_QUEUED,
    TASK_TYPE_DETAILS,
    TASK_TYPE_RESTAURANT,
    TASK_TYPE_REVIEWS,
)
from scraper_app.models import ScrapeJob, ScrapeRestaurant, ScrapeTask
from scraper_app.services.access_service import (
    scope_jobs_for_user,
    scope_restaurants_for_user,
    scope_tasks_for_user,
)
from scraper_app.utils.datetime import format_datetime


def get_worker_stats():
    stats = {"workers_online": 0, "active_tasks": 0}
    try:
        inspector = celery_app.control.inspect(timeout=0.5)
        active = inspector.active() or {}
        stats["workers_online"] = len(active)
        stats["active_tasks"] = sum(len(v or []) for v in active.values())
    except Exception:
        pass
    return stats


def _resolve_restaurant_task_statuses(tasks_for_restaurant):
    rest_task = tasks_for_restaurant.get(TASK_TYPE_RESTAURANT)
    if rest_task is not None:
        if rest_task.completed or rest_task.status == TASK_STATUS_COMPLETED:
            return TASK_STATUS_COMPLETED, "", TASK_STATUS_COMPLETED, ""
        if rest_task.details_completed:
            reviews_status = (
                TASK_STATUS_PROCESSING
                if rest_task.status == TASK_STATUS_PROCESSING
                else rest_task.status
            )
            return TASK_STATUS_COMPLETED, "", reviews_status, rest_task.error_message
        reviews_status = (
            TASK_STATUS_PENDING
            if rest_task.status in (TASK_STATUS_QUEUED, TASK_STATUS_PROCESSING)
            else rest_task.status
        )
        return rest_task.status, rest_task.error_message, reviews_status, ""

    d_task = tasks_for_restaurant.get(TASK_TYPE_DETAILS)
    rev_task = tasks_for_restaurant.get(TASK_TYPE_REVIEWS)
    return (
        d_task.status if d_task else TASK_STATUS_PENDING,
        d_task.error_message if d_task else "",
        rev_task.status if rev_task else TASK_STATUS_PENDING,
        rev_task.error_message if rev_task else "",
    )


def build_dashboard_payload(scrap_uuid="", search="", user=None):
    scrap_uuid = (scrap_uuid or "").strip()
    search = (search or "").strip()

    jobs_qs = scope_jobs_for_user(ScrapeJob.objects.select_related("started_by"), user)
    restaurants_qs = scope_restaurants_for_user(
        ScrapeRestaurant.objects.select_related("scrape", "scrape__started_by"), user
    )
    tasks_qs = scope_tasks_for_user(ScrapeTask.objects.all(), user)

    if scrap_uuid and scrap_uuid != "all":
        restaurants_qs = restaurants_qs.filter(scrape_id=scrap_uuid)
        tasks_qs = tasks_qs.filter(scrape_id=scrap_uuid)

    total_restaurants = restaurants_qs.count()
    details_completed = tasks_qs.filter(
        Q(task_type=TASK_TYPE_RESTAURANT, details_completed=True)
        | Q(task_type=TASK_TYPE_RESTAURANT, completed=True)
        | Q(task_type=TASK_TYPE_DETAILS, completed=True)
    ).count()
    reviews_completed = tasks_qs.filter(
        Q(task_type=TASK_TYPE_RESTAURANT, completed=True)
        | Q(task_type=TASK_TYPE_REVIEWS, completed=True)
    ).count()
    failed_tasks_qs = (
        tasks_qs.select_related("restaurant")
        .filter(status=TASK_STATUS_PERMANENTLY_FAILED)
        .order_by("task_type", "restaurant__name", "task_uuid")
    )
    failed_tasks = [
        {
            "task_uuid": str(t.task_uuid),
            "scrape_uuid": str(t.scrape_id),
            "task_type": t.task_type,
            "stage": "reviews" if (t.task_type == TASK_TYPE_REVIEWS or t.details_completed) else "details",
            "restaurant_uuid": str(t.restaurant_id),
            "restaurant_name": (t.restaurant.name or t.restaurant.url) if t.restaurant else "",
            "restaurant_url": t.restaurant.url if t.restaurant else "",
            "retry_count": t.retry_count,
            "error_message": t.error_message,
        }
        for t in failed_tasks_qs
    ]
    total_reviews_collected = restaurants_qs.aggregate(total=Sum("reviews_collected")).get("total") or 0

    if search:
        restaurants_qs = restaurants_qs.filter(
            Q(name__icontains=search)
            | Q(zomato_id__icontains=search)
            | Q(address__icontains=search)
            | Q(cuisines__icontains=search)
            | Q(url__icontains=search)
        )

    restaurants_list = list(restaurants_qs[:150])
    res_uuids = [r.restaurant_uuid for r in restaurants_list]

    task_map = {}
    for t in ScrapeTask.objects.filter(restaurant_id__in=res_uuids):
        task_map.setdefault(t.restaurant_id, {})[t.task_type] = t

    rows = []
    for r in restaurants_list:
        details_status, details_error, reviews_status, reviews_error = _resolve_restaurant_task_statuses(
            task_map.get(r.restaurant_uuid, {})
        )
        rows.append(
            {
                "restaurant_uuid": str(r.restaurant_uuid),
                "scrape_uuid": str(r.scrape_id),
                "zomato_id": r.zomato_id or "",
                "name": r.name,
                "url": r.url,
                "address": r.address,
                "mobile_number": r.mobile_number,
                "cuisines": r.cuisines,
                "dining_rating": r.dining_rating,
                "delivery_rating": r.delivery_rating,
                "dining_rating_count": r.dining_rating_count,
                "delivery_rating_count": r.delivery_rating_count,
                "cost_for_one": r.cost_for_one,
                "distance": r.distance,
                "rating_subtitle": r.rating_subtitle,
                "image_url": r.image_url,
                "reviews_collected": r.reviews_collected,
                "details_status": details_status,
                "details_error": details_error,
                "reviews_status": reviews_status,
                "reviews_error": reviews_error,
                "scrape_time": format_datetime(r.scrape_time),
            }
        )

    recent_jobs_list = list(jobs_qs.order_by("-scrap_start_timing")[:20])
    recent_job_ids = [j.scrap_uuid for j in recent_jobs_list]
    job_failures_map = {}
    for t in (
        ScrapeTask.objects.select_related("restaurant")
        .filter(scrape_id__in=recent_job_ids, status=TASK_STATUS_PERMANENTLY_FAILED)
        .order_by("task_type", "restaurant__name", "task_uuid")
    ):
        bucket = job_failures_map.setdefault(
            t.scrape_id,
            {"failed_tasks_count": 0, "details_failed_count": 0, "reviews_failed_count": 0, "failed_tasks": []},
        )
        bucket["failed_tasks_count"] += 1
        if t.task_type == TASK_TYPE_DETAILS or (t.task_type == TASK_TYPE_RESTAURANT and not t.details_completed):
            bucket["details_failed_count"] += 1
        elif t.task_type == TASK_TYPE_REVIEWS or (t.task_type == TASK_TYPE_RESTAURANT and t.details_completed):
            bucket["reviews_failed_count"] += 1
        bucket["failed_tasks"].append(
            {
                "task_uuid": str(t.task_uuid),
                "task_type": t.task_type,
                "stage": "reviews" if (t.task_type == TASK_TYPE_REVIEWS or t.details_completed) else "details",
                "restaurant_uuid": str(t.restaurant_id),
                "restaurant_name": (t.restaurant.name or t.restaurant.url) if t.restaurant else "",
                "error_message": t.error_message,
            }
        )

    recent_jobs = [
        {
            "scrap_uuid": str(j.scrap_uuid),
            "location": j.location,
            "status": j.status,
            "total_discovered": j.total_discovered,
            "total_completed": j.total_completed,
            "total_reviews": j.total_reviews,
            "total_tasks": j.total_tasks,
            "completed_tasks": j.completed_tasks,
            "failed_tasks_count": j.failed_tasks or job_failures_map.get(j.scrap_uuid, {}).get("failed_tasks_count", 0),
            "details_failed_count": job_failures_map.get(j.scrap_uuid, {}).get("details_failed_count", 0),
            "reviews_failed_count": job_failures_map.get(j.scrap_uuid, {}).get("reviews_failed_count", 0),
            "failed_tasks": job_failures_map.get(j.scrap_uuid, {}).get("failed_tasks", []),
            "scrap_start_timing": format_datetime(j.scrap_start_timing),
            "scrap_complete_timing": format_datetime(j.scrap_complete_timing),
            "started_by_email": j.started_by.email if j.started_by else "",
        }
        for j in recent_jobs_list
    ]

    total_tasks_count = tasks_qs.count()
    completed_tasks_count = tasks_qs.filter(status=TASK_STATUS_COMPLETED).count()

    return {
        "kpis": {
            "total_restaurants": total_restaurants,
            "details_completed": details_completed,
            "reviews_completed": reviews_completed,
            "total_tasks": total_tasks_count,
            "completed_tasks": completed_tasks_count,
            "failed_tasks_count": len(failed_tasks),
            "total_reviews_collected": total_reviews_collected,
        },
        "failed_tasks": failed_tasks,
        "workers": get_worker_stats(),
        "recent_jobs": recent_jobs,
        "rows": rows,
    }
