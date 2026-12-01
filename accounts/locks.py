"""قفل نرم: ورود مجاز، تراکنش ممنوع."""
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect


def gallery_phone() -> str:
    try:
        from .site_settings import get_site_settings

        phone = (get_site_settings().gallery_phone or "").strip()
        if phone:
            return phone
    except Exception:
        pass
    return getattr(settings, "GALLERY_PHONE", "021-00000000")


def is_account_locked(user) -> bool:
    return bool(getattr(user, "account_locked", False))


def lock_message_for_user(user) -> str:
    return (getattr(user, "lock_message_user", None) or "").strip() or (
        "حساب شما موقتاً محدود شده و در حال بررسی است."
    )


def block_if_locked(request):
    if request.user.is_authenticated and is_account_locked(request.user):
        messages.error(
            request,
            lock_message_for_user(request.user)
            + f" برای پیگیری با گالری تماس بگیرید: {gallery_phone()}",
        )
        return redirect("accounts:wallet")
    return None
