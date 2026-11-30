"""ارسال ایمیل در پس‌زمینه تا درخواست HTTP بلاک نشود."""
from __future__ import annotations

import logging
import threading
from typing import Callable

from django.db import close_old_connections

logger = logging.getLogger(__name__)


def run_in_background(fn: Callable, *args, **kwargs) -> None:
    """اجرای تابع در thread جدا (daemon) با بستن اتصال دیتابیس."""

    def _runner():
        close_old_connections()
        try:
            fn(*args, **kwargs)
        except Exception:
            logger.exception("خطا در عملیات پس‌زمینه: %s", getattr(fn, "__name__", fn))
        finally:
            close_old_connections()

    threading.Thread(target=_runner, daemon=True, name=f"bg-{getattr(fn, '__name__', 'task')}").start()
