from django.urls import path

from scraper_app.views import CurrentUserView, GoogleCallbackView, GoogleLoginView, GoogleLogoutView

urlpatterns = [
    path("google/login/", GoogleLoginView.as_view(), name="google_login"),
    path("google/callback/", GoogleCallbackView.as_view(), name="google_callback"),
    path("google/logout/", GoogleLogoutView.as_view(), name="google_logout"),
    path("me/", CurrentUserView.as_view(), name="current_user"),
]
