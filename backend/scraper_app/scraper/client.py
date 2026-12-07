import html
import json
import re
import time
from http.cookies import SimpleCookie
from urllib.parse import quote, urljoin
import requests
from django.conf import settings

from .text_utils import BASE_URL, find_value

AUTH_CSRF_API_URL = f"{BASE_URL}/webroutes/auth/csrf"
TIMEOUT = 45
MAX_RETRIES = 3

DEFAULT_HEADERS = {
    "Accept": "*/*",
    "Accept-Language": "en-GB,en-US;q=0.9,en;q=0.8",
    "Origin": BASE_URL,
    "Sec-Ch-Ua": '"Not-A.Brand";v="99", "Google Chrome";v="157", "Chromium";v="157"',
    "Sec-Ch-Ua-Mobile": "?1",
    "Sec-Ch-Ua-Platform": '"Android"',
    "User-Agent": (
        "Mozilla/5.0 (Linux; Android 16; Pixel 10) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/157.0.0.0 Mobile Safari/537.36"
    ),
}


def normalize_zomato_link(raw_link):
    if not raw_link or not isinstance(raw_link, str):
        return ""
    cleaned = html.unescape(raw_link.strip()).replace("\\/", "/")
    if cleaned.startswith("//"):
        return "https:" + cleaned
    if cleaned.startswith("/"):
        return urljoin(BASE_URL, cleaned)
    if cleaned.startswith("http"):
        return cleaned
    return ""


def parse_preloaded_state(page_html):
    if not page_html or not isinstance(page_html, str):
        return None
    pattern = re.compile(
        r"window\.__PRELOADED_STATE__\s*=\s*"
        r'JSON\.parse\(("(?:\\.|[^"\\])*")\)\s*;',
        re.S,
    )
    match = pattern.search(page_html)
    if not match:
        return None
    try:
        raw_json_str = json.loads(match.group(1))
        return json.loads(raw_json_str) if isinstance(raw_json_str, str) else raw_json_str
    except (ValueError, TypeError):
        return None


def apply_locus_cookies(session, loc, force=False):
    if not isinstance(loc, dict):
        return
    z_loc = loc.get("zomato_location_obj") if isinstance(loc.get("zomato_location_obj"), dict) else {}
    city_id = z_loc.get("cityId") or loc.get("city_id") or loc.get("cityId")
    entity_id = z_loc.get("entityId") or loc.get("entity_id") or loc.get("entityId") or city_id
    entity_type = z_loc.get("entityType") or loc.get("entity_type") or loc.get("entityType") or "subzone"
    lat = (
        z_loc.get("latitude")
        if z_loc.get("latitude") is not None
        else (loc.get("lat") if loc.get("lat") is not None else loc.get("latitude"))
    )
    lng = (
        z_loc.get("longitude")
        if z_loc.get("longitude") is not None
        else (loc.get("lng") if loc.get("lng") is not None else loc.get("longitude"))
    )
    dsz_id = z_loc.get("deliverySubzoneId") or loc.get("delivery_subzone_id") or loc.get("deliverySubzoneId")
    title = z_loc.get("displayTitle") or loc.get("title") or loc.get("displayTitle") or loc.get("entityName") or ""
    place_name = z_loc.get("placeName") or loc.get("place_name") or loc.get("placeName") or ""
    fetch_from_google = bool(z_loc.get("fetchFromGoogle", loc.get("fetch_from_google", False)))

    if (force or not session.cookies.get("fbcity")) and city_id not in (None, "", 0, "0"):
        session.cookies.set("fbcity", str(city_id), domain=".zomato.com", path="/")
    if (force or not session.cookies.get("ltv")) and entity_id not in (None, "", 0, "0"):
        session.cookies.set("ltv", str(entity_id), domain=".zomato.com", path="/")
        session.cookies.set("lty", str(entity_id), domain=".zomato.com", path="/")
    if (force or not session.cookies.get("locus")) and lat is not None and lng is not None:
        locus_obj = {
            "addressId": int(z_loc.get("addressId") or loc.get("address_id") or loc.get("addressId") or 0),
            "lat": float(lat),
            "lng": float(lng),
            "cityId": int(city_id) if str(city_id).isdigit() else 0,
            "ltv": int(entity_id) if str(entity_id).isdigit() else 0,
            "lty": str(entity_type or "subzone"),
            "fetchFromGoogle": fetch_from_google,
        }
        if str(dsz_id).isdigit() and int(dsz_id) > 0:
            locus_obj["dszId"] = int(dsz_id)
        if title:
            locus_obj["fen"] = title
        if place_name:
            locus_obj["placeName"] = place_name
        encoded_locus = quote(json.dumps(locus_obj, separators=(",", ":")), safe="")
        session.cookies.set("locus", encoded_locus, domain=".zomato.com", path="/")


