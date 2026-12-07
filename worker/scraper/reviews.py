import hashlib
import json
import re
import time

import config
from .client import (
    create_fresh_session,
    normalize_zomato_link,
    parse_preloaded_state,
    refresh_csrf_header,
    request_with_retry,
)
from .details import get_current_restaurant
from .text_utils import BASE_URL, clean_text, extract_city_slug_from_url, parse_number

REVIEWS_API_URL = f"{BASE_URL}/webroutes/reviews/loadMore"
FAST_REVIEW_DELAY = 0.45
DEEP_REVIEW_DELAY = 0.6

REVIEW_PASS_COMBINATIONS = [
    ("dd", "reviews-dining"),
    ("rd", "reviews-dining"),
    ("rh", "reviews-dining"),
    ("rl", "reviews-dining"),
    ("dd", "reviews-popular"),
    ("dd", "reviews-delivery"),
    ("rd", "reviews-delivery"),
]


def get_review_rating(review, rating_entities):
    rating_ref = review.get("rating")
    if isinstance(rating_ref, dict):
        for entity in rating_ref.get("entities", []):
            if entity.get("entity_type") != "RATING":
                continue
            for rating_id in entity.get("entity_ids", []):
                rating_data = rating_entities.get(str(rating_id), {})
                if isinstance(rating_data, dict) and rating_data.get("rating") is not None:
                    val = parse_number(rating_data.get("rating"))
                    if val is not None:
                        return val
    return parse_number(review.get("ratingV2"))


def normalize_review(review, rating_entities):
    review_id = review.get("reviewId") or review.get("review_id")
    if review_id is None:
        return None
    return {
        "review_id": str(review_id),
        "name": clean_text(review.get("userName") or review.get("reviewerName") or review.get("user_name") or ""),
        "reviewer_id": str(review.get("reviewUserId") or ""),
        "reviewer_profile": normalize_zomato_link(review.get("userProfileUrl") or ""),
        "rating": get_review_rating(review, rating_entities),
        "review_text": clean_text(review.get("reviewText") or review.get("review_text") or ""),
        "review_time_stamp": clean_text(str(review.get("timestamp") or "")),
        "review_url": normalize_zomato_link(review.get("reviewUrl") or ""),
    }


def extract_reviews_from_section(section, entities):
    if not isinstance(section, dict) or section.get("status") != "success":
        return [], {}

    review_ids = []
    for entity in section.get("entities", []):
        if entity.get("entity_type") == "REVIEWS":
            review_ids.extend(entity.get("entity_ids", []))

    review_entities = entities.get("REVIEWS", {})
    rating_entities = entities.get("RATING", {})
    reviews = []
    for review_id in review_ids:
        raw_review = review_entities.get(str(review_id))
        if isinstance(raw_review, dict):
            normalized = normalize_review(raw_review, rating_entities)
            if normalized:
                reviews.append(normalized)

    metadata = {
        "current_page": section.get("currentPage"),
        "number_of_pages": section.get("numberOfPages"),
        "current_filter": section.get("currentFilter"),
        "current_sort": section.get("currentSort"),
    }
    return reviews, metadata


def extract_initial_reviews(state):
    restaurant_id, restaurant_page = get_current_restaurant(state)
    if not restaurant_id or not restaurant_page:
        raise ValueError("Restaurant information missing from initial review HTML.")
    section = restaurant_page.get("sections", {}).get("SECTION_REVIEWS", {})
    reviews, metadata = extract_reviews_from_section(section, state.get("entities", {}))
    metadata["current_page"] = metadata.get("current_page") or 1
    metadata["current_filter"] = metadata.get("current_filter") or "reviews-dining"
    metadata["current_sort"] = metadata.get("current_sort") or "dd"
    return reviews, metadata


def extract_review_page(data):
    if not isinstance(data, dict):
        return [], {}
    page_data = data.get("page_data", {})
    sections = page_data.get("sections", {}) if isinstance(page_data, dict) else {}
    if not sections:
        sections = data.get("sections", {})
    return extract_reviews_from_section(sections.get("SECTION_REVIEWS", {}), data.get("entities", {}))


def get_reviews_page_url(info_url):
    return re.sub(r"/info/?$", "/reviews", info_url.rstrip("/"))


def fetch_review_html_page(reviews_url, target_session, page_number=1, sort_value="dd", filter_value="reviews-dining"):
    query_params = {}
    if page_number > 1:
        query_params["page"] = page_number
    if sort_value:
        query_params["sort"] = sort_value
    if filter_value:
        query_params["filter"] = filter_value

    response = request_with_retry(
        "GET",
        reviews_url,
        target_session=target_session,
        params=query_params or None,
        headers={"Referer": reviews_url, "Accept": "text/html,application/xhtml+xml"},
    )
    if response.status_code != 200:
        return None, None, {}

    state = parse_preloaded_state(response.text)
    if not state:
        return None, None, {}

    restaurant_id, _ = get_current_restaurant(state)
    reviews, metadata = extract_initial_reviews(state)
    return restaurant_id, reviews, metadata


def rotate_review_session(reviews_url, city_url, sort_value="dd", filter_value="reviews-dining"):
    cookie_str = config.ZOMATO_COOKIE
    new_sess = create_fresh_session(referer=reviews_url, use_env_cookie=bool(cookie_str))
    try:
        resp = new_sess.get(
            reviews_url,
            params={"sort": sort_value, "filter": filter_value},
            headers={"Accept": "text/html,application/xhtml+xml", "Referer": city_url, "Cache-Control": "no-cache"},
            timeout=45,
        )
        if resp.status_code == 200:
            refresh_csrf_header(new_sess)
    except Exception:
        pass
    return new_sess


