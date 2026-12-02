"""لغو درخواست برداشت توسط کاربر قبل از بررسی ادمین."""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from .models import Wallet, WalletWithdraw


def cancel_withdraw_by_user(withdraw: WalletWithdraw, *, user) -> WalletWithdraw:
    if withdraw.user_id != user.pk:
        raise ValueError("اجازه لغو این درخواست را ندارید.")

    with transaction.atomic():
        withdraw = WalletWithdraw.objects.select_for_update().get(pk=withdraw.pk)
        if withdraw.status != WalletWithdraw.STATUS_PENDING:
            raise ValueError("فقط درخواست‌های در انتظار بررسی قابل لغو هستند.")

        if withdraw.balance_held:
            wallet, _ = Wallet.objects.select_for_update().get_or_create(user=withdraw.user)
            wallet.balance = int(wallet.balance) + int(withdraw.amount)
            wallet.save(update_fields=["balance", "updated_at"])

        withdraw.status = WalletWithdraw.STATUS_REJECTED
        withdraw.reviewed_at = timezone.now()
        withdraw.reviewed_by = None
        withdraw.balance_held = False
        withdraw.admin_note = "لغو توسط کاربر"
        withdraw.save(
            update_fields=[
                "status",
                "reviewed_at",
                "reviewed_by",
                "balance_held",
                "admin_note",
            ]
        )
    return withdraw
