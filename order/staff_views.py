from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Case, Count, IntegerField, Prefetch, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Order, OrderStatusLog
from .services import (
    InvalidOrderStateError,
    OrderError,
    cancel_order_and_restock,
    confirm_order,
    deliver_order,
)


def _base_queryset():
    return Order.objects.select_related("user", "delivered_by").prefetch_related(
        "items",
        Prefetch(
            "status_logs",
            queryset=OrderStatusLog.objects.select_related("actor").order_by("created_at"),
        ),
    )


def _get_order(tracking_code: str) -> Order:
    return get_object_or_404(_base_queryset(), tracking_code=tracking_code)


def _search_orders(qs, q: str):
    """
    جستجوی پیشوندی:
    - کد پیگیری (اصلی برای پیدا کردن سفارش)
    - موبایل، نام، فامیل
    - کد تحویل
    - شماره داخلی سفارش (دقیق)
    """
    q = (q or "").strip()
    if not q:
        return qs

    filters = (
        Q(tracking_code__startswith=q)
        | Q(user__mobile__startswith=q)
        | Q(user__first_name__istartswith=q)
        | Q(user__last_name__istartswith=q)
        | Q(pickup_code__startswith=q)
    )

    if q.isdigit():
        try:
            filters |= Q(pk=int(q))
        except ValueError:
            pass

    return qs.filter(filters)


def _status_counts() -> dict:
    row = Order.objects.aggregate(
        active=Count(
            "id",
            filter=Q(status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING]),
        ),
        delivered=Count("id", filter=Q(status=Order.STATUS_DELIVERED)),
        cancelled=Count("id", filter=Q(status=Order.STATUS_CANCELLED)),
    )
    return {
        "active": row["active"] or 0,
        "delivered": row["delivered"] or 0,
        "cancelled": row["cancelled"] or 0,
    }


@staff_member_required
def staff_order_list(request):
    tab = request.GET.get("tab", "active")
    q = request.GET.get("q", "").strip()
    qs = _base_queryset()

    if tab == "delivered":
        qs = qs.filter(status=Order.STATUS_DELIVERED)
    elif tab == "cancelled":
        qs = qs.filter(status=Order.STATUS_CANCELLED)
    else:
        tab = "active"
        qs = (
            qs.filter(status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING])
            .annotate(
                status_rank=Case(
                    When(status=Order.STATUS_CONFIRMED, then=Value(0)),
                    When(status=Order.STATUS_PENDING, then=Value(1)),
                    default=Value(9),
                    output_field=IntegerField(),
                )
            )
            .order_by("status_rank", "-created_at")
        )

    qs = _search_orders(qs, q)

    # بدون redirect خودکار — ادمین خودش جزئیات را باز می‌کند
    return render(
        request,
        "order/staff/order_list.html",
        {
            "orders": qs[:100],
            "tab": tab,
            "q": q,
            "counts": _status_counts(),
        },
    )


@staff_member_required
def staff_order_detail(request, tracking_code):
    order = _get_order(tracking_code)
    return render(
        request,
        "order/staff/order_detail.html",
        {
            "order": order,
            "status_logs": order.status_logs.all(),
        },
    )


@staff_member_required
@require_POST
def staff_confirm_order(request, tracking_code):
    order = _get_order(tracking_code)
    try:
        confirm_order(order, actor=request.user)
    except InvalidOrderStateError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", tracking_code=order.tracking_code)

    messages.success(
        request,
        f"سفارش با کد پیگیری {order.tracking_code} تأیید شد. کد تحویل برای مشتری صادر شد.",
    )
    return redirect("order:staff_order_detail", tracking_code=order.tracking_code)


@staff_member_required
@require_POST
def staff_deliver_order(request, tracking_code):
    order = _get_order(tracking_code)
    try:
        deliver_order(order, request.user, request.POST.get("pickup_code", ""))
    except OrderError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", tracking_code=order.tracking_code)

    messages.success(request, f"سفارش {order.tracking_code} با موفقیت تحویل داده شد.")
    return redirect("order:staff_order_detail", tracking_code=order.tracking_code)


@staff_member_required
@require_POST
def staff_cancel_order(request, tracking_code):
    order = _get_order(tracking_code)
    try:
        cancel_order_and_restock(
            order,
            actor=request.user,
            by_staff=True,
            note="لغو توسط پرسنل",
        )
    except OrderError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", tracking_code=order.tracking_code)

    messages.success(request, f"سفارش {order.tracking_code} لغو شد.")
    return redirect("order:staff_order_list")
