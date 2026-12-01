"""پولینگ نشانگر * برای پنل ادمین."""
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from accounts.models import WalletConvert, WalletDeposit, WalletGoldToCash, WalletWithdraw
from accounts.staff_models import BalanceChangeRequest
from order.models import Order


@staff_member_required
@require_GET
def staff_alerts_poll(request):
    """آخرین سفارش / واریز / برداشت / تبدیل / درخواست موجودی برای نشانگر * ."""
    latest_order = Order.objects.order_by("-created_at").values_list("id", flat=True).first()
    latest_deposit = (
        WalletDeposit.objects.filter(status=WalletDeposit.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    latest_withdraw = (
        WalletWithdraw.objects.filter(status=WalletWithdraw.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    latest_convert = (
        WalletConvert.objects.filter(status=WalletConvert.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    latest_g2c = (
        WalletGoldToCash.objects.filter(status=WalletGoldToCash.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    latest_balance_req = (
        BalanceChangeRequest.objects.filter(status=BalanceChangeRequest.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )

    pending_orders = Order.objects.filter(
        status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING]
    ).count()
    pending_deposit = WalletDeposit.objects.filter(status=WalletDeposit.STATUS_PENDING).count()
    pending_withdraw = WalletWithdraw.objects.filter(status=WalletWithdraw.STATUS_PENDING).count()
    pending_convert = WalletConvert.objects.filter(status=WalletConvert.STATUS_PENDING).count()
    pending_g2c = WalletGoldToCash.objects.filter(status=WalletGoldToCash.STATUS_PENDING).count()
    pending_balance_req = BalanceChangeRequest.objects.filter(
        status=BalanceChangeRequest.STATUS_PENDING
    ).count()

    return JsonResponse({
        "latest_order_id": int(latest_order or 0),
        "latest_deposit_id": int(latest_deposit or 0),
        "latest_withdraw_id": int(latest_withdraw or 0),
        "latest_convert_id": int(latest_convert or 0),
        "latest_gold_to_cash_id": int(latest_g2c or 0),
        "latest_balance_request_id": int(latest_balance_req or 0),
        "pending_orders": pending_orders,
        "pending_deposit": pending_deposit,
        "pending_withdraw": pending_withdraw,
        "pending_convert": pending_convert,
        "pending_gold_to_cash": pending_g2c,
        "pending_balance_request": pending_balance_req,
        "pending_tx": pending_deposit + pending_withdraw + pending_convert + pending_g2c,
    })
