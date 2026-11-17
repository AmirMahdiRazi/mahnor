from django.core.cache import cache
from django.http import JsonResponse
from django.views.decorators.http import require_GET

ERROR_MESSAGE = "سامانه قیمت طلا دچار مشکل شده است."


@require_GET
def latest_gold_price(request):
    """
    فقط از Redis می‌خواند.
    اگر کلید نبود (منقضی شده یا Celery کار نکرده) → خطا.
    اسکرپ / دیتابیس در این endpoint انجام نمی‌شود.
    """
    data = cache.get("latest_gold_price")

    if data is None:
        return JsonResponse({"detail": ERROR_MESSAGE}, status=503)

    return JsonResponse(data)
