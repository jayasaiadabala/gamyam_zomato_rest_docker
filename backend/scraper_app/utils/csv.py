import csv

from scraper_app.utils.datetime import format_datetime


CSV_COLUMNS = [
    "restaurant_uuid",
    "scrape_uuid",
    "zomato_id",
    "url",
    "name",
    "lat",
    "long",
    "address",
    "mobile_number",
    "cuisines",
    "dining_rating",
    "delivery_rating",
    "dining_rating_count",
    "delivery_rating_count",
    "cost_for_one",
    "distance",
    "rating_subtitle",
    "image_url",
    "reviews_collected",
    "scrape_time",
]


class EchoBuffer:
    """Let csv.writer write directly into a streaming response."""

    def write(self, value):
        return value


def build_restaurant_csv_rows(queryset):
    writer = csv.writer(EchoBuffer())
    yield writer.writerow(CSV_COLUMNS)

    for restaurant in queryset.iterator(chunk_size=500):
        yield writer.writerow(
            [
                str(restaurant.restaurant_uuid),
                str(restaurant.scrape_id),
                restaurant.zomato_id,
                restaurant.url,
                restaurant.name,
                restaurant.lat if restaurant.lat is not None else "",
                restaurant.long if restaurant.long is not None else "",
                restaurant.address,
                restaurant.mobile_number,
                restaurant.cuisines,
                restaurant.dining_rating if restaurant.dining_rating is not None else "",
                restaurant.delivery_rating if restaurant.delivery_rating is not None else "",
                restaurant.dining_rating_count if restaurant.dining_rating_count is not None else "",
                restaurant.delivery_rating_count if restaurant.delivery_rating_count is not None else "",
                restaurant.cost_for_one,
                restaurant.distance,
                restaurant.rating_subtitle,
                restaurant.image_url,
                restaurant.reviews_collected,
                format_datetime(restaurant.scrape_time),
            ]
        )
