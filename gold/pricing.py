"""
منبع زنده قیمت طلا: فقط Redis.
دیتابیس فقط آرشیو است و اینجا خوانده نمی‌شود.

واحد پول در کل پروژه: ریال.
منبع خارجی (gheymat.live) قیمت را به تومان می‌دهد؛
هنگام نوشتن در Redis به ریال تبدیل می‌شود (×۱۰).
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.core.cache import cache
from django.utils import timezone
from django.utils.dateparse import parse_datetime

CACHE_KEY = "latest_gold_price"
MAX_AGE = timedelta(seconds=90)

# ضریب تبدیل تومان → ریال (منبع اسکرپر تومان است)
TOMAN_TO_RIAL = 10


def get_live_gold_payload() -> dict[str, Any] | None:
    """
    payload معتبر از Redis یا None.
    شرط‌ها: وجود کلید، is_valid=True، updated_at تازه.
    اعداد داخل payload بر حسب ریال هستند.
    """
    data = cache.get(CACHE_KEY)
    if not isinstance(data, dict):
        return None

    if data.get("is_valid") is False:
        return None

    # رکوردهای قدیمی بدون is_valid را هم فقط با سن می‌سنجیم
    if not _is_fresh(data):
        return None

    gold = data.get("gold_18") or {}
    value = gold.get("value") if isinstance(gold, dict) else None
    try:
        if value is None or int(value) <= 0:
            return None
    except (TypeError, ValueError):
        return None

    return data


def get_live_gold_18_per_gram() -> int | None:
    """قیمت هر گرم طلای ۱۸ از Redis بر حسب ریال؛ اگر نامعتبر باشد None."""
    data = get_live_gold_payload()
    if data is None:
        return None
    try:
        return int(data["gold_18"]["value"])
    except (KeyError, TypeError, ValueError):
        return None


def _is_fresh(data: dict) -> bool:
    raw = data.get("updated_at") or data.get("created_at")
    if not raw:
        return False
    dt = parse_datetime(str(raw))
    if dt is None:
        return False
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.utc)
    return timezone.now() - dt <= MAX_AGE
