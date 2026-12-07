from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from scraper_app.serializers import (
    ScrapeJobSummarySerializer,
    StartScrapeSerializer,
    TerminateJobSerializer,
)
from scraper_app.services import create_and_start_scrape_job, terminate_job
from scraper_app.services.location_service import resolve_location


class StartScrapeJobView(APIView):
    def post(self, request):
        serializer = StartScrapeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = dict(serializer.validated_data)

        if not payload.get("resolved") or not payload.get("city_id"):
            payload = resolve_location(payload)

        try:
            job, active_job = create_and_start_scrape_job(payload, user=request.user)
        except ValueError as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if active_job:
            return Response(
                {
                    "started": False,
                    "conflict": True,
                    "message": f"Scrape '{active_job.location}' ({active_job.scrap_uuid}) is currently active.",
                    "active_job": ScrapeJobSummarySerializer(active_job).data,
                },
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "started": True,
                "job": ScrapeJobSummarySerializer(job).data,
            },
            status=status.HTTP_201_CREATED,
        )


class TerminateJobView(APIView):
    def post(self, request):
        serializer = TerminateJobSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = terminate_job(
            scrap_uuid=serializer.validated_data["target_uuid"],
            user=request.user,
        )
        if "error" in result:
            return Response({"error": result["error"]}, status=result["http_status"])
        return Response(result["data"], status=result["http_status"])
