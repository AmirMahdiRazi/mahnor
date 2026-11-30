"""
ارسال اعلان ایمیل مربوط به سفارش‌ها.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from accounts.async_mail import run_in_background

logger = logging.getLogger(__name__)


def _format_toman(amount) -> str:
    try:
        return f"{int(amount):,}".replace(",", "٬") + " تومان"
    except (TypeError, ValueError):
        return str(amount)


def send_order_confirmed_notification(order) -> bool:
    """
    بعد از تأیید نهایی سفارش، جزئیات کامل را برای ایمیل ادمین می‌فرستد.
    """
    recipient = getattr(settings, "ORDER_NOTIFICATION_EMAIL", "") or ""
    recipient = recipient.strip()
    if not recipient:
        logger.warning(
            "ORDER_NOTIFICATION_EMAIL تنظیم نشده؛ ایمیل تأیید سفارش #%s ارسال نشد.",
            order.pk,
        )
        return False

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None) or settings.EMAIL_HOST_USER
    if not from_email:
        logger.warning(
            "DEFAULT_FROM_EMAIL / EMAIL_HOST_USER تنظیم نشده؛ ایمیل تأیید سفارش #%s ارسال نشد.",
            order.pk,
        )
        return False

    user = order.user
    full_name = (f"{user.first_name or ''} {user.last_name or ''}").strip() or "—"
    mobile = getattr(user, "mobile", "") or "—"

    items = list(order.items.all())
    created_local = timezone.localtime(order.created_at) if order.created_at else None

    context = {
        "order": order,
        "user": user,
        "full_name": full_name,
        "mobile": mobile,
        "items": items,
        "total_amount_display": _format_toman(order.total_amount),
        "total_weight": order.total_weight,
        "total_wage_display": _format_toman(order.total_wage),
        "total_gold_value_display": _format_toman(order.total_gold_value),
        "created_at_display": created_local.strftime("%Y-%m-%d %H:%M") if created_local else "—",
        "status_display": order.get_status_display(),
    }

    subject = (
        f"[ماه نور] سفارش تأیید شد — کد پیگیری {order.tracking_code or order.pk}"
    )

    text_body = render_to_string("order/emails/order_confirmed.txt", context)
    html_body = render_to_string("order/emails/order_confirmed.html", context)

    try:
        message = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=from_email,
            to=[recipient],
        )
        message.attach_alternative(html_body, "text/html")
        message.send(fail_silently=False)
        logger.info(
            "ایمیل تأیید سفارش #%s (کد پیگیری %s) به %s ارسال شد.",
            order.pk,
            order.tracking_code,
            recipient,
        )
        return True
    except Exception:
        logger.exception(
            "خطا در ارسال ایمیل تأیید سفارش #%s (کد پیگیری %s)",
            order.pk,
            order.tracking_code,
        )
        return False


def send_order_confirmed_notification_async(order_id: int) -> None:
    """بارگذاری سفارش و ارسال ایمیل در پس‌زمینه."""
    from order.models import Order

    try:
        order = Order.objects.select_related("user").prefetch_related("items").get(pk=order_id)
    except Order.DoesNotExist:
        logger.warning("سفارش #%s برای ایمیل پیدا نشد.", order_id)
        return
    send_order_confirmed_notification(order)


def queue_order_confirmed_email(order) -> None:
    """صف ایمیل پس از commit — بلاک‌کننده نیست."""
    order_id = int(order.pk)
    run_in_background(send_order_confirmed_notification_async, order_id)
