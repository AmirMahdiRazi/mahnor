"""ثبت عملیات ادمین روی حساب کاربران."""
from __future__ import annotations

from .admin_action_model import AdminActionLog


def log_admin_action(
    *,
    actor,
    target_user,
    action: str,
    detail: str = "",
    old_value: str = "",
    new_value: str = "",
) -> AdminActionLog:
    return AdminActionLog.objects.create(
        actor=actor,
        target_user=target_user,
        action=action,
        detail=(detail or "")[:2000],
        old_value=str(old_value or "")[:255],
        new_value=str(new_value or "")[:255],
    )
