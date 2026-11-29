"""گزارش‌گیری پیشرفته پنل ادمین."""
from datetime import datetime, time, timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q, Sum
from django.shortcuts import render
from django.utils import timezone

from accounts.jalali import format_number, gregorian_to_jalali, jalali_to_gregorian
from accounts.models import User, WalletDeposit, WalletWithdraw

from .models import Order, OrderItem


def _parse_jalali_day(s: str):
    s = (s or "").strip().replace("-", "/").replace(".", "/")
    trans = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
    s = s.translate(trans)
    parts = [p for p in s.split("/") if p]
    if len(parts) != 3:
        return None
    try:
        jy, jm, jd = int(parts[0]), int(parts[1]), int(parts[2])
        return jalali_to_gregorian(jy, jm, jd)
    except Exception:
        return None


def _fmt_j(d) -> str:
    if not d:
        return ""
    jy, jm, jd = gregorian_to_jalali(d)
    return f"{jy:04d}/{jm:02d}/{jd:02d}"


def _report_range(request):
    period = (request.GET.get("period") or "").strip()
    from_s = (request.GET.get("from") or "").strip()
    to_s = (request.GET.get("to") or "").strip()

    now = timezone.localtime(timezone.now())
    today = now.date()
    start = None
    end = None

    if from_s or to_s:
        period = "custom"
        start = _parse_jalali_day(from_s) if from_s else None
        end = _parse_jalali_day(to_s) if to_s else None
    elif period == "today":
        start = today
        end = today
    elif period == "7d":
        start = today - timedelta(days=6)
        end = today
    elif period == "30d":
        start = today - timedelta(days=29)
        end = today
    else:
        period = "all"
        start = None
        end = None

    tz = timezone.get_current_timezone()

    def as_start(d):
        if not d:
            return None
        return timezone.make_aware(datetime.combine(d, time.min), tz)

    def as_end(d):
        if not d:
            return None
        return timezone.make_aware(datetime.combine(d, time.max), tz)

    start_dt = as_start(start)
    end_dt = as_end(end)

    if start and end:
        range_label = f"{_fmt_j(start)} تا {_fmt_j(end)}"
    elif period == "all":
        range_label = "همه زمان‌ها"
    else:
        range_label = period

    return {
        "period": period,
        "from_jalali": from_s or (_fmt_j(start) if start else ""),
        "to_jalali": to_s or (_fmt_j(end) if end else ""),
        "start_dt": start_dt,
        "end_dt": end_dt,
        "range_label": range_label,
    }


def _filter_created(qs, start_dt, end_dt, field="created_at"):
    if start_dt:
        qs = qs.filter(**{f"{field}__gte": start_dt})
    if end_dt:
        qs = qs.filter(**{f"{field}__lte": end_dt})
    return qs


def _z(v):
    return int(v or 0)


@staff_member_required
def staff_reports(request):
    rng = _report_range(request)
    start_dt, end_dt = rng["start_dt"], rng["end_dt"]

    orders_qs = _filter_created(Order.objects.all(), start_dt, end_dt)
    order_agg = orders_qs.aggregate(
        total=Count("id"),
        pending=Count("id", filter=Q(status=Order.STATUS_PENDING)),
        confirmed=Count("id", filter=Q(status=Order.STATUS_CONFIRMED)),
        delivered=Count("id", filter=Q(status=Order.STATUS_DELIVERED)),
        cancelled=Count("id", filter=Q(status=Order.STATUS_CANCELLED)),
        amount=Sum("total_amount"),
        delivered_amount=Sum("total_amount", filter=Q(status=Order.STATUS_DELIVERED)),
    )

    dep_qs = _filter_created(WalletDeposit.objects.all(), start_dt, end_dt)
    dep_agg = dep_qs.aggregate(
        pending_count=Count("id", filter=Q(status=WalletDeposit.STATUS_PENDING)),
        pending_amount=Sum("amount", filter=Q(status=WalletDeposit.STATUS_PENDING)),
        approved_count=Count("id", filter=Q(status=WalletDeposit.STATUS_APPROVED)),
        approved_amount=Sum("amount", filter=Q(status=WalletDeposit.STATUS_APPROVED)),
        rejected_count=Count("id", filter=Q(status=WalletDeposit.STATUS_REJECTED)),
    )

    wd_qs = _filter_created(WalletWithdraw.objects.all(), start_dt, end_dt)
    wd_agg = wd_qs.aggregate(
        pending_count=Count("id", filter=Q(status=WalletWithdraw.STATUS_PENDING)),
        pending_amount=Sum("amount", filter=Q(status=WalletWithdraw.STATUS_PENDING)),
        approved_count=Count("id", filter=Q(status=WalletWithdraw.STATUS_APPROVED)),
        approved_amount=Sum("amount", filter=Q(status=WalletWithdraw.STATUS_APPROVED)),
        rejected_count=Count("id", filter=Q(status=WalletWithdraw.STATUS_REJECTED)),
    )

    if start_dt or end_dt:
        new_count = _filter_created(
            User.objects.all(), start_dt, end_dt, field="date_joined"
        ).count()
    else:
        new_count = User.objects.count()

    items_qs = OrderItem.objects.filter(
        order__in=orders_qs.exclude(status=Order.STATUS_CANCELLED)
    )
    top_raw = (
        items_qs.values("product_code", "product_name")
        .annotate(qty=Sum("quantity"), amount=Sum("total_price"))
        .order_by("-qty")[:10]
    )
    top_products = [
        {
            "code": r["product_code"],
            "name": r["product_name"],
            "qty": r["qty"] or 0,
            "amount_display": format_number(r["amount"] or 0),
        }
        for r in top_raw
    ]

    ctx = {
        **rng,
        "orders": {
            "total": _z(order_agg["total"]),
            "pending": _z(order_agg["pending"]),
            "confirmed": _z(order_agg["confirmed"]),
            "delivered": _z(order_agg["delivered"]),
            "cancelled": _z(order_agg["cancelled"]),
            "amount_display": format_number(_z(order_agg["amount"])),
            "delivered_amount_display": format_number(_z(order_agg["delivered_amount"])),
        },
        "deposits": {
            "pending_count": _z(dep_agg["pending_count"]),
            "pending_amount_display": format_number(_z(dep_agg["pending_amount"])),
            "approved_count": _z(dep_agg["approved_count"]),
            "approved_amount_display": format_number(_z(dep_agg["approved_amount"])),
            "rejected_count": _z(dep_agg["rejected_count"]),
        },
        "withdraws": {
            "pending_count": _z(wd_agg["pending_count"]),
            "pending_amount_display": format_number(_z(wd_agg["pending_amount"])),
            "approved_count": _z(wd_agg["approved_count"]),
            "approved_amount_display": format_number(_z(wd_agg["approved_amount"])),
            "rejected_count": _z(wd_agg["rejected_count"]),
        },
        "users": {
            "new_count": new_count,
            "total_count": User.objects.count(),
        },
        "top_products": top_products,
    }
    return render(request, "order/staff/reports.html", ctx)
