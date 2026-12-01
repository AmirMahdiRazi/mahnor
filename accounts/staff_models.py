"""مدل‌های نقش/قفل/درخواست موجودی برای پنل staff."""
from django.conf import settings
from django.db import models


class BalanceChangeRequest(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"

    STATUS_CHOICES = [
        (STATUS_PENDING, "در انتظار صاحب گالری"),
        (STATUS_APPROVED, "تأیید و اعمال شد"),
        (STATUS_REJECTED, "رد شد"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="balance_change_requests",
        verbose_name="کاربر هدف",
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="balance_requests_made",
        verbose_name="درخواست‌دهنده",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="balance_requests_reviewed",
        verbose_name="بررسی‌کننده",
    )
    current_balance = models.DecimalField(
        max_digits=14, decimal_places=0, verbose_name="موجودی فعلی در لحظه درخواست"
    )
    proposed_balance = models.DecimalField(
        max_digits=14, decimal_places=0, verbose_name="موجودی پیشنهادی"
    )
    reason = models.TextField(verbose_name="دلیل برای صاحب گالری")
    owner_note = models.TextField(blank=True, verbose_name="پیام صاحب گالری")
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
        verbose_name="وضعیت",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="زمان ثبت")
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name="زمان بررسی")

    class Meta:
        app_label = "accounts"
        verbose_name = "درخواست تغییر موجودی"
        verbose_name_plural = "درخواست‌های تغییر موجودی"
        ordering = ["-created_at"]

    def __str__(self):
        return f"درخواست موجودی {self.user_id} → {self.proposed_balance} ({self.status})"
