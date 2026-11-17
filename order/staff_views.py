from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Order
from .services import (
    InvalidOrderStateError,
    OrderError,
    cancel_order_and_restock,
    confirm_order,
    deliver_order,
)


def _base_queryset():
    return Order.objects.select_related("user", "delivered_by").prefetch_related("items")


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

    # کد تحویل کامل ۶ رقمی و فقط یک نتیجه → مستقیم جزئیات
    if q and tab == "active" and len(q) == 6 and q.isdigit():
        matches = list(qs.filter(pickup_code=q)[:2])
        if len(matches) == 1:
            return redirect("order:staff_order_detail", order_id=matches[0].pk)

    # کد پیگیری کامل (طول فعلی) و یک نتیجه → جزئیات
    from .models import TRACKING_CODE_LENGTH

    if q and tab == "active" and len(q) == TRACKING_CODE_LENGTH and q.isdigit():
        matches = list(qs.filter(tracking_code=q)[:2])
        if len(matches) == 1:
            return redirect("order:staff_order_detail", order_id=matches[0].pk)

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
def staff_order_detail(request, order_id):
    order = get_object_or_404(_base_queryset(), pk=order_id)
    return render(request, "order/staff/order_detail.html", {"order": order})


@staff_member_required
@require_POST
def staff_confirm_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    try:
        confirm_order(order)
    except InvalidOrderStateError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", order_id=order.pk)

    messages.success(
        request,
        f"سفارش #{order.pk} تأیید شد. کد تحویل برای مشتری در پنل خودش نمایش داده می‌شود.",
    )
    return redirect("order:staff_order_detail", order_id=order.pk)


@staff_member_required
@require_POST
def staff_deliver_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    try:
        deliver_order(order, request.user, request.POST.get("pickup_code", ""))
    except OrderError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", order_id=order.pk)

    messages.success(request, f"سفارش #{order.pk} با موفقیت تحویل داده شد.")
    return redirect("order:staff_order_detail", order_id=order.pk)


@staff_member_required
@require_POST
def staff_cancel_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    try:
        cancel_order_and_restock(order)
    except OrderError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", order_id=order.pk)

    messages.success(request, f"سفارش #{order.pk} لغو شد.")
    return redirect("order:staff_order_list")
