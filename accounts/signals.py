from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Wallet


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_user_wallet(sender, instance, created, **kwargs):
    """برای هر کاربر جدید یک کیف پول با موجودی صفر بساز."""
    if created:
        Wallet.objects.get_or_create(user=instance)
