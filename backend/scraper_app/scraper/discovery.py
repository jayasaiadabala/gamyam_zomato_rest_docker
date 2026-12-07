import json
import time
from urllib.parse import urlencode, urlparse
from django.conf import settings

from .client import (
    create_fresh_session,
    extract_csrf_from_html,
    normalize_zomato_link,
    parse_preloaded_state,
    refresh_csrf_header,
    request_with_retry,
    sync_csrf_token,
)
from .location import resolve_zomato_location_url
from .text_utils import (
    BASE_URL,
    clean_text,
    normalize_url,
    parse_int,
    parse_number,
    parse_string_list,
    recursive_walk,
)

SEARCH_API_URL = f"{BASE_URL}/webroutes/search/home"
MAX_CITY_PAGES = 2000
CITY_PAGE_DELAY = 0.4


def parse_search_card_metadata(card):
    if not isinstance(card, dict):
        return {}
    info = card.get("info") if isinstance(card.get("info"), dict) else card
    res_id = str(info.get("resId") or info.get("res_id") or card.get("resId") or "").strip()
    name = clean_text(info.get("name") or card.get("name") or "")

    img_url = ""
    for img_key in ("o2FeaturedImage", "image", "featuredImage"):
        img_val = info.get(img_key)
        if isinstance(img_val, dict) and img_val.get("url"):
            img_url = normalize_zomato_link(img_val["url"])
            break
        if isinstance(img_val, str) and img_val:
            img_url = normalize_zomato_link(img_val)
            break

    rating_obj = info.get("rating") if isinstance(info.get("rating"), dict) else {}
    rating_new = info.get("ratingNew") if isinstance(info.get("ratingNew"), dict) else {}
    ratings_map = rating_new.get("ratings") if isinstance(rating_new.get("ratings"), dict) else {}
    dining_obj = ratings_map.get("DINING") if isinstance(ratings_map.get("DINING"), dict) else {}
    delivery_obj = ratings_map.get("DELIVERY") if isinstance(ratings_map.get("DELIVERY"), dict) else {}

    dining_rating = parse_number(dining_obj.get("rating") or dining_obj.get("ratingV2"))
    dining_votes = parse_int(dining_obj.get("reviewCount"))
    delivery_rating = parse_number(delivery_obj.get("rating") or delivery_obj.get("ratingV2"))
    delivery_votes = parse_int(delivery_obj.get("reviewCount"))
    rating_subtitle = clean_text(rating_obj.get("rating_subtitle") or dining_obj.get("sideSubTitle") or "")

    cfo_obj = info.get("cfo") if isinstance(info.get("cfo"), dict) else {}
    cost_text_obj = info.get("costText") if isinstance(info.get("costText"), dict) else {}
    cost_for_one = clean_text(cfo_obj.get("text") or cost_text_obj.get("text") or "")

    loc_obj = info.get("locality") if isinstance(info.get("locality"), dict) else {}
    address_str = clean_text(loc_obj.get("address") or loc_obj.get("name") or "")
    cuisines_str = ", ".join(parse_string_list(info.get("cuisine") or info.get("cuisines")))
    distance = clean_text(card.get("distance") or "")

    out = {}
    if res_id:
        out["zomato_id"] = res_id
    if name:
        out["name"] = name
    if img_url:
        out["image_url"] = img_url
    if dining_rating is not None:
        out["dining_rating"] = dining_rating
    if dining_votes is not None:
        out["dining_rating_count"] = dining_votes
    if delivery_rating is not None:
        out["delivery_rating"] = delivery_rating
    if delivery_votes is not None:
        out["delivery_rating_count"] = delivery_votes
    if rating_subtitle:
        out["rating_subtitle"] = rating_subtitle
    if cost_for_one:
        out["cost_for_one"] = cost_for_one
    if address_str:
        out["address"] = address_str
    if cuisines_str:
        out["cuisines"] = cuisines_str
    if distance:
        out["distance"] = distance
    return out


def truthy_has_more(value):
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("true", "1", "yes", "y"):
            return True
        if lowered in ("false", "0", "no", "n", ""):
            return False
    return None


