import logging

import requests
from bs4 import BeautifulSoup
from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

from .models import GoldPrice
from .pricing import CACHE_KEY, TOMAN_TO_RIAL

logger = logging.getLogger(__name__)

GOLD_CACHE_TTL = 45


def update_gold_cache(record):
    """ساخت payload زنده در Redis از روی رکورد آرشیو معتبر (اعداد به ریال)."""
    start = timezone.localtime().replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    baseline = (
        GoldPrice.objects.filter(is_valid=True, created_at__lt=start)
        .order_by("-created_at", "-pk")
        .first()
    )

    if baseline is None:
        baseline = (
            GoldPrice.objects.filter(is_valid=True, created_at__gte=start)
            .exclude(pk=record.pk)
            .order_by("created_at", "pk")
            .first()
        )

    def calculate_change(current, previous):
        if previous in (None, 0):
            return None
        return round((current - previous) * 100 / previous, 3)

    def pack(field):
        current = getattr(record, field)
        earlier = getattr(baseline, field) if baseline else None
        return {
            "value": current,
            "change": calculate_change(current, earlier),
        }

    data = {
        "gold_18": pack("gold_18"),
        "coin_emami": pack("coin_emami"),
        "coin_azadi": pack("coin_azadi"),
        "updated_at": record.created_at.isoformat(),
        "is_valid": bool(record.is_valid),
        "unit": "rial",
    }

    if record.is_valid:
        cache.set(CACHE_KEY, data, timeout=GOLD_CACHE_TTL)
    else:
        cache.delete(CACHE_KEY)


def mark_gold_unavailable():
    """
    قطع سامانه: Redis پاک + رکورد آرشیو نامعتبر (اختیاری برای گزارش).
    قیمت‌های مثبت نمی‌نویسیم تا PositiveBigInteger حفظ شود.
    """
    cache.delete(CACHE_KEY)
    # آرشیو: آخرین وضعیت نامعتبر بدون عدد جعلی — از آخرین معتبر کپی با is_valid=False
    last = GoldPrice.objects.filter(is_valid=True).order_by("-created_at").first()
    if last is not None:
        GoldPrice.objects.create(
            gold_18=last.gold_18,
            coin_emami=last.coin_emami,
            coin_azadi=last.coin_azadi,
            is_valid=False,
        )


@shared_task(
    autoretry_for=(
        requests.exceptions.Timeout,
        requests.exceptions.ConnectionError,
    ),
    retry_kwargs={"max_retries": 3},
    retry_backoff=10,
    retry_backoff_max=60,
    retry_jitter=True,
)
def fetch_gold_prices():
    try:
        url = "https://gheymat.live/gold/geram18/"

        products = {
            "gold_18": "/gold/geram18/",
            "coin_emami": "/coin/emami/",
            "coin_azadi": "/coin/bahar-azadi/",
        }

        response = requests.get(
            url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=20,
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        translation = str.maketrans(
            "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
            "01234567890123456789",
        )

        prices = {}

        for field, path in products.items():
            link = soup.find("a", href=path)
            if link is None:
                raise ValueError(f"Link not found: {path}")

            price_span = link.select_one(
                "span.inline-flex.items-baseline.gap-1 > span"
            )
            if price_span is None:
                raise ValueError(f"Price not found: {field}")

            price_text = price_span.get_text(strip=True)
            # منبع سایت به تومان است → تبدیل به ریال
            price_toman = int(
                price_text.translate(translation)
                .replace(",", "")
                .replace("٬", "")
            )
            prices[field] = price_toman * TOMAN_TO_RIAL

        record = GoldPrice.objects.create(is_valid=True, **prices)
        update_gold_cache(record)

        logger.info("Gold prices saved successfully (Rial): %s", prices)
        return "Gold prices saved successfully"

    except Exception:
        logger.exception("Gold price fetch failed; marking unavailable")
        try:
            mark_gold_unavailable()
        except Exception:
            logger.exception("Failed to mark gold unavailable")
            cache.delete(CACHE_KEY)
        raise
