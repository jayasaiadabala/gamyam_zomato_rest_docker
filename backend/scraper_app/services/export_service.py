from scraper_app.models import ScrapeRestaurant
from scraper_app.services.access_service import scope_restaurants_for_user
from scraper_app.utils.csv import build_restaurant_csv_rows


def get_export_queryset(scrap_uuid="", user=None):
    scrap_uuid = (scrap_uuid or "").strip()
    queryset = scope_restaurants_for_user(ScrapeRestaurant.objects.all(), user).order_by("name")
    filename_suffix = "all"

    if scrap_uuid and scrap_uuid != "all":
        queryset = queryset.filter(scrape_id=scrap_uuid)
        filename_suffix = f"scrape_{scrap_uuid[:8]}"

    return queryset, filename_suffix


def build_export_rows(queryset):
    return build_restaurant_csv_rows(queryset)
