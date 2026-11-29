"""ارسال اعلان ایمیل مربوط به واریز کیف پول."""
from __future__ import annotations

import logging
import mimetypes
import os

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from .jalali import format_jalali_datetime, format_toman

logger = logging.getLogger(__name__)


def send_deposit_submitted_notification(deposit) -> bool:
    """
    بعد از ارسال رسید توسط کاربر، جزئیات را برای ایمیل ادمین می‌فرستد.
    در صورت خطا فقط لاگ می‌کند تا ثبت واریز متوقف نشود.
    """
    recipient = (getattr(settings, "ORDER_NOTIFICATION_EMAIL", "") or "").strip()
    if not recipient:
        logger.warning(
            "ORDER_NOTIFICATION_EMAIL تنظیم نشده؛ ایمیل واریز %s ارسال نشد.",
            deposit.ref_code,
        )
        return False

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None) or settings.EMAIL_HOST_USER
    if not from_email:
        logger.warning(
            "DEFAULT_FROM_EMAIL تنظیم نشده؛ ایمیل واریز %s ارسال نشد.",
            deposit.ref_code,
        )
        return False

    user = deposit.user
    full_name = (f"{user.first_name or ''} {user.last_name or ''}").strip() or "—"
    mobile = getattr(user, "mobile", "") or "—"

    context = {
        "deposit": deposit,
        "user": user,
        "full_name": full_name,
        "mobile": mobile,
        "amount_display": format_toman(deposit.amount),
        "paid_at_display": format_jalali_datetime(deposit.paid_at),
        "submitted_at_display": format_jalali_datetime(deposit.submitted_at),
        "ref_code": deposit.ref_code,
        "bank_tracking": deposit.bank_tracking or "—",
        "user_note": deposit.user_note or "—",
        "card_number": deposit.card_number,
        "status_display": deposit.get_status_display(),
    }

    subject = f"[زرین گالری] درخواست واریز جدید — کد {deposit.ref_code}"

    text_body = render_to_string("accounts/emails/deposit_submitted.txt", context)
    html_body = render_to_string("accounts/emails/deposit_submitted.html", context)

    try:
        message = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=from_email,
            to=[recipient],
        )
        message.attach_alternative(html_body, "text/html")

        if deposit.receipt_image:
            try:
                deposit.receipt_image.open("rb")
                file_name = os.path.basename(deposit.receipt_image.name)
                content = deposit.receipt_image.read()
                mime, _ = mimetypes.guess_type(file_name)
                message.attach(file_name, content, mime or "application/octet-stream")
            except Exception:
                logger.exception(
                    "نتوانستیم عکس رسید واریز %s را به ایمیل ضمیمه کنیم.",
                    deposit.ref_code,
                )
            finally:
                try:
                    deposit.receipt_image.close()
                except Exception:
                    pass

        message.send(fail_silently=False)
        logger.info(
            "ایمیل واریز %s (مبلغ %s) به %s ارسال شد.",
            deposit.ref_code,
            deposit.amount,
            recipient,
        )
        return True
    except Exception:
        logger.exception("خطا در ارسال ایمیل واریز %s", deposit.ref_code)
        return False
