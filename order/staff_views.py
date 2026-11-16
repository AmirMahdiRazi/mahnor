from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Case, IntegerField, Q, Value, When
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Order


def _base_queryset():
    return Order.objects.select_related("user", "delivered_by").prefetch_related("items")


def _search_orders(qs, q):
    q = (q or "").strip()
    if not q:
        return qs
    filters = Q(pickup_code__iexact=q) | Q(user__mobile__icontains=q)
    if q.isdigit():
        filters |= Q(pk=int(q))
    filters |= Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q)
    return qs.filter(filters)


@staff_member_required
def staff_order_list(request):
    """
    پنل سفارش‌های گالری.
    تب‌ها: فعال (تأییدشده + در انتظار) | تحویل‌شده | لغو شده
    اولویت در تب فعال: تأییدشده‌ها اول، بعد در انتظار.
    """
    tab = request.GET.get("tab", "active")
    q = request.GET.get("q", "").strip()

    qs = _base_queryset()

    if tab == "delivered":
        qs = qs.filter(status=Order.STATUS_DELIVERED)
    elif tab == "cancelled":
        qs = qs.filter(status=Order.STATUS_CANCELLED)
    else:
        tab = "active"
        qs = qs.filter(status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING])
        qs = qs.annotate(
            status_rank=Case(
                When(status=Order.STATUS_CONFIRMED, then=Value(0)),
                When(status=Order.STATUS_PENDING, then=Value(1)),
                default=Value(9),
                output_field=IntegerField(),
            )
        ).order_by("status_rank", "-created_at")

    qs = _search_orders(qs, q)

    # اگر فقط یک نتیجه با جستجوی کد پیدا شد، مستقیم برو جزئیات
    if q and qs.count() == 1 and tab == "active":
        only = qs.first()
        if only.pickup_code and only.pickup_code == q:
            return redirect("order:staff_order_detail", order_id=only.pk)

    counts = {
        "active": Order.objects.filter(
            status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING]
        ).count(),
        "delivered": Order.objects.filter(status=Order.STATUS_DELIVERED).count(),
        "cancelled": Order.objects.filter(status=Order.STATUS_CANCELLED).count(),
    }

    return render(
        request,
        "order/staff/order_list.html",
        {
            "orders": qs[:100],
            "tab": tab,
            "q": q,
            "counts": counts,
        },
    )


@staff_member_required
def staff_order_detail(request, order_id):
    order = get_object_or_404(_base_queryset(), pk=order_id)
    return render(request, "order/staff/order_detail.html", {"order": order})


@staff_member_required
@require_POST
def staff_confirm_order(request, order_id):
    """تأیید سفارش (مثلاً بعد از پرداخت) + صدور کد تحویل."""
    order = get_object_or_404(Order, pk=order_id)
    if order.status != Order.STATUS_PENDING:
        messages.error(request, "فقط سفارش در انتظار قابل تأیید است.")
        return redirect("order:staff_order_detail", order_id=order.pk)

    code = order.mark_confirmed()
    messages.success(
        request,
        f"سفارش #{order.pk} تأیید شد. کد تحویل صادر شد (برای مشتری در پنل خودش نمایش داده می‌شود).",
    )
    # کد را در پیام ادمین نشان نمی‌دهیم تا فقط مشتری از پنل خودش ببیند؛
    # اگر لازم بود برای تست، می‌توان جداگانه لاگ کرد.
    _ = code
    return redirect("order:staff_order_detail", order_id=order.pk)


@staff_member_required
@require_POST
def staff_deliver_order(request, order_id):
    """تحویل با وارد کردن کد ۶ رقمی مشتری."""
    order = get_object_or_404(Order, pk=order_id)
    code = request.POST.get("pickup_code", "")

    ok, msg = order.verify_pickup_code(code)
    if not ok:
        messages.error(request, msg)
        return redirect("order:staff_order_detail", order_id=order.pk)

    order.mark_delivered(request.user)
    messages.success(request, f"سفارش #{order.pk} با موفقیت تحویل داده شد.")
    return redirect("order:staff_order_detail", order_id=order.pk)


@staff_member_required
@require_POST
def staff_cancel_order(request, order_id):
    order = get_object_or_404(Order, pk=order_id)
    if order.status not in (Order.STATUS_PENDING, Order.STATUS_CONFIRMED):
        messages.error(request, "این سفارش قابل لغو نیست.")
        return redirect("order:staff_order_detail", order_id=order.pk)

    order.status = Order.STATUS_CANCELLED
    order.save(update_fields=["status", "updated_at"])

    # برگرداندن محصولات به ویترین اگر هنوز به کسی داده نشده
    for item in order.items.select_related("product"):
        if item.product and not item.product.is_active:
            item.product.is_active = True
            item.product.save(update_fields=["is_active"])

    messages.success(request, f"سفارش #{order.pk} لغو شد.")
    return redirect("order:staff_order_list")
