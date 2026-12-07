from urllib.parse import urlparse

from .client import create_fresh_session, normalize_zomato_link, parse_preloaded_state, request_with_retry
from .text_utils import (
    BASE_URL,
    clean_text,
    extract_city_slug_from_url,
    find_value,
    parse_int,
    parse_number,
    parse_string_list,
)


def get_current_restaurant(state):
    if not isinstance(state, dict):
        return None, None
    pages = state.get("pages", {})
    current = pages.get("current", {})
    restaurant_id = current.get("resId")
    if not restaurant_id:
        return None, None
    restaurant_page = pages.get("restaurant", {}).get(str(restaurant_id))
    return str(restaurant_id), restaurant_page


def extract_restaurant_details(url, city_slug, fallback_name="", existing_defaults=None):
    existing_defaults = existing_defaults or {}
    res_city_slug = extract_city_slug_from_url(url, city_slug)
    city_url = f"{BASE_URL}/{res_city_slug}/restaurants"
    worker_session = create_fresh_session(referer=city_url)

    response = request_with_retry("GET", url, target_session=worker_session, headers={"Referer": city_url})
    response.raise_for_status()

    state = parse_preloaded_state(response.text)
    if not state:
        raise ValueError("PRELOADED_STATE was not found in restaurant HTML.")

    restaurant_id, restaurant_page = get_current_restaurant(state)
    if not restaurant_id or not restaurant_page:
        raise ValueError("Could not identify current restaurant in page state.")

    sections = restaurant_page.get("sections") or {}
    basic = sections.get("SECTION_BASIC_INFO") or {}
    contact = sections.get("SECTION_RES_CONTACT") or {}
    header_section = sections.get("SECTION_RES_HEADER_DETAILS") or {}

    name = (
        find_value(basic, ["name", "restaurant_name", "restaurantName"])
        or existing_defaults.get("name")
        or fallback_name
        or urlparse(url).path.split("/")[-2].replace("-", " ").title()
    )

    raw_locality = contact.get("locality")
    if raw_locality is None:
        raw_locality = find_value(contact, ["locality", "locality_name", "localityName"])
    loc_addr = clean_text(raw_locality.get("address") or "") if isinstance(raw_locality, dict) else ""

    raw_address = contact.get("address")
    if not (isinstance(raw_address, str) and raw_address.strip()):
        raw_address = find_value(contact, ["address_string", "addressString", "locality_verbose"])

    address = clean_text(raw_address or loc_addr or existing_defaults.get("address") or "")

    lat = parse_number(
        contact.get("latitude") if contact.get("latitude") is not None else find_value(contact, ["latitude", "lat"])
    )
    if lat is None:
        lat = existing_defaults.get("lat")
    lng = parse_number(
        contact.get("longitude")
        if contact.get("longitude") is not None
        else find_value(contact, ["longitude", "lng", "lon"])
    )
    if lng is None:
        lng = existing_defaults.get("long")

    phone_details = contact.get("phoneDetails") if isinstance(contact.get("phoneDetails"), dict) else {}
    phone_str = phone_details.get("phoneStr")
    is_phone_available = contact.get("is_phone_available", 1)

    if is_phone_available and isinstance(phone_str, str) and phone_str.strip():
        phone = phone_str.strip()
    else:
        fallback_phone = find_value(contact, ["phone", "phone_number", "phoneNumber", "mobile_number"])
        phone = fallback_phone if fallback_phone else existing_defaults.get("mobile_number", "")

    raw_cuisines = find_value(basic, ["cuisine_string", "cuisineString", "cuisines", "cuisine"])
    cuisines_str = (
        ", ".join(parse_string_list(raw_cuisines))
        if isinstance(raw_cuisines, list)
        else clean_text(raw_cuisines or existing_defaults.get("cuisines") or "")
    )

    rating_new = (
        find_value(basic, ["rating_new", "ratingNew"])
        or find_value(header_section, ["rating_new", "ratingNew"])
        or {}
    )
    ratings_map = rating_new.get("ratings", {}) if isinstance(rating_new, dict) else {}
    dining_block = ratings_map.get("DINING", {}) if isinstance(ratings_map, dict) else {}
    delivery_block = ratings_map.get("DELIVERY", {}) if isinstance(ratings_map, dict) else {}

    rating_obj = basic.get("rating") if isinstance(basic.get("rating"), dict) else {}

    dining_rating = parse_number(
        dining_block.get("rating")
        or dining_block.get("ratingV2")
        or rating_obj.get("aggregate_rating")
        or find_value(basic, ["aggregate_rating", "aggregateRating", "ratingValue"])
    )
    if dining_rating is None:
        dining_rating = existing_defaults.get("dining_rating")

    dining_rating_count = parse_int(dining_block.get("reviewCount"))
    if dining_rating_count is None:
        dining_rating_count = parse_int(rating_obj.get("votes"))
    if dining_rating_count is None:
        dining_rating_count = existing_defaults.get("dining_rating_count")

    delivery_rating = parse_number(
        delivery_block.get("rating")
        or delivery_block.get("ratingV2")
        or find_value(basic, ["delivery_rating", "deliveryRating"])
    )
    if delivery_rating is None:
        delivery_rating = existing_defaults.get("delivery_rating")

    delivery_rating_count = parse_int(delivery_block.get("reviewCount"))
    if delivery_rating_count is None:
        delivery_rating_count = existing_defaults.get("delivery_rating_count")

    rating_subtitle = clean_text(
        dining_block.get("sideSubTitle")
        or delivery_block.get("sideSubTitle")
        or rating_obj.get("rating_subtitle")
        or find_value(basic, ["rating_subtitle", "ratingSubtitle"])
        or existing_defaults.get("rating_subtitle")
        or ""
    )

    cfo_obj = basic.get("cfo") if isinstance(basic.get("cfo"), dict) else {}
    cost_for_one = clean_text(cfo_obj.get("text") or existing_defaults.get("cost_for_one") or "")

    image_url = (
        normalize_zomato_link(
            find_value(basic, ["featured_image", "featuredImage", "res_thumb", "imageUrl", "thumb"])
            or find_value(header_section, ["featured_image", "imageUrl", "url"])
        )
        or existing_defaults.get("image_url")
        or ""
    )

    return {
        "zomato_id": str(restaurant_id),
        "url": url,
        "name": clean_text(name),
        "lat": lat,
        "long": lng,
        "address": clean_text(address),
        "mobile_number": clean_text(phone),
        "cuisines": cuisines_str,
        "dining_rating": dining_rating,
        "delivery_rating": delivery_rating,
        "dining_rating_count": dining_rating_count,
        "delivery_rating_count": delivery_rating_count,
        "cost_for_one": cost_for_one,
        "distance": existing_defaults.get("distance", ""),
        "rating_subtitle": rating_subtitle,
        "image_url": image_url,
    }
