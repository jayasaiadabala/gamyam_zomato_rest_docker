from rest_framework import serializers


class LocationSearchQuerySerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, default="")
    lat = serializers.FloatField(required=False, default=17.402)
    lon = serializers.FloatField(required=False, default=78.473)


class LocationResolveInputSerializer(serializers.Serializer):
    title = serializers.CharField(required=False, allow_blank=True, default="")
    subtitle = serializers.CharField(required=False, allow_blank=True, default="")
    city_name = serializers.CharField(required=False, allow_blank=True, default="")
    city_slug = serializers.CharField(required=False, allow_blank=True, default="")
    url = serializers.CharField(required=False, allow_blank=True, default="")
    entity_type = serializers.CharField(required=False, allow_blank=True, default="")
    entity_id = serializers.CharField(required=False, allow_blank=True, default="0")
    city_id = serializers.CharField(required=False, allow_blank=True, default="")
    place_id = serializers.CharField(required=False, allow_blank=True, default="0")
    place_type = serializers.CharField(required=False, allow_blank=True, default="")
    place_name = serializers.CharField(required=False, allow_blank=True, default="")
    cell_id = serializers.CharField(required=False, allow_blank=True, default="0")
    delivery_subzone_id = serializers.CharField(required=False, allow_blank=True, default="0")
    fetch_from_google = serializers.BooleanField(required=False, default=False)
    lat = serializers.FloatField(required=False, allow_null=True, default=None)
    lng = serializers.FloatField(required=False, allow_null=True, default=None)
    resolved = serializers.BooleanField(required=False, default=False)
