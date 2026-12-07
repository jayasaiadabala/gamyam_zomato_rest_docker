from django.urls import path

from scraper_app.views import (
    DashboardStatsView,
    ExportRestaurantsCsvView,
    LocationResolveView,
    LocationSearchView,
    StartScrapeJobView,
    TerminateJobView,
)

urlpatterns = [
    path("locations/search/", LocationSearchView.as_view(), name="api_search_locations"),
    path("locations/resolve/", LocationResolveView.as_view(), name="api_resolve_location"),
    path("scrape/start/", StartScrapeJobView.as_view(), name="api_start_scrape"),
    path("scrape/terminate/", TerminateJobView.as_view(), name="api_terminate_job"),
    path("dashboard/stats/", DashboardStatsView.as_view(), name="api_dashboard_stats"),
    path("export/csv/", ExportRestaurantsCsvView.as_view(), name="api_export_csv"),
]
