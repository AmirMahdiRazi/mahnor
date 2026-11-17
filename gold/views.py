from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .pricing import get_live_gold_payload

ERROR_MESSAGE = "سامانه قیمت طلا دچار مشکل شده است."


def _error_response():
    response = JsonResponse({"detail": ERROR_MESSAGE}, status=503)
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response


@require_GET
def latest_gold_price(request):
    """فقط Redis زنده؛ DB به‌عنوان مرجع استفاده نمی‌شود."""
    data = get_live_gold_payload()
    if data is None:
        return _error_response()

    response = JsonResponse(data)
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response