def find_search_metadata(obj):
    if not isinstance(obj, dict):
        return None
    sections = obj.get("sections")
    if isinstance(sections, dict):
        meta_section = sections.get("SECTION_SEARCH_META_INFO")
        if isinstance(meta_section, dict):
            if "searchMetadata" in meta_section and isinstance(meta_section["searchMetadata"], dict):
                return meta_section["searchMetadata"]
            for item in recursive_walk(meta_section):
                for key, value in item.items():
                    if key.lower() == "searchmetadata" and isinstance(value, dict):
                        return value
    for item in recursive_walk(obj):
        for key, value in item.items():
            if key.lower() == "searchmetadata" and isinstance(value, dict):
                if any(k in value for k in ("postbackParams", "hasMore", "totalResults")):
                    return value
    return None


def _build_apply_filter_payload(loc_payload, city_name, context="delivery"):
    z_loc = loc_payload.get("zomato_location_obj") if isinstance(loc_payload.get("zomato_location_obj"), dict) else {}
    lat = z_loc.get("latitude") if z_loc.get("latitude") is not None else (loc_payload.get("lat") or 0)
    lng = z_loc.get("longitude") if z_loc.get("longitude") is not None else (loc_payload.get("lng") or 0)
    entity_id = z_loc.get("entityId") or loc_payload.get("entity_id") or 0
    entity_type = z_loc.get("entityType") or loc_payload.get("entity_type") or "subzone"
    city_id = z_loc.get("cityId") or loc_payload.get("city_id") or 0
    dsz_id = z_loc.get("deliverySubzoneId") or loc_payload.get("delivery_subzone_id") or 0
    place_id = str(z_loc.get("placeId") or loc_payload.get("place_id") or (dsz_id if dsz_id else "0"))
    place_type = str(z_loc.get("placeType") or loc_payload.get("place_type") or ("DSZ" if dsz_id else ""))
    cell_id = str(z_loc.get("cellId") or loc_payload.get("cell_id") or "0")
    title = z_loc.get("displayTitle") or loc_payload.get("title") or city_name
    place_name = z_loc.get("placeName") or loc_payload.get("place_name") or title

    filters_data = {
        "searchMetadata": {
            "previousSearchParams": json.dumps(
                {
                    "PreviousSearchId": "",
                    "PreviousSearchFilter": ['{"category_context":"delivery_home"}', ""],
                },
                separators=(",", ":"),
            ),
            "postbackParams": "{}",
            "totalResults": 0,
            "hasMore": True,
            "getInactive": False,
        },
        "dineoutAdsMetaData": {},
        "appliedFilter": [
            {
                "filterType": "category_sheet",
                "filterValue": "delivery_home",
                "isHidden": True,
                "isApplied": True,
                "postKey": '{"category_context":"delivery_home"}',
            }
        ],
        "urlParamsForAds": {},
    }

    payload = {
        "context": context,
        "filters": json.dumps(filters_data),
        "addressId": int(z_loc.get("addressId", 0)),
        "entityId": int(entity_id) if str(entity_id).isdigit() else entity_id,
        "entityType": entity_type,
        "locationType": str(z_loc.get("locationType", "")),
        "isOrderLocation": 1,
        "cityId": int(city_id) if str(city_id).isdigit() else city_id,
        "latitude": float(lat) if lat else 0,
        "longitude": float(lng) if lng else 0,
        "userDefinedLatitude": float(lat) if lat else 0,
        "userDefinedLongitude": float(lng) if lng else 0,
        "entityName": z_loc.get("entityName") or place_name,
        "orderLocationName": z_loc.get("orderLocationName") or place_name,
        "cityName": z_loc.get("cityName") or city_name,
        "countryId": int(z_loc.get("countryId", 1)),
        "countryName": z_loc.get("countryName", "India"),
        "displayTitle": title,
        "o2Serviceable": bool(z_loc.get("o2Serviceable", True)),
        "placeId": place_id,
        "cellId": cell_id,
        "deliverySubzoneId": int(dsz_id) if str(dsz_id).isdigit() else 0,
        "placeType": place_type,
        "placeName": place_name,
        "isO2City": bool(z_loc.get("isO2City", True)),
        "fetchFromGoogle": bool(z_loc.get("fetchFromGoogle", place_type == "GOOGLE_PLACE")),
        "fetchedFromCookie": False,
        "isO2OnlyCity": bool(z_loc.get("isO2OnlyCity", False)),
        "address_template": z_loc.get("address_template", []),
        "otherRestaurantsUrl": str(z_loc.get("otherRestaurantsUrl", "")),
    }
    return payload, filters_data


