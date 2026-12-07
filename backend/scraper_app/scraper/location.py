import json
from urllib.parse import unquote, urlparse
from django.conf import settings

from .client import (
    apply_locus_cookies,
    create_fresh_session,
    refresh_csrf_header,
    request_with_retry,
    sync_csrf_token,
)
from .text_utils import (
    BASE_URL,
    city_name_to_slug,
    clean_text,
    extract_city_slug_from_url,
    find_named_object,
    find_value,
    recursive_walk,
)

LOCATION_API_URL = f"{BASE_URL}/webroutes/location/search"
LOCATION_GET_API_URL = f"{BASE_URL}/webroutes/location/get"


def _parse_location_items(payload):
    results = []
    seen = set()
    raw_items = payload.get("locationSuggestions") if isinstance(payload, dict) else []
    if not isinstance(raw_items, list):
        raw_items = list(recursive_walk(payload))

    for item in raw_items:
        if not isinstance(item, dict):
            continue
        place_obj = item.get("place") if isinstance(item.get("place"), dict) else {}

        title = (
            item.get("entity_name")
            or item.get("entityName")
            or place_obj.get("place_name")
            or item.get("title")
            or item.get("name")
        )
        if not title or not isinstance(title, str):
            continue

        subtitle = (
            item.get("entity_subtitle")
            or item.get("display_subtitle")
            or item.get("subtitle")
            or place_obj.get("place_name_secondary")
            or ""
        )
        raw_url = item.get("url") or item.get("entity_url") or item.get("entityUrl") or ""
        if raw_url and not raw_url.startswith("http"):
            raw_url = f"{BASE_URL}{raw_url if raw_url.startswith('/') else '/' + raw_url}"

        city_id = str(item.get("city_id") or item.get("cityId") or place_obj.get("city_id") or "")
        place_id = str(place_obj.get("place_id") or item.get("place_id") or item.get("placeId") or "0")
        place_type = str(place_obj.get("place_type") or item.get("place_type") or item.get("placeType") or "")
        place_name = str(place_obj.get("place_name") or item.get("place_name") or item.get("placeName") or "")
        entity_type = str(item.get("entity_type") or item.get("entityType") or item.get("type") or "").lower()
        entity_id = str(item.get("entity_id") or item.get("entityId") or item.get("id") or city_id or "0")

        is_google_place = (
            place_id.startswith("ChIJ")
            or place_type == "GOOGLE_PLACE"
            or entity_type in ("google_place", "place")
            or (entity_id in ("0", "", "None") and not city_id)
        )
        if is_google_place:
            place_type = "GOOGLE_PLACE"
            if not place_name:
                place_name = title
            if entity_id == place_id or not entity_id or entity_id == "None":
                entity_id = "0"
            entity_type = ""
        elif not entity_type:
            entity_type = "subzone" if entity_id != city_id else "city"

        cell_id = str(place_obj.get("cell_id") or item.get("cell_id") or item.get("cellId") or "0")
        dsz_id = item.get("delivery_subzone_id") or item.get("deliverySubzoneId") or place_obj.get("delivery_subzone_id") or 0
        city_name = clean_text(item.get("city_name") or item.get("cityName") or place_obj.get("city_name") or "")
        city_slug = extract_city_slug_from_url(raw_url, city_name) if (raw_url or city_name) else ""

        lat = next(
            (
                v
                for v in (item.get("entity_latitude"), place_obj.get("latitude"), item.get("lat"), item.get("latitude"))
                if v not in (None, 0, "0", "")
            ),
            None,
        )
        lng = next(
            (
                v
                for v in (
                    item.get("entity_longitude"),
                    place_obj.get("longitude"),
                    item.get("lng"),
                    item.get("lon"),
                    item.get("longitude"),
                )
                if v not in (None, 0, "0", "")
            ),
            None,
        )

        dedupe_key = f"{title.lower()}|{subtitle.lower()}|{entity_id}|{place_id}"
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)

        results.append(
            {
                "title": title,
                "subtitle": subtitle,
                "city_name": city_name,
                "city_slug": city_slug,
                "url": raw_url,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "city_id": city_id,
                "place_id": place_id,
                "place_type": place_type,
                "place_name": place_name,
                "cell_id": cell_id,
                "delivery_subzone_id": dsz_id,
                "fetch_from_google": is_google_place,
                "lat": lat,
                "lng": lng,
                "resolved": False,
            }
        )

    return results[:15]


