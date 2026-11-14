import time

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.core.cache import cache

from .tasks import fetch_gold_prices


@require_GET
def latest_gold_price(request):
    try:
        data = cache.get("latest_gold_price")

        if data is None:
            lock = cache.lock(
                "gold_price_fetch_lock",
                timeout=30,
                blocking_timeout=10,
            )

            with lock:
                data = cache.get("latest_gold_price")

                if data is None:
                    fetch_gold_prices()
                    data = cache.get("latest_gold_price")

            if data is None:
                raise RuntimeError("Cache was not populated")

        return JsonResponse(data)

    except Exception:
        return JsonResponse(
            {
                "detail": "سرویس دریافت قیمت موقتاً از دسترس خارج شده است."
            },
            status=503
        )