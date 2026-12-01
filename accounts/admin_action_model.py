"""مدل لاگ عملیات ادمین — جدا برای جلوگیری از conflict در models بزرگ."""
from django.conf import settings
from django.db import models


class AdminActionLog(models.Model):
    ACTION_SET_PASSWORD = "set_password"
    ACTION_SET_BALANCE = "set_balance"
    ACTION_SET_MELTED_GOLD = "set_melted_gold"
    ACTION_LOCK_ACCOUNT = "lock_account"
    ACTION_UNLOCK_ACCOUNT = "unlock_account"
    ACTION_REQUEST_BALANCE = "request_balance"
    ACTION_CREATE_ADMIN = "create_admin"
    ACTION_DEACTIVATE_ADMIN = "deactivate_admin"
    ACTION_OTHER = "other"

    ACTION_CHOICES = [
        (ACTION_SET_PASSWORD, "تغییر رمز عبور"),
        (ACTION_SET_BALANCE, "تغییر موجودی نقدی"),
        (ACTION_SET_MELTED_GOLD, "تغییر طلای آب‌شده"),
        (ACTION_LOCK_ACCOUNT, "قفل حساب"),
        (ACTION_UNLOCK_ACCOUNT, "باز کردن حساب"),
        (ACTION_REQUEST_BALANCE, "درخواست تغییر موجودی"),
        (ACTION_CREATE_ADMIN, "ساخت ادمین"),
        (ACTION_DEACTIVATE_ADMIN, "غیرفعال‌سازی ادمین"),
        (ACTION_OTHER, "سایر"),
    ]

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="admin_actions_done",
        verbose_name="ادمین",
    )
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="admin_actions_received",
        verbose_name="کاربر هدف",
    )
    action = models.CharField(
        max_length=32, choices=ACTION_CHOICES, db_index=True, verbose_name="نوع عملیات"
    )
    detail = models.TextField(blank=True, verbose_name="جزئیات")
    old_value = models.CharField(max_length=255, blank=True, verbose_name="مقدار قبلی")
    new_value = models.CharField(max_length=255, blank=True, verbose_name="مقدار جدید")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True, verbose_name="زمان")

    class Meta:
        app_label = "accounts"
        verbose_name = "لاگ عملیات ادمین"
        verbose_name_plural = "لاگ‌های عملیات ادمین"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_action_display()} → {self.target_user_id} @ {self.created_at}"
