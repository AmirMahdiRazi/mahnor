from django.apps import AppConfig


class AccountsConfig(AppConfig):
    name = "accounts"
    default_auto_field = "django.db.models.BigAutoField"

    def ready(self):
        # ثبت سیگنال ساخت خودکار کیف پول
        from . import signals  # noqa: F401
        # ثبت مدل لاگ ادمین (خارج از models.py)
        from . import admin_action_model  # noqa: F401
