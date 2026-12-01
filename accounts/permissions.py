"""نقش‌های پنل staff."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def is_gallery_owner(user) -> bool:
    return bool(
        user
        and user.is_authenticated
        and user.is_staff
        and user.is_superuser
        and user.is_active
    )


def is_panel_admin(user) -> bool:
    """ادمین عملیاتی (بدون صاحب گالری)."""
    return bool(
        user
        and user.is_authenticated
        and user.is_staff
        and not user.is_superuser
        and user.is_active
    )


def is_staff_member(user) -> bool:
    return is_gallery_owner(user) or is_panel_admin(user)


def owner_required(view_func):
    """فقط صاحب گالری."""

    @login_required(login_url="accounts:account")
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_gallery_owner(request.user):
            messages.error(request, "فقط صاحب گالری به این بخش دسترسی دارد.")
            return redirect("order:staff_order_list")
        return view_func(request, *args, **kwargs)

    return _wrapped


def staff_panel_required(view_func):
    """صاحب گالری یا ادمین پنل."""

    @login_required(login_url="accounts:account")
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_staff_member(request.user):
            messages.error(request, "دسترسی به پنل ندارید.")
            return redirect("home")
        return view_func(request, *args, **kwargs)

    return _wrapped
