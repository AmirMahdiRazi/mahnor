"""تنظیمات قابل‌تغییر سایت (کارمزد تبدیل، حداقل و …)."""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction

# مقادیر پیش‌فرض — تا قبل از اولین ذخیره در دیتابیس
DEFAULT_CONVERT_FEE_PERCENT = Decimal("3.00")
DEFAULT_CONVERT_MIN_RIAL = 2_000_000
DEFAULT_GOLD_TO_CASH_FEE_PERCENT = Decimal("5.00")
DEFAULT_GOLD_TO_CASH_MIN_RIAL = 2_000_000


def get_site_settings():
    from .models import SiteSettings

    with transaction.atomic():
        obj, created = SiteSettings.objects.select_for_update().get_or_create(
            pk=1,
            defaults={
                "convert_fee_percent": DEFAULT_CONVERT_FEE_PERCENT,
                "convert_min_rial": DEFAULT_CONVERT_MIN_RIAL,
                "gold_to_cash_fee_percent": DEFAULT_GOLD_TO_CASH_FEE_PERCENT,
                "gold_to_cash_min_rial": DEFAULT_GOLD_TO_CASH_MIN_RIAL,
            },
        )
        # ردیف قدیمی بدون فیلدهای جدید — اطمینان از مقدار
        if not created:
            update_fields = []
            if obj.gold_to_cash_fee_percent is None:
                obj.gold_to_cash_fee_percent = DEFAULT_GOLD_TO_CASH_FEE_PERCENT
                update_fields.append("gold_to_cash_fee_percent")
            if not obj.gold_to_cash_min_rial:
                obj.gold_to_cash_min_rial = DEFAULT_GOLD_TO_CASH_MIN_RIAL
                update_fields.append("gold_to_cash_min_rial")
            if update_fields:
                obj.save(update_fields=update_fields)
    return obj
