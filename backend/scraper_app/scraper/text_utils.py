import html
import re
from urllib.parse import urlparse

BASE_URL = "https://www.zomato.com"

CITY_SLUG_ALIASES = {
    "bengaluru": "bangalore",
    "bangalore": "bangalore",
    "delhi ncr": "ncr",
    "new delhi": "delhi",
}

NON_RESTAURANT_SLUGS = {
    "restaurants",
    "delivery",
    "dine-out",
    "drinks-and-nightlife",
    "collections",
    "events",
    "order-food-online",
    "cafes",
    "bakeries",
    "pubs-bars",
}


def clean_text(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return value
    value = html.unescape(str(value))
    value = re.sub(r"<[^>]+>", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def city_name_to_slug(city_name):
    cleaned = clean_text(city_name).lower()
    if cleaned in CITY_SLUG_ALIASES:
        return CITY_SLUG_ALIASES[cleaned]
    return slugify(cleaned)


def extract_city_slug_from_url(raw_url, fallback_name=""):
    if raw_url:
        parsed = urlparse(raw_url if raw_url.startswith("http") else f"{BASE_URL}{raw_url}")
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            return parts[0].lower()
    return city_name_to_slug(fallback_name)


def normalize_url(url, allow_city_slug=False):
    if not url:
        return ""
    url = html.unescape(str(url).strip()).replace("\\/", "/")
    if url.startswith("//"):
        url = "https:" + url
    if url.startswith("/"):
        url = f"{BASE_URL}{url}"
    url = url.split("?")[0].split("#")[0].rstrip("/")
    parsed = urlparse(url)
    if parsed.netloc.lower() not in ("zomato.com", "www.zomato.com"):
        return ""
    path_parts = [p for p in parsed.path.strip("/").split("/") if p]
    if len(path_parts) < 2:
        return ""
    url_city_slug = path_parts[0].lower()
    if url_city_slug in ("webroutes", "api", "php", "mobile", "partner", "blog", "investor-relations"):
        return ""
    res_slug = path_parts[1].lower()
    if (
        res_slug in NON_RESTAURANT_SLUGS
        or res_slug.endswith("-restaurants")
        or not re.fullmatch(r"[a-z0-9_-]+", res_slug)
    ):
        return ""
    if len(path_parts) == 2 and allow_city_slug:
        return f"{BASE_URL}/{url_city_slug}/{res_slug}/info"
    if len(path_parts) >= 3 and path_parts[2].lower() in (
        "info",
        "order",
        "reviews",
        "menu",
        "photos",
        "book",
    ):
        return f"{BASE_URL}/{url_city_slug}/{res_slug}/info"
    return ""


def recursive_walk(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from recursive_walk(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from recursive_walk(value)


def find_value(obj, keys):
    wanted = {key.lower() for key in keys}
    for item in recursive_walk(obj):
        for key, value in item.items():
            if key.lower() in wanted and value not in (None, "", [], {}):
                return value
    return None


def find_named_object(obj, wanted_name):
    wanted_name = wanted_name.lower()
    for item in recursive_walk(obj):
        for key, value in item.items():
            if key.lower() == wanted_name and isinstance(value, dict):
                return value
    return None


def parse_number(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, dict):
        for key in ("aggregateRating", "ratingValue", "value", "rating", "ratingV2"):
            if key in value:
                result = parse_number(value[key])
                if result is not None:
                    return result
        return None
    cleaned = str(value).replace(",", "")
    match = re.search(r"\d+(?:\.\d+)?", cleaned)
    if match:
        try:
            return float(match.group())
        except ValueError:
            return None
    return None


def parse_int(value):
    num = parse_number(value)
    return int(num) if num is not None else None


def parse_string_list(value):
    if not value:
        return []
    if isinstance(value, list):
        out = []
        for entry in value:
            if isinstance(entry, str):
                cleaned = clean_text(entry)
                if cleaned:
                    out.append(cleaned)
            elif isinstance(entry, dict):
                label = entry.get("name") or entry.get("title") or entry.get("text") or entry.get("label")
                if label:
                    out.append(clean_text(label))
        return out
    if isinstance(value, str):
        return [clean_text(p) for p in value.split(",") if clean_text(p)]
    return []
