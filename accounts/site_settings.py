"""تنظیمات قابل‌تغییر سایت (کارمزد تبدیل، حداقل و …)."""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction

# مقادیر پیش‌فرض — تا قبل از اولین ذخیره در دیتابیس
DEFAULT_CONVERT_FEE_PERCENT = Decimal("3.00")
DEFAULT_CONVERT_MIN_RIAL = 2_000_000


def get_site_settings():
    from .models import SiteSettings

    with transaction.atomic():
        obj, _ = SiteSettings.objects.select_for_update().get_or_create(
            pk=1,
            defaults={
                "convert_fee_percent": DEFAULT_CONVERT_FEE_PERCENT,
                "convert_min_rial": DEFAULT_CONVERT_MIN_RIAL,
            },
        )
    return obj
