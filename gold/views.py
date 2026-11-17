from datetime import timedelta

from django.core.cache import cache
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_GET

ERROR_MESSAGE = "سامانه قیمت طلا دچار مشکل شده است."

# کمی بیشتر از TTL ردیس (۴۵ث) تا لرزش زمانی پوشش داده شود
MAX_CACHE_AGE = timedelta(seconds=90)


def _is_fresh(data: dict) -> bool:
    """قیمت فقط اگر updated_at جدید باشد معتبر است."""
    if not isinstance(data, dict):
        return False

    raw = data.get("updated_at") or data.get("created_at")
    if not raw:
        return False

    dt = parse_datetime(str(raw))
    if dt is None:
        return False

    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.utc)

    return timezone.now() - dt <= MAX_CACHE_AGE


def _error_response():
    response = JsonResponse({"detail": ERROR_MESSAGE}, status=503)
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response


@require_GET
def latest_gold_price(request):
    """
    فقط از Redis می‌خواند و سن داده را چک می‌کند.
    کلید قدیمی (بدون TTL یا بعد از خاموشی Celery) هم رد می‌شود.
    """
    data = cache.get("latest_gold_price")

    if data is None or not _is_fresh(data):
        if data is not None:
            cache.delete("latest_gold_price")
        return _error_response()

    response = JsonResponse(data)
    response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response["Pragma"] = "no-cache"
    return response
