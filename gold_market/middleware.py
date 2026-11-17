"""
لاگ کردن خطاها و مشکلاتی که کاربر در سایت می‌بیند.

هدف: وقتی کاربر می‌گوید «سایت مشکل دارد»، از روی لاگ بفهمیم
کدام مسیر، کدام کاربر، و دقیقاً چه خطایی رخ داده است.
در خطاهای غیرمنتظره، یک ایمیل مختصر هم برای ادمین ارسال می‌شود.
"""
from __future__ import annotations

import logging
import traceback

from django.http import Http404

from gold_market.error_notify import send_error_notification

logger = logging.getLogger("site.errors")


def _client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR") or "-"


def _user_label(request) -> str:
    user = getattr(request, "user", None)
    if user is None or not getattr(user, "is_authenticated", False):
        return "anonymous"
    mobile = getattr(user, "mobile", None)
    return str(mobile or user.pk)


def _request_summary(request) -> str:
    path = request.get_full_path()
    method = request.method
    return (
        f"method={method} path={path} "
        f"user={_user_label(request)} ip={_client_ip(request)} "
        f"ua={(request.META.get('HTTP_USER_AGENT') or '-')[:160]}"
    )


class ExceptionLoggingMiddleware:
    """
    - هر exception کنترل‌نشده را با traceback کامل لاگ می‌کند.
    - برای همان exception یک ایمیل کوتاه به ادمین می‌فرستد.
    - پاسخ‌های 500 و 404 را هم ثبت می‌کند.
    - خود exception را دوباره raise می‌کند تا رفتار عادی Django حفظ شود.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            response = self.get_response(request)
        except Http404:
            logger.warning("HTTP 404 (raised) | %s", _request_summary(request))
            raise
        except Exception as exc:
            tb = traceback.format_exc()
            err_type = type(exc).__name__
            err_msg = str(exc)

            logger.error(
                "UNHANDLED EXCEPTION | %s | %s: %s\n%s",
                _request_summary(request),
                err_type,
                err_msg,
                tb,
            )

            try:
                send_error_notification(
                    error_type=err_type,
                    error_message=err_msg,
                    method=request.method,
                    path=request.get_full_path(),
                    user_label=_user_label(request),
                    ip=_client_ip(request),
                    user_agent=request.META.get("HTTP_USER_AGENT") or "",
                )
            except Exception:
                logger.exception("خطا هنگام تلاش برای اعلان ایمیلی")

            raise

        status = getattr(response, "status_code", None)
        if status == 500:
            logger.error(
                "HTTP 500 response | %s",
                _request_summary(request),
            )
            # اگر ویو خودش 500 برگرداند (بدون raise)، باز هم اعلان بفرست
            try:
                send_error_notification(
                    error_type="HTTP500",
                    error_message="پاسخ 500 بدون exception صریح",
                    method=request.method,
                    path=request.get_full_path(),
                    user_label=_user_label(request),
                    ip=_client_ip(request),
                    user_agent=request.META.get("HTTP_USER_AGENT") or "",
                )
            except Exception:
                logger.exception("خطا هنگام تلاش برای اعلان ایمیلی (HTTP 500)")
        elif status == 404:
            path = request.path or ""
            if not path.startswith(("/static/", "/media/", "/favicon")):
                logger.warning(
                    "HTTP 404 | %s",
                    _request_summary(request),
                )

        return response