def fetch_review_page_with_bypass(params, reviews_url, city_url, review_session):
    page_number = int(params["page"])
    sort_value = params["sort"]
    filter_value = params["filter"]

    request_headers = {
        "Accept": "*/*",
        "Referer": reviews_url,
        "X-Requested-With": "XMLHttpRequest",
    }

    response = request_with_retry("GET", REVIEWS_API_URL, target_session=review_session, params=params, headers=request_headers)
    if response.status_code == 200:
        try:
            data = response.json()
            page_reviews, page_metadata = extract_review_page(data)
            if page_reviews:
                return page_reviews, page_metadata, review_session, False
        except ValueError:
            pass

    if response.status_code == 401:
        _, html_reviews, html_meta = fetch_review_html_page(reviews_url, review_session, page_number, sort_value, filter_value)
        if html_reviews:
            return html_reviews, html_meta, review_session, False

        review_session = rotate_review_session(reviews_url, city_url, sort_value, filter_value)
        time.sleep(0.4)

        _, html_reviews, html_meta = fetch_review_html_page(reviews_url, review_session, page_number, sort_value, filter_value)
        if html_reviews:
            return html_reviews, html_meta, review_session, False

        retry_resp = request_with_retry("GET", REVIEWS_API_URL, target_session=review_session, params=params, headers=request_headers)
        if retry_resp.status_code == 200:
            try:
                data = retry_resp.json()
                page_reviews, page_metadata = extract_review_page(data)
                if page_reviews:
                    return page_reviews, page_metadata, review_session, False
            except ValueError:
                pass

        return [], {}, review_session, True

    return [], {}, review_session, False


def scrape_reviews_paginated(info_url, city_slug, fallback_res_id, on_batch_saved):
    res_city_slug = extract_city_slug_from_url(info_url, city_slug)
    city_url = f"{BASE_URL}/{res_city_slug}/restaurants"
    reviews_url = get_reviews_page_url(info_url)
    review_session = create_fresh_session(referer=info_url)

    response = request_with_retry(
        "GET",
        reviews_url,
        target_session=review_session,
        headers={"Referer": info_url, "Accept": "text/html,application/xhtml+xml"},
    )
    response.raise_for_status()

    state = parse_preloaded_state(response.text)
    if not state:
        raise ValueError("Could not parse PRELOADED_STATE from reviews HTML.")

    actual_id, _ = get_current_restaurant(state)
    restaurant_id = str(actual_id or fallback_res_id)
    initial_reviews, metadata = extract_initial_reviews(state)

    total_pages = int(metadata.get("number_of_pages") or 1)
    seen_review_ids = {r["review_id"] for r in initial_reviews}

    on_batch_saved(initial_reviews)

    if total_pages <= 1:
        return len(seen_review_ids)

    default_sort = metadata.get("current_sort") or "dd"
    default_filter = metadata.get("current_filter") or "reviews-dining"
    seen_page_fingerprints = set()

    if initial_reviews:
        init_fp = hashlib.sha256(json.dumps(sorted(seen_review_ids)).encode("utf-8")).hexdigest()
        seen_page_fingerprints.add(init_fp)

    passes = [(default_sort, default_filter)]
    for combo in REVIEW_PASS_COMBINATIONS:
        if combo not in passes:
            passes.append(combo)

    pending_batch = []
    unsaved_pages = 0

    for pass_index, (sort_value, filter_value) in enumerate(passes):
        if pass_index > 0:
            review_session = rotate_review_session(reviews_url, city_url, sort_value, filter_value)

        consecutive_no_new = 0

        for page_number in range(2 if pass_index == 0 else 1, total_pages + 1):
            params = {
                "sort": sort_value,
                "filter": filter_value,
                "res_id": restaurant_id,
                "page": page_number,
            }

            page_reviews, _, review_session, hit_hard_401 = fetch_review_page_with_bypass(
                params, reviews_url, city_url, review_session
            )

            if hit_hard_401 or not page_reviews:
                break

            fingerprint = hashlib.sha256(
                json.dumps(sorted(str(r["review_id"]) for r in page_reviews)).encode("utf-8")
            ).hexdigest()

            if fingerprint in seen_page_fingerprints:
                break
            seen_page_fingerprints.add(fingerprint)

            new_count = 0
            for rev in page_reviews:
                rid = str(rev["review_id"])
                if rid not in seen_review_ids:
                    seen_review_ids.add(rid)
                    pending_batch.append(rev)
                    new_count += 1

            unsaved_pages += 1
            if unsaved_pages >= 5 and pending_batch:
                on_batch_saved(pending_batch)
                pending_batch = []
                unsaved_pages = 0

            if new_count == 0:
                consecutive_no_new += 1
                if consecutive_no_new >= 3:
                    break
            else:
                consecutive_no_new = 0

            time.sleep(FAST_REVIEW_DELAY if page_number <= 5 else DEEP_REVIEW_DELAY)

        if pending_batch:
            on_batch_saved(pending_batch)
            pending_batch = []
            unsaved_pages = 0

    return len(seen_review_ids)
