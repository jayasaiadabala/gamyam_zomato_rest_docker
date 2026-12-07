from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("auth/", include("scraper_app.auth.urls")),
    path("api/", include("scraper_app.api.urls")),
]
