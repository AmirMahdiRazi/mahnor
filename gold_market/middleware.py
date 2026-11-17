"""
لاگ کردن خطاها و مشکلاتی که کاربر در سایت می‌بیند.

هدف: وقتی کاربر می‌گوید «سایت مشکل دارد»، از روی لاگ بفهمیم
کدام مسیر، کدام کاربر، و دقیقاً چه خطایی رخ داده است.
"""
from __future__ import annotations

import logging
import traceback

from django.http import Http404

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
    - پاسخ‌های 500 و 404 را هم ثبت می‌کند تا مسیرهای خراب پیدا شوند.
    - خود exception را دوباره raise می‌کند تا رفتار عادی Django حفظ شود.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            response = self.get_response(request)
        except Http404:
            # 404 را middleware جدا در process-style بعد از resolve می‌گیرد؛
            # اگر جایی raise شود، اینجا هم ثبت می‌شود.
            logger.warning("HTTP 404 (raised) | %s", _request_summary(request))
            raise
        except Exception as exc:
            tb = traceback.format_exc()
            logger.error(
                "UNHANDLED EXCEPTION | %s | %s: %s\n%s",
                _request_summary(request),
                type(exc).__name__,
                exc,
                tb,
            )
            raise

        status = getattr(response, "status_code", None)
        if status == 500:
            logger.error(
                "HTTP 500 response | %s",
                _request_summary(request),
            )
        elif status == 404:
            # فقط مسیرهای «کاربری» را لاگ می‌کنیم تا نویز bot/static کم شود
            path = request.path or ""
            if not path.startswith(("/static/", "/media/", "/favicon")):
                logger.warning(
                    "HTTP 404 | %s",
                    _request_summary(request),
                )

        return response
