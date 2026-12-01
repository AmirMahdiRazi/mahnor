from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .jalali import format_number
from .locks import gallery_phone, is_account_locked, lock_message_for_user
from .models import Wallet, WalletConvert, WalletDeposit, WalletGoldToCash, WalletWithdraw


@login_required(login_url="accounts:account")
def wallet_view(request):
    wallet, _ = Wallet.objects.get_or_create(user=request.user)
    recent_deposits = (
        WalletDeposit.objects.filter(user=request.user)
        .exclude(status=WalletDeposit.STATUS_EXPIRED)
        .order_by("-created_at")[:8]
    )
    for d in WalletDeposit.objects.filter(
        user=request.user, status=WalletDeposit.STATUS_AWAITING
    ):
        d.mark_expired_if_needed()

    deposits_display = [
        {
            "obj": d,
            "amount_display": format_number(d.amount),
            "status": d.status,
            "ref_code": d.ref_code,
            "status_display": d.get_status_display(),
            "admin_note": (d.admin_note or "").strip(),
        }
        for d in recent_deposits
    ]

    recent_withdrawals = (
        WalletWithdraw.objects.filter(user=request.user).order_by("-created_at")[:8]
    )
    withdrawals_display = [
        {
            "obj": w,
            "amount_display": format_number(w.amount),
            "status": w.status,
            "ref_code": w.ref_code,
            "status_display": w.get_status_display(),
            "admin_note": (w.admin_note or "").strip(),
        }
        for w in recent_withdrawals
    ]

    recent_converts = (
        WalletConvert.objects.filter(user=request.user).order_by("-created_at")[:8]
    )
    converts_display = [
        {
            "obj": c,
            "amount_display": format_number(c.amount_rial),
            "grams_display": f"{c.gold_grams:.3f}",
            "status": c.status,
            "ref_code": c.ref_code,
            "status_display": c.get_status_display(),
            "admin_note": (c.admin_note or "").strip(),
        }
        for c in recent_converts
    ]

    recent_g2c = (
        WalletGoldToCash.objects.filter(user=request.user).order_by("-created_at")[:8]
    )
    g2c_display = [
        {
            "obj": g,
            "grams_display": f"{g.gold_grams:.3f}",
            "net_display": format_number(g.net_rial),
            "status": g.status,
            "ref_code": g.ref_code,
            "status_display": g.get_status_display(),
            "admin_note": (g.admin_note or "").strip(),
        }
        for g in recent_g2c
    ]

    locked = is_account_locked(request.user)
    return render(
        request,
        "accounts/wallet.html",
        {
            "wallet": wallet,
            "recent_deposits": deposits_display,
            "recent_withdrawals": withdrawals_display,
            "recent_converts": converts_display,
            "recent_gold_to_cash": g2c_display,
            "balance_display": format_number(wallet.balance),
            "account_locked": locked,
            "lock_message_user": lock_message_for_user(request.user) if locked else "",
            "gallery_phone": gallery_phone(),
        },
    )
