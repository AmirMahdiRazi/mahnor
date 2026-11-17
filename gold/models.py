from django.db import models


class GoldPrice(models.Model):
    """
    آرشیو قیمت طلا برای نمودار/گزارش.
    منبع زندهٔ سایت Redis است، نه این جدول.
    """

    gold_18 = models.PositiveBigIntegerField()
    coin_emami = models.PositiveBigIntegerField()
    coin_azadi = models.PositiveBigIntegerField()
    is_valid = models.BooleanField(
        "معتبر",
        default=True,
        help_text="False یعنی این رکورد برای استفاده زنده مناسب نیست (فقط آرشیو خطا/قطع).",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        flag = "ok" if self.is_valid else "invalid"
        return f"Gold Prices - {self.created_at} - {self.gold_18} ({flag})"
