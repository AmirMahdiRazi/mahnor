"""مسیر پیش‌فرض بعد از ورود/ثبت‌نام بر اساس نقش."""


def post_login_redirect_url(user) -> str:
    """نام URL برای redirect پس از لاگین."""
    if not user or not user.is_authenticated:
        return "home"
    if getattr(user, "is_staff", False) and user.is_active:
        return "order:staff_order_list"
    return "accounts:wallet"
