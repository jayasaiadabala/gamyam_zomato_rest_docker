from django.http import StreamingHttpResponse
from rest_framework.views import APIView

from scraper_app.services.export_service import build_export_rows, get_export_queryset


class ExportRestaurantsCsvView(APIView):
    def get(self, request):
        queryset, filename_suffix = get_export_queryset(
            request.query_params.get("job_id", ""),
            user=request.user,
        )

        response = StreamingHttpResponse(build_export_rows(queryset), content_type="text/csv")
        response["Content-Disposition"] = f'attachment; filename="zomato_restaurants_{filename_suffix}.csv"'
        return response
