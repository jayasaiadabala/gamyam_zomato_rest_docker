from rest_framework.authentication import BaseAuthentication
from .session import get_scraper_user


class ScraperSessionAuthentication(BaseAuthentication):
    def authenticate(self, request):
        user = get_scraper_user(request)
        if not user:
            return None
        return (user, None)
