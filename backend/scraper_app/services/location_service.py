from scraper_app.scraper.location import resolve_zomato_location_url, search_zomato_locations


def search_locations(query, lat, lon):
    return search_zomato_locations(query, lat=lat, lon=lon)


def resolve_location(location_data):
    return resolve_zomato_location_url(location_data)