def _extract_section_search_cards(root_obj, register_fn):
    added = 0
    search_sections = []
    if isinstance(root_obj, dict):
        sections = root_obj.get("sections")
        if isinstance(sections, dict) and isinstance(sections.get("SECTION_SEARCH_RESULT"), list):
            search_sections.append(sections["SECTION_SEARCH_RESULT"])
        else:
            for item in recursive_walk(root_obj):
                sec = item.get("SECTION_SEARCH_RESULT")
                if isinstance(sec, list):
                    search_sections.append(sec)

    for result_list in search_sections:
        for item in result_list:
            if not isinstance(item, dict):
                continue
            info = item.get("info") if isinstance(item.get("info"), dict) else {}
            action = item.get("cardAction") if isinstance(item.get("cardAction"), dict) else {}
            order_obj = item.get("order") if isinstance(item.get("order"), dict) else {}
            order_action = order_obj.get("actionInfo") if isinstance(order_obj.get("actionInfo"), dict) else {}

            res_id = str(info.get("resId") or info.get("res_id") or item.get("resId") or "").strip()
            if not res_id or not ("restaurant" in str(item.get("type") or "") or info):
                continue

            name = info.get("name") or item.get("name")
            card_meta = parse_search_card_metadata(item)
            raw_url = (
                action.get("clickUrl")
                or action.get("click_url")
                or order_action.get("clickUrl")
                or info.get("url")
                or item.get("url")
                or ""
            )
            if raw_url and register_fn(raw_url, name, allow_city_slug=True, card_meta=card_meta, res_id=res_id):
                added += 1

    return added


def _paginate_search_home(session, location_payload, city_name, referer_url, register, initial_meta=None):
    search_payload, search_filters = _build_apply_filter_payload(location_payload, city_name, context="delivery")
    search_meta = search_filters["searchMetadata"]

    if isinstance(initial_meta, dict) and initial_meta.get("postbackParams"):
        raw_pb = initial_meta["postbackParams"]
        pb_str = raw_pb if isinstance(raw_pb, str) else json.dumps(raw_pb, separators=(",", ":"))
        search_meta["postbackParams"] = pb_str
        if initial_meta.get("previousSearchParams"):
            raw_prev = initial_meta["previousSearchParams"]
            search_meta["previousSearchParams"] = (
                raw_prev if isinstance(raw_prev, str) else json.dumps(raw_prev, separators=(",", ":"))
            )
        if initial_meta.get("totalResults") is not None:
            search_meta["totalResults"] = initial_meta["totalResults"]
        search_meta["hasMore"] = True
        if "getInactive" in initial_meta:
            search_meta["getInactive"] = initial_meta["getInactive"]

    empty_streak = 0
    max_empty_batches = 3

    for _page in range(2, MAX_CITY_PAGES + 1):
        if not search_meta.get("hasMore", False):
            break

        search_filters["searchMetadata"] = search_meta
        search_payload["filters"] = json.dumps(search_filters)

        resp = request_with_retry(
            "POST",
            SEARCH_API_URL,
            target_session=session,
            json=search_payload,
            headers={"Content-Type": "application/json", "Referer": referer_url},
        )
        if resp.status_code != 200:
            break

        data = resp.json()
        new_count = _extract_section_search_cards(data, register)

        resp_meta = find_search_metadata(data) or {}
        next_postback = resp_meta.get("postbackParams")
        next_has_more = truthy_has_more(resp_meta.get("hasMore"))
        next_get_inactive = resp_meta.get("getInactive")
        next_prev_params = resp_meta.get("previousSearchParams")

        if new_count == 0:
            empty_streak += 1
        else:
            empty_streak = 0

        if not next_postback or next_has_more is False or empty_streak >= max_empty_batches:
            break

        next_pb_str = (
            next_postback if isinstance(next_postback, str) else json.dumps(next_postback, separators=(",", ":"))
        )
        if next_pb_str == search_meta["postbackParams"] and new_count == 0:
            break

        search_meta["postbackParams"] = next_pb_str
        if next_has_more is not None:
            search_meta["hasMore"] = next_has_more
        if next_get_inactive is not None:
            search_meta["getInactive"] = next_get_inactive
        if next_prev_params:
            search_meta["previousSearchParams"] = (
                next_prev_params if isinstance(next_prev_params, str) else json.dumps(next_prev_params, separators=(",", ":"))
            )

        time.sleep(CITY_PAGE_DELAY)