def search_zomato_locations(query, lat=17.402, lon=78.473):
    clean_q = (query or "").strip()
    if not clean_q:
        return {"source": "empty", "locations": []}

    for use_cookie in (False, True):
        if use_cookie and not getattr(settings, "ZOMATO_COOKIE", ""):
            continue
        session = create_fresh_session(referer=f"{BASE_URL}/", use_env_cookie=use_cookie)
        try:
            resp = request_with_retry(
                "GET",
                LOCATION_API_URL,
                target_session=session,
                params={"q": clean_q, "lat": str(lat), "lon": str(lon)},
                headers={"Content-Type": "application/json"},
            )
            if resp.status_code == 200:
                locations = _parse_location_items(resp.json())
                if locations:
                    return {"source": "zomato_api", "locations": locations}
        except Exception:
            pass

    return {"source": "empty", "locations": []}


def _extract_location_from_response(resp, payload):
    loc_details = {}
    if isinstance(payload, dict):
        for candidate in (
            payload.get("locationDetails"),
            find_named_object(payload, "locationDetails"),
            find_named_object(payload, "currentLocation"),
            find_named_object(payload, "location"),
        ):
            if isinstance(candidate, dict) and (
                candidate.get("cityId") or candidate.get("entityId") or candidate.get("deliverySubzoneId")
            ):
                loc_details.update(candidate)
                break

    raw_locus = resp.cookies.get("locus")
    if raw_locus:
        try:
            locus_json = json.loads(unquote(raw_locus))
            if isinstance(locus_json, dict):
                if locus_json.get("cityId") and not loc_details.get("cityId"):
                    loc_details["cityId"] = locus_json["cityId"]
                if locus_json.get("ltv") and not loc_details.get("entityId"):
                    loc_details["entityId"] = locus_json["ltv"]
                if locus_json.get("lty") and not loc_details.get("entityType"):
                    loc_details["entityType"] = locus_json["lty"]
                if locus_json.get("dszId") and not loc_details.get("deliverySubzoneId"):
                    loc_details["deliverySubzoneId"] = locus_json["dszId"]
                if locus_json.get("lat") and not loc_details.get("latitude"):
                    loc_details["latitude"] = locus_json["lat"]
                if locus_json.get("lng") and not loc_details.get("longitude"):
                    loc_details["longitude"] = locus_json["lng"]
                if locus_json.get("placeName") and not loc_details.get("placeName"):
                    loc_details["placeName"] = locus_json["placeName"]
        except Exception:
            pass

    fbcity = resp.cookies.get("fbcity")
    if fbcity and fbcity.isdigit() and not loc_details.get("cityId"):
        loc_details["cityId"] = int(fbcity)

    return loc_details


