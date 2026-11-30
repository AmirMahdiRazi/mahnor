"""پولینگ نشانگر * برای پنل ادمین."""
from django.contrib.admin.views.decorators import staff_member_required
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from accounts.models import WalletConvert, WalletDeposit, WalletWithdraw
from order.models import Order


@staff_member_required
@require_GET
def staff_alerts_poll(request):
    """آخرین سفارش / واریز / برداشت / تبدیل برای نشانگر * ."""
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

    pending_orders = Order.objects.filter(
        status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING]
    ).count()
    pending_deposit = WalletDeposit.objects.filter(status=WalletDeposit.STATUS_PENDING).count()
    pending_withdraw = WalletWithdraw.objects.filter(status=WalletWithdraw.STATUS_PENDING).count()
    pending_convert = WalletConvert.objects.filter(status=WalletConvert.STATUS_PENDING).count()

    return JsonResponse({
        "latest_order_id": int(latest_order or 0),
        "latest_deposit_id": int(latest_deposit or 0),
        "latest_withdraw_id": int(latest_withdraw or 0),
        "latest_convert_id": int(latest_convert or 0),
        "pending_orders": pending_orders,
        "pending_deposit": pending_deposit,
        "pending_withdraw": pending_withdraw,
        "pending_convert": pending_convert,
        "pending_tx": pending_deposit + pending_withdraw + pending_convert,
    })
