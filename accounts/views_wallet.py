from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .jalali import format_jalali_datetime, format_number
from .locks import gallery_phone, is_account_locked, lock_message_for_user
from .models import Wallet, WalletConvert, WalletDeposit, WalletGoldToCash, WalletWithdraw


def _activity_rows(user, *, pending_only: bool, limit: int = 40):
    """یک لیست یکپارچه از واریز/برداشت/تبدیل‌ها برای نمایش در کیف پول."""
    rows = []

    for d in WalletDeposit.objects.filter(user=user).exclude(
        status=WalletDeposit.STATUS_EXPIRED
    ):
        if d.status == WalletDeposit.STATUS_AWAITING:
            d.mark_expired_if_needed()
            if d.status == WalletDeposit.STATUS_EXPIRED:
                continue
        is_pending = d.status in (
            WalletDeposit.STATUS_AWAITING,
            WalletDeposit.STATUS_PENDING,
        )
        if pending_only and not is_pending:
            continue
        rows.append(
            {
                "kind": "deposit",
                "kind_label": "واریز",
                "title": f"{format_number(d.amount)} ریال",
                "ref_code": d.ref_code,
                "status": d.status,
                "status_display": d.get_status_display(),
                "admin_note": (d.admin_note or "").strip(),
                "created_at": d.created_at,
                "created_display": format_jalali_datetime(d.created_at),
                "url_name": "accounts:deposit_detail",
                "is_pending": is_pending,
            }
        )

    for w in WalletWithdraw.objects.filter(user=user):
        is_pending = w.status == WalletWithdraw.STATUS_PENDING
        if pending_only and not is_pending:
            continue
        rows.append(
            {
                "kind": "withdraw",
                "kind_label": "برداشت",
                "title": f"{format_number(w.amount)} ریال",
                "ref_code": w.ref_code,
                "status": w.status,
                "status_display": w.get_status_display(),
                "admin_note": (w.admin_note or "").strip(),
                "created_at": w.created_at,
                "created_display": format_jalali_datetime(w.created_at),
                "url_name": "accounts:withdraw_detail",
                "is_pending": is_pending,
            }
        )

    for c in WalletConvert.objects.filter(user=user):
        is_pending = c.status == WalletConvert.STATUS_PENDING
        if pending_only and not is_pending:
            continue
        rows.append(
            {
                "kind": "convert",
                "kind_label": "نقد→طلا",
                "title": f"{format_number(c.amount_rial)} ریال → {c.gold_grams:.3f} گرم",
                "ref_code": c.ref_code,
                "status": c.status,
                "status_display": c.get_status_display(),
                "admin_note": (c.admin_note or "").strip(),
                "created_at": c.created_at,
                "created_display": format_jalali_datetime(c.created_at),
                "url_name": "accounts:convert_detail",
                "is_pending": is_pending,
            }
        )

    for g in WalletGoldToCash.objects.filter(user=user):
        is_pending = g.status == WalletGoldToCash.STATUS_PENDING
        if pending_only and not is_pending:
            continue
        rows.append(
            {
                "kind": "gold_to_cash",
                "kind_label": "طلا→نقد",
                "title": f"{g.gold_grams:.3f} گرم → {format_number(g.net_rial)} ریال",
                "ref_code": g.ref_code,
                "status": g.status,
                "status_display": g.get_status_display(),
                "admin_note": (g.admin_note or "").strip(),
                "created_at": g.created_at,
                "created_display": format_jalali_datetime(g.created_at),
                "url_name": "accounts:gold_to_cash_detail",
                "is_pending": is_pending,
            }
        )

    rows.sort(key=lambda r: r["created_at"], reverse=True)
    return rows[:limit]


@login_required(login_url="accounts:account")
def wallet_view(request):
    wallet, _ = Wallet.objects.get_or_create(user=request.user)

    for d in WalletDeposit.objects.filter(
        user=request.user, status=WalletDeposit.STATUS_AWAITING
    ):
        d.mark_expired_if_needed()

    tab = (request.GET.get("tab") or "pending").strip()
    if tab not in ("pending", "all"):
        tab = "pending"

    activity = _activity_rows(request.user, pending_only=(tab == "pending"), limit=50)
    pending_count = len(_activity_rows(request.user, pending_only=True, limit=200))

    locked = is_account_locked(request.user)
    return render(
        request,
        "accounts/wallet.html",
        {
            "wallet": wallet,
            "activity": activity,
            "activity_tab": tab,
            "pending_count": pending_count,
            "balance_display": format_number(wallet.balance),
            "account_locked": locked,
            "lock_message_user": lock_message_for_user(request.user) if locked else "",
            "gallery_phone": gallery_phone(),
        },
    )