def discover_restaurants_paginated(city_name, city_slug, target_url, on_restaurant_found, location_payload=None):
    location_payload = dict(location_payload or {})
    session = create_fresh_session(
        referer=f"{BASE_URL}/",
        use_env_cookie=bool(getattr(settings, "ZOMATO_COOKIE", "")),
        bootstrap_url=f"{BASE_URL}/",
    )
    sync_csrf_token(session)

    location_payload = resolve_zomato_location_url(location_payload, session=session)
    if location_payload.get("city_slug"):
        city_slug = location_payload["city_slug"]
    if location_payload.get("city_name"):
        city_name = location_payload["city_name"]
    if location_payload.get("url"):
        target_url = location_payload["url"]

    z_loc = location_payload.get("zomato_location_obj") or {}
    page_url_path = (
        z_loc.get("pageUrl")
        or location_payload.get("page_url")
        or (urlparse(target_url).path if target_url else "")
    )
    dsz_id = z_loc.get("deliverySubzoneId") or location_payload.get("delivery_subzone_id") or ""
    place_name = z_loc.get("placeName") or location_payload.get("place_name") or location_payload.get("title") or ""

    seen_urls = set()
    seen_res_ids = set()

    def register(raw_url, name=None, allow_city_slug=False, card_meta=None, res_id=""):
        norm = normalize_url(raw_url, allow_city_slug=allow_city_slug)
        if not norm or norm in seen_urls:
            return False
        clean_res_id = str(res_id or (card_meta or {}).get("zomato_id") or "").strip()
        if clean_res_id and clean_res_id in seen_res_ids:
            return False
        seen_urls.add(norm)
        if clean_res_id:
            seen_res_ids.add(clean_res_id)
        on_restaurant_found(norm, clean_text(name) if name else "", card_meta or {})
        return True

    referer_url = target_url or (f"{BASE_URL}/{city_slug}/restaurants" if city_slug else f"{BASE_URL}/")
    seeded_meta = None

    if page_url_path:
        query_dict = {}
        if dsz_id not in ("", None, 0, "0"):
            query_dict["delivery_subzone"] = dsz_id
            if place_name:
                query_dict["place_name"] = place_name
        else:
            query_dict["category"] = "1"

        doc_url = f"{BASE_URL}{page_url_path}?{urlencode(query_dict)}" if query_dict else f"{BASE_URL}{page_url_path}"
        try:
            page_resp = request_with_retry(
                "GET",
                doc_url,
                target_session=session,
                headers={"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Referer": f"{BASE_URL}/"},
            )
            if page_resp.status_code == 200:
                referer_url = doc_url
                refresh_csrf_header(session, fallback_csrf=extract_csrf_from_html(page_resp.text))
                state = parse_preloaded_state(page_resp.text)
                if state:
                    _extract_section_search_cards(state, register)
                    seeded_meta = find_search_metadata(state)
        except Exception:
            pass

    sync_csrf_token(session, referer=referer_url)
    _paginate_search_home(
        session=session,
        location_payload=location_payload,
        city_name=city_name,
        referer_url=referer_url,
        register=register,
        initial_meta=seeded_meta,
    )
    return len(seen_urls)
