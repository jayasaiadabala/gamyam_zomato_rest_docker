import secrets
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponseBadRequest, HttpResponseForbidden
from django.shortcuts import redirect
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from scraper_app.auth.session import (
    SCRAPER_OAUTH_STATE_KEY,
    attach_scraper_cookie,
    clear_scraper_session,
    get_scraper_session,
    set_scraper_user,
)


User = get_user_model()

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


class GoogleLoginView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        state = secrets.token_urlsafe(32)
        scraper_session = get_scraper_session(request, create_if_missing=True)
        scraper_session[SCRAPER_OAUTH_STATE_KEY] = state
        scraper_session.save()

        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
        response = redirect(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")
        return attach_scraper_cookie(response, scraper_session)


class GoogleCallbackView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if request.GET.get("error"):
            return HttpResponseBadRequest(f"Google OAuth error: {request.GET.get('error')}")

        scraper_session = get_scraper_session(request, create_if_missing=False)
        expected_state = scraper_session.pop(SCRAPER_OAUTH_STATE_KEY, None)
        if expected_state is not None:
            scraper_session.save()

        returned_state = request.GET.get("state")
        if not expected_state or returned_state != expected_state:
            return HttpResponseForbidden("Invalid OAuth state parameter.")

        code = request.GET.get("code")
        if not code:
            return HttpResponseBadRequest("Missing authorization code.")

        token_response = requests.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
            timeout=10,
        )
        if not token_response.ok:
            return HttpResponseBadRequest("Failed to exchange authorization code for token.")

        access_token = token_response.json().get("access_token")
        if not access_token:
            return HttpResponseBadRequest("No access token returned by Google.")

        userinfo_response = requests.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
        if not userinfo_response.ok:
            return HttpResponseBadRequest("Failed to fetch user profile from Google.")

        profile = userinfo_response.json()
        email = (profile.get("email") or "").strip().lower()
        if not email:
            return HttpResponseBadRequest("Google account email is missing.")

        if profile.get("email_verified") is False:
            return HttpResponseForbidden("Google account email is not verified.")

        full_name = profile.get("name") or ""
        first_name = profile.get("given_name") or full_name.split(" ")[0]
        last_name = profile.get("family_name") or ""

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "username": email,
                "first_name": first_name,
                "last_name": last_name,
            },
        )
        if created:
            user.set_unusable_password()
            user.save()

        authed_session = set_scraper_user(request, user)
        response = redirect(settings.LOGIN_REDIRECT_URL)
        return attach_scraper_cookie(response, authed_session)


class GoogleLogoutView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        response = Response({"logged_out": True}, status=status.HTTP_200_OK)
        return clear_scraper_session(request, response)

    def post(self, request):
        response = Response({"logged_out": True}, status=status.HTTP_200_OK)
        return clear_scraper_session(request, response)
