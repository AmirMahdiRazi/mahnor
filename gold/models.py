
from django.db import models


class GoldPrice(models.Model):

    gold_18 = models.PositiveBigIntegerField()
    coin_emami = models.PositiveBigIntegerField()
    coin_azadi = models.PositiveBigIntegerField()

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Gold Prices - {self.created_at} - {self.gold_18}"
