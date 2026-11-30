"""ارسال اعلان ایمیل مربوط به واریز و برداشت کیف پول (پس‌زمینه)."""
from __future__ import annotations

import logging
import mimetypes
import os

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from .async_mail import run_in_background
from .jalali import format_jalali_datetime, format_rial

logger = logging.getLogger(__name__)


def _admin_recipient():
    return (getattr(settings, "ORDER_NOTIFICATION_EMAIL", "") or "").strip()


def _from_email():
    return getattr(settings, "DEFAULT_FROM_EMAIL", None) or settings.EMAIL_HOST_USER


def _send_deposit_submitted_sync(deposit) -> bool:
    recipient = _admin_recipient()
    if not recipient:
        logger.warning("ORDER_NOTIFICATION_EMAIL تنظیم نشده؛ ایمیل واریز %s ارسال نشد.", deposit.ref_code)
        return False
    from_email = _from_email()
    if not from_email:
        logger.warning("DEFAULT_FROM_EMAIL تنظیم نشده؛ ایمیل واریز %s ارسال نشد.", deposit.ref_code)
        return False

    user = deposit.user
    full_name = (f"{user.first_name or ''} {user.last_name or ''}").strip() or "—"
    context = {
        "deposit": deposit,
        "user": user,
        "full_name": full_name,
        "mobile": getattr(user, "mobile", "") or "—",
        "amount_display": format_rial(deposit.amount),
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
        message = EmailMultiAlternatives(subject=subject, body=text_body, from_email=from_email, to=[recipient])
        message.attach_alternative(html_body, "text/html")
        if deposit.receipt_image:
            try:
                deposit.receipt_image.open("rb")
                file_name = os.path.basename(deposit.receipt_image.name)
                content = deposit.receipt_image.read()
                mime, _ = mimetypes.guess_type(file_name)
                message.attach(file_name, content, mime or "application/octet-stream")
            except Exception:
                logger.exception("نتوانستیم عکس رسید واریز %s را ضمیمه کنیم.", deposit.ref_code)
            finally:
                try:
                    deposit.receipt_image.close()
                except Exception:
                    pass
        message.send(fail_silently=False)
        return True
    except Exception:
        logger.exception("خطا در ارسال ایمیل واریز %s", deposit.ref_code)
        return False


def _send_deposit_by_id(deposit_id: int) -> None:
    from .models import WalletDeposit

    try:
        deposit = WalletDeposit.objects.select_related("user").get(pk=deposit_id)
    except WalletDeposit.DoesNotExist:
        return
    _send_deposit_submitted_sync(deposit)


def send_deposit_submitted_notification(deposit) -> bool:
    """API عمومی — ایمیل در thread پس‌زمینه."""
    run_in_background(_send_deposit_by_id, int(deposit.pk))
    return True


def _send_withdraw_submitted_sync(withdraw) -> bool:
    recipient = _admin_recipient()
    if not recipient:
        logger.warning("ORDER_NOTIFICATION_EMAIL تنظیم نشده؛ ایمیل برداشت %s ارسال نشد.", withdraw.ref_code)
        return False
    from_email = _from_email()
    if not from_email:
        logger.warning("DEFAULT_FROM_EMAIL تنظیم نشده؛ ایمیل برداشت %s ارسال نشد.", withdraw.ref_code)
        return False

    user = withdraw.user
    full_name = (f"{user.first_name or ''} {user.last_name or ''}").strip() or "—"
    context = {
        "withdraw": withdraw,
        "user": user,
        "full_name": full_name,
        "mobile": getattr(user, "mobile", "") or "—",
        "amount_display": format_rial(withdraw.amount),
        "ref_code": withdraw.ref_code,
        "card_number": withdraw.card_number,
        "user_note": withdraw.user_note or "—",
        "status_display": withdraw.get_status_display(),
        "created_display": format_jalali_datetime(withdraw.created_at),
    }
    subject = f"[زرین گالری] درخواست برداشت جدید — کد {withdraw.ref_code}"
    text_body = render_to_string("accounts/emails/withdraw_submitted.txt", context)
    html_body = render_to_string("accounts/emails/withdraw_submitted.html", context)
    try:
        message = EmailMultiAlternatives(subject=subject, body=text_body, from_email=from_email, to=[recipient])
        message.attach_alternative(html_body, "text/html")
        message.send(fail_silently=False)
        logger.info("ایمیل برداشت %s به %s ارسال شد.", withdraw.ref_code, recipient)
        return True
    except Exception:
        logger.exception("خطا در ارسال ایمیل برداشت %s", withdraw.ref_code)
        return False


def _send_withdraw_by_id(withdraw_id: int) -> None:
    from .models import WalletWithdraw

    try:
        withdraw = WalletWithdraw.objects.select_related("user").get(pk=withdraw_id)
    except WalletWithdraw.DoesNotExist:
        return
    _send_withdraw_submitted_sync(withdraw)


def send_withdraw_submitted_notification(withdraw) -> bool:
    """API عمومی — ایمیل در thread پس‌زمینه."""
    run_in_background(_send_withdraw_by_id, int(withdraw.pk))
    return True
