from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from scraper_app.services import build_dashboard_payload


class DashboardStatsView(APIView):
    def get(self, request):
        payload = build_dashboard_payload(
            scrap_uuid=request.query_params.get("job_id", ""),
            search=request.query_params.get("search", ""),
            user=request.user,
        )
        return Response(payload, status=status.HTTP_200_OK)