def resolve_zomato_location_url(loc_data, session=None):
    title = (loc_data.get("title") or "").strip()
    entity_id = str(loc_data.get("entity_id") or loc_data.get("entityId") or "0").strip()
    entity_type = (loc_data.get("entity_type") or loc_data.get("entityType") or "").strip()
    lat = loc_data.get("lat") if loc_data.get("lat") is not None else loc_data.get("latitude")
    lng = loc_data.get("lng") if loc_data.get("lng") is not None else loc_data.get("longitude")
    place_id = str(loc_data.get("place_id") or loc_data.get("placeId") or "0")
    place_type = str(loc_data.get("place_type") or loc_data.get("placeType") or "")
    place_name = str(loc_data.get("place_name") or loc_data.get("placeName") or (title if place_type == "GOOGLE_PLACE" else ""))
    cell_id = str(loc_data.get("cell_id") or loc_data.get("cellId") or "0")

    if place_id.startswith("ChIJ") or place_type == "GOOGLE_PLACE":
        place_type = "GOOGLE_PLACE"
        if not place_name:
            place_name = title
        if not entity_id or entity_id == place_id:
            entity_id = "0"
        if entity_type in ("google_place", "place"):
            entity_type = ""

    if session is None:
        session = create_fresh_session(
            referer=f"{BASE_URL}/",
            use_env_cookie=bool(getattr(settings, "ZOMATO_COOKIE", "")),
            location_payload=loc_data,
            bootstrap_url=f"{BASE_URL}/",
        )

    sync_csrf_token(session)
    resolved_payload = dict(loc_data)

    params = {
        "lat": str(lat if lat is not None else 0),
        "lon": str(lng if lng is not None else 0),
        "entity_id": entity_id or "0",
        "entity_type": entity_type,
        "userDefinedLatitude": str(lat if lat is not None else 0),
        "userDefinedLongitude": str(lng if lng is not None else 0),
        "placeId": place_id,
        "placeType": place_type,
        "placeName": place_name,
        "cellId": cell_id,
        "addressId": "0",
        "isOrderLocation": "1",
        "forceEntityName": place_name or title,
        "res_id": "0",
        "pageType": "search",
        "persist": "true",
    }

    try:
        resp = request_with_retry(
            "GET",
            LOCATION_GET_API_URL,
            target_session=session,
            params=params,
            headers={"Content-Type": "application/json", "Referer": f"{BASE_URL}/"},
        )
        if resp.status_code == 200:
            payload = resp.json()
            loc_details = _extract_location_from_response(resp, payload)
            page_info = payload.get("pageInfo") or {}
            raw_page_url = (
                loc_details.get("pageUrl")
                or loc_details.get("otherRestaurantsUrl")
                or page_info.get("pageUrl")
                or page_info.get("ogPageUrl")
                or find_value(payload, ["pageUrl", "ogPageUrl"])
                or ""
            )
            resolved_city_name = clean_text(loc_details.get("cityName") or resolved_payload.get("city_name") or "")
            clean_page_path = ""
            full_url = resolved_payload.get("url") or ""
            if raw_page_url and isinstance(raw_page_url, str):
                clean_path = raw_page_url.split("?")[0].split("#")[0].rstrip("/")
                if clean_path:
                    if clean_path.startswith("http"):
                        full_url = clean_path
                        clean_page_path = urlparse(clean_path).path
                    else:
                        clean_page_path = clean_path if clean_path.startswith("/") else f"/{clean_path}"
                        full_url = f"{BASE_URL}{clean_page_path}"

            if resolved_city_name:
                city_slug = city_name_to_slug(resolved_city_name)
            elif full_url:
                city_slug = extract_city_slug_from_url(full_url, "")
                resolved_city_name = city_slug.replace("-", " ").title()
            else:
                first_part = title.split(",")[0].strip()
                resolved_city_name = first_part
                city_slug = city_name_to_slug(first_part)

            if not full_url and city_slug:
                full_url = f"{BASE_URL}/{city_slug}/restaurants"
            if not clean_page_path and full_url:
                clean_page_path = urlparse(full_url).path

            resolved_lat = loc_details.get("latitude") if loc_details.get("latitude") not in (None, 0, "0") else lat
            resolved_lng = loc_details.get("longitude") if loc_details.get("longitude") not in (None, 0, "0") else lng

            resolved_payload.update(
                {
                    "entity_id": str(loc_details.get("entityId") or entity_id or "0"),
                    "entity_type": str(loc_details.get("entityType") or entity_type or "subzone"),
                    "city_id": str(loc_details.get("cityId") or resolved_payload.get("city_id") or ""),
                    "city_name": resolved_city_name,
                    "city_slug": city_slug,
                    "url": full_url,
                    "page_url": clean_page_path,
                    "delivery_subzone_id": loc_details.get("deliverySubzoneId")
                    or resolved_payload.get("delivery_subzone_id")
                    or 0,
                    "place_id": str(loc_details.get("placeId") or place_id),
                    "place_type": str(loc_details.get("placeType") or place_type),
                    "place_name": str(loc_details.get("placeName") or place_name or title),
                    "cell_id": str(loc_details.get("cellId") or cell_id),
                    "lat": resolved_lat,
                    "lng": resolved_lng,
                    "zomato_location_obj": loc_details,
                    "resolved": True,
                }
            )
            apply_locus_cookies(session, resolved_payload, force=True)
            refresh_csrf_header(session)
            return resolved_payload
    except Exception:
        pass

    return {**resolved_payload, "resolved": False}