def extract_csrf_from_html(page_html):
    match = re.search(r'"csrf(?:Token|_token)?"\s*:\s*"([a-f0-9]{16,64})"', page_html, re.I)
    if match:
        return match.group(1)
    state = parse_preloaded_state(page_html)
    if state:
        val = find_value(state, ["csrf", "csrfToken", "csrf_token", "x-zomato-csrft"])
        if isinstance(val, str) and len(val) >= 16:
            return val
    return None


def refresh_csrf_header(target_session, fallback_csrf=None):
    csrf = target_session.cookies.get("csrf") or fallback_csrf
    if csrf:
        if not target_session.cookies.get("csrf"):
            target_session.cookies.set("csrf", csrf, domain=".zomato.com", path="/")
        target_session.headers["x-zomato-csrft"] = csrf
    else:
        target_session.headers.pop("x-zomato-csrft", None)


def request_with_retry(method, url, target_session, **kwargs):
    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        refresh_csrf_header(target_session)
        try:
            response = target_session.request(method, url, timeout=TIMEOUT, **kwargs)
            if response.status_code in (429, 500, 502, 503, 504):
                if attempt < MAX_RETRIES:
                    retry_after = response.headers.get("Retry-After")
                    try:
                        delay = max(int(retry_after), attempt * 3)
                    except (TypeError, ValueError):
                        delay = attempt * 3
                    time.sleep(delay)
                    continue
            return response
        except requests.RequestException as error:
            last_error = error
            if attempt < MAX_RETRIES:
                time.sleep(attempt * 3)
    if last_error:
        raise last_error
    raise requests.RequestException("Request failed after retries.")


def sync_csrf_token(target_session, referer=f"{BASE_URL}/"):
    try:
        resp = request_with_retry(
            "GET",
            AUTH_CSRF_API_URL,
            target_session=target_session,
            headers={
                "Accept": "*/*",
                "Referer": referer,
                "Sec-Fetch-Dest": "empty",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Site": "same-origin",
            },
        )
        if resp.status_code == 200:
            data = resp.json()
            token = data.get("csrf") or target_session.cookies.get("csrf")
            if token:
                target_session.cookies.set("csrf", token, domain=".zomato.com", path="/")
                target_session.headers["x-zomato-csrft"] = token
                return token
    except Exception:
        pass
    refresh_csrf_header(target_session)
    return target_session.cookies.get("csrf") or ""


def create_fresh_session(referer=None, use_env_cookie=False, location_payload=None, bootstrap_url=None):
    session = requests.Session()
    headers = dict(DEFAULT_HEADERS)
    if referer:
        headers["Referer"] = referer
    session.headers.update(headers)

    cookie_str = getattr(settings, "ZOMATO_COOKIE", "")
    if use_env_cookie and cookie_str:
        cookie = SimpleCookie()
        cookie.load(cookie_str)
        stale_loc_cookies = {"locus", "fbcity", "ltv", "lty"}
        for name, morsel in cookie.items():
            if name.lower() not in stale_loc_cookies:
                session.cookies.set(name, morsel.value, domain=".zomato.com", path="/")

    if location_payload:
        apply_locus_cookies(session, location_payload, force=True)

    extracted_csrf = None
    if bootstrap_url:
        try:
            resp = session.get(
                bootstrap_url,
                headers={
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Sec-Fetch-Dest": "document",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Site": "none",
                },
                timeout=TIMEOUT,
            )
            if resp.status_code == 200:
                extracted_csrf = extract_csrf_from_html(resp.text)
        except requests.RequestException:
            pass

    if location_payload:
        apply_locus_cookies(session, location_payload, force=True)

    refresh_csrf_header(session, fallback_csrf=extracted_csrf)
    return session
