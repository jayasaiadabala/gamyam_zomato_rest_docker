from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from scraper_app.serializers import LocationResolveInputSerializer, LocationSearchQuerySerializer
from scraper_app.services.location_service import resolve_location, search_locations


class LocationSearchView(APIView):
    def get(self, request):
        serializer = LocationSearchQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        q = serializer.validated_data["q"].strip()
        if not q:
            return Response({"source": "empty", "locations": []}, status=status.HTTP_200_OK)

        payload = search_locations(
            q,
            lat=serializer.validated_data["lat"],
            lon=serializer.validated_data["lon"],
        )
        return Response(payload, status=status.HTTP_200_OK)


class LocationResolveView(APIView):
    def post(self, request):
        serializer = LocationResolveInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resolved = resolve_location(dict(serializer.validated_data))
        return Response({"location": resolved}, status=status.HTTP_200_OK)
