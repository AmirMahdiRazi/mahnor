"""
ارسال ایمیل اعلان خطا به ادمین — مختصر و قابل‌خواندن.
جزئیات کامل (traceback) فقط در فایل لاگ می‌ماند.
"""
from __future__ import annotations

import logging
from datetime import datetime

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

logger = logging.getLogger("site.errors")


def _recipient() -> str:
    return (getattr(settings, "ORDER_NOTIFICATION_EMAIL", "") or "").strip()


def _from_email() -> str:
    return (
        getattr(settings, "DEFAULT_FROM_EMAIL", None)
        or getattr(settings, "EMAIL_HOST_USER", None)
        or ""
    )


def send_error_notification(
    *,
    error_type: str,
    error_message: str,
    method: str,
    path: str,
    user_label: str,
    ip: str,
    user_agent: str = "",
) -> bool:
    """
    ایمیل کوتاه برای ادمین وقتی خطای غیرمنتظره رخ دهد.

    Returns:
        True اگر ارسال موفق بود، وگرنه False.
    """
    to_addr = _recipient()
    from_addr = _from_email()
    if not to_addr or not from_addr:
        logger.warning(
            "ایمیل خطا ارسال نشد: ORDER_NOTIFICATION_EMAIL یا DEFAULT_FROM_EMAIL خالی است."
        )
        return False

    # علت مختصر برای موضوع و بدنه
    short_cause = (error_message or "").strip().replace("\n", " ")
    if len(short_cause) > 120:
        short_cause = short_cause[:117] + "..."

    when = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M:%S")

    subject = f"[ماه نور] خطای سایت — {error_type}: {short_cause or 'بدون پیام'}"

    body = (
        "یک خطای غیرمنتظره در سایت رخ داد.\n\n"
        f"زمان: {when}\n"
        f"نوع خطا: {error_type}\n"
        f"علت (مختصر): {short_cause or '—'}\n\n"
        f"مسیر: {method} {path}\n"
        f"کاربر: {user_label}\n"
        f"IP: {ip}\n"
        f"مرورگر: {(user_agent or '—')[:200]}\n\n"
        "جزئیات کامل (traceback) در فایل logs/errors.log روی سرور ثبت شده است.\n"
    )

    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=from_addr,
            recipient_list=[to_addr],
            fail_silently=False,
        )
        logger.info("ایمیل اعلان خطا به %s ارسال شد: %s", to_addr, error_type)
        return True
    except Exception:
        # هرگز نباید ارسال ایمیل، خودِ خطای اصلی را بپوشاند
        logger.exception("شکست در ارسال ایمیل اعلان خطا")
        return False
