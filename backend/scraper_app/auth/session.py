from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore

User = get_user_model()

SCRAPER_SESSION_COOKIE = "scraper_sessionid"
SCRAPER_USER_ID_KEY = "_scraper_user_id"
SCRAPER_OAUTH_STATE_KEY = "_scraper_google_oauth_state"


def get_scraper_session(request, create_if_missing=False):
    cookie_key = request.COOKIES.get(SCRAPER_SESSION_COOKIE)
    store = SessionStore(session_key=cookie_key) if cookie_key else SessionStore()
    if create_if_missing and not store.session_key:
        store.create()
    return store


def attach_scraper_cookie(response, session):
    if session and session.session_key:
        response.set_cookie(
            SCRAPER_SESSION_COOKIE,
            session.session_key,
            max_age=getattr(settings, "SESSION_COOKIE_AGE", 1209600),
            httponly=True,
            samesite=getattr(settings, "SESSION_COOKIE_SAMESITE", "Lax"),
            secure=getattr(settings, "SESSION_COOKIE_SECURE", False),
            path="/",
        )
    return response


def set_scraper_user(request, user):
    store = get_scraper_session(request, create_if_missing=True)
    store.cycle_key()
    store[SCRAPER_USER_ID_KEY] = user.pk
    store.save()
    return store


def get_scraper_user(request):
    if hasattr(request, "_scraper_user"):
        return request._scraper_user

    cookie_key = request.COOKIES.get(SCRAPER_SESSION_COOKIE)
    if not cookie_key:
        request._scraper_user = None
        return None

    store = SessionStore(session_key=cookie_key)
    user_id = store.get(SCRAPER_USER_ID_KEY)
    if not user_id:
        request._scraper_user = None
        return None

    user = User.objects.filter(pk=user_id, is_active=True).first()
    request._scraper_user = user
    return user


def clear_scraper_session(request, response):
    cookie_key = request.COOKIES.get(SCRAPER_SESSION_COOKIE)
    if cookie_key:
        store = SessionStore(session_key=cookie_key)
        store.flush()
    response.delete_cookie(SCRAPER_SESSION_COOKIE, path="/")
    request._scraper_user = None
    return response
