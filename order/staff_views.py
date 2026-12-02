from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.db.models import Case, Count, IntegerField, Prefetch, Q, Value, When
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.jalali import format_jalali_datetime, format_number, format_rial
from accounts.models import User, Wallet, WalletDeposit, WalletWithdraw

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
        active=Count("id", filter=Q(status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING])),
        delivered=Count("id", filter=Q(status=Order.STATUS_DELIVERED)),
        cancelled=Count("id", filter=Q(status=Order.STATUS_CANCELLED)),
    )
    return {
        "active": row["active"] or 0,
        "delivered": row["delivered"] or 0,
        "cancelled": row["cancelled"] or 0,
    }


def _order_list_context(request):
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
    orders = list(qs[:100])
    latest_id = orders[0].pk if orders else 0
    return {"orders": orders, "tab": tab, "q": q, "counts": _status_counts(), "latest_id": latest_id}


@staff_member_required
def staff_order_list(request):
    ctx = _order_list_context(request)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render(request, "order/staff/partials/order_results.html", ctx)
    return render(request, "order/staff/order_list.html", ctx)


@staff_member_required
@require_GET
def staff_order_poll(request):
    counts = _status_counts()
    latest = Order.objects.order_by("-created_at").values_list("id", "status").first()
    return JsonResponse({
        "counts": counts,
        "latest_id": latest[0] if latest else 0,
        "latest_status": latest[1] if latest else "",
    })


@staff_member_required
@require_GET
def staff_alerts_poll(request):
    """آخرین سفارش / واریز / برداشت برای نشانگر * ."""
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

    pending_orders = Order.objects.filter(
        status__in=[Order.STATUS_CONFIRMED, Order.STATUS_PENDING]
    ).count()
    pending_deposit = WalletDeposit.objects.filter(status=WalletDeposit.STATUS_PENDING).count()
    pending_withdraw = WalletWithdraw.objects.filter(status=WalletWithdraw.STATUS_PENDING).count()

    return JsonResponse({
        "latest_order_id": int(latest_order or 0),
        "latest_deposit_id": int(latest_deposit or 0),
        "latest_withdraw_id": int(latest_withdraw or 0),
        "pending_orders": pending_orders,
        "pending_deposit": pending_deposit,
        "pending_withdraw": pending_withdraw,
        "pending_tx": pending_deposit + pending_withdraw,
    })


@staff_member_required
def staff_order_detail(request, tracking_code):
    order = _get_order(tracking_code)
    return render(request, "order/staff/order_detail.html", {"order": order, "status_logs": order.status_logs.all()})


@staff_member_required
@require_POST
def staff_confirm_order(request, tracking_code):
    order = _get_order(tracking_code)
    try:
        confirm_order(order, actor=request.user)
    except InvalidOrderStateError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", tracking_code=order.tracking_code)
    messages.success(request, f"سفارش با کد پیگیری {order.tracking_code} تأیید شد.")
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
    messages.success(request, f"سفارش {order.tracking_code} تحویل داده شد.")
    return redirect("order:staff_order_detail", tracking_code=order.tracking_code)


@staff_member_required
@require_POST
def staff_cancel_order(request, tracking_code):
    order = _get_order(tracking_code)
    try:
        cancel_order_and_restock(order, actor=request.user, by_staff=True, note="لغو توسط پرسنل")
    except OrderError as exc:
        messages.error(request, exc.message)
        return redirect("order:staff_order_detail", tracking_code=order.tracking_code)
    messages.success(request, f"سفارش {order.tracking_code} لغو شد.")
    return redirect("order:staff_order_list")


def _deposit_counts() -> dict:
    row = WalletDeposit.objects.aggregate(
        pending=Count("id", filter=Q(status=WalletDeposit.STATUS_PENDING)),
        reviewed=Count(
            "id",
            filter=Q(status__in=[WalletDeposit.STATUS_APPROVED, WalletDeposit.STATUS_REJECTED]),
        ),
    )
    return {"pending": row["pending"] or 0, "reviewed": row["reviewed"] or 0}


def _withdraw_counts() -> dict:
    row = WalletWithdraw.objects.aggregate(
        pending=Count("id", filter=Q(status=WalletWithdraw.STATUS_PENDING)),
        reviewed=Count(
            "id",
            filter=Q(status__in=[WalletWithdraw.STATUS_APPROVED, WalletWithdraw.STATUS_REJECTED]),
        ),
    )
    return {"pending": row["pending"] or 0, "reviewed": row["reviewed"] or 0}


def _search_deposits(qs, q: str):
    q = (q or "").strip()
    if not q:
        return qs
    return qs.filter(
        Q(ref_code__startswith=q)
        | Q(user__mobile__startswith=q)
        | Q(user__first_name__istartswith=q)
        | Q(user__last_name__istartswith=q)
        | Q(bank_tracking__icontains=q)
    )


def _search_withdrawals(qs, q: str):
    q = (q or "").strip()
    if not q:
        return qs
    return qs.filter(
        Q(ref_code__startswith=q)
        | Q(user__mobile__startswith=q)
        | Q(user__first_name__istartswith=q)
        | Q(user__last_name__istartswith=q)
        | Q(card_number__icontains=q)
    )


def _deposit_list_context(request):
    kind = request.GET.get("kind", "deposit")
    if kind not in ("deposit", "withdraw"):
        kind = "deposit"
    tab = request.GET.get("tab", "pending")
    q = request.GET.get("q", "").strip()

    if kind == "withdraw":
        qs = WalletWithdraw.objects.select_related("user").order_by("-created_at")
        if tab == "reviewed":
            qs = qs.filter(status__in=[WalletWithdraw.STATUS_APPROVED, WalletWithdraw.STATUS_REJECTED])
        else:
            tab = "pending"
            qs = qs.filter(status=WalletWithdraw.STATUS_PENDING)
        qs = _search_withdrawals(qs, q)
        withdrawals = []
        for w in qs[:100]:
            withdrawals.append({
                "obj": w,
                "amount_display": format_number(w.amount),
                "submitted_display": format_jalali_datetime(w.created_at),
            })
        latest_id = withdrawals[0]["obj"].pk if withdrawals else 0
        return {
            "deposits": [],
            "withdrawals": withdrawals,
            "tab": tab,
            "q": q,
            "kind": kind,
            "counts": _withdraw_counts(),
            "latest_id": latest_id,
        }

    qs = WalletDeposit.objects.select_related("user").order_by("-created_at")
    if tab == "reviewed":
        qs = qs.filter(status__in=[WalletDeposit.STATUS_APPROVED, WalletDeposit.STATUS_REJECTED])
    else:
        tab = "pending"
        qs = qs.filter(status=WalletDeposit.STATUS_PENDING)
    qs = _search_deposits(qs, q)
    deposits = []
    for d in qs[:100]:
        deposits.append({
            "obj": d,
            "amount_display": format_number(d.amount),
            "submitted_display": format_jalali_datetime(d.submitted_at)
            if d.submitted_at
            else format_jalali_datetime(d.created_at),
        })
    latest_id = deposits[0]["obj"].pk if deposits else 0
    return {
        "deposits": deposits,
        "withdrawals": [],
        "tab": tab,
        "q": q,
        "kind": kind,
        "counts": _deposit_counts(),
        "latest_id": latest_id,
    }


@staff_member_required
def staff_deposit_list(request):
    ctx = _deposit_list_context(request)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render(request, "order/staff/partials/deposit_results.html", ctx)
    return render(request, "order/staff/deposit_list.html", ctx)


@staff_member_required
@require_GET
def staff_deposit_poll(request):
    counts = _deposit_counts()
    latest = (
        WalletDeposit.objects.filter(status=WalletDeposit.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    return JsonResponse({"counts": counts, "latest_id": latest or 0})


@staff_member_required
@require_GET
def staff_withdraw_poll(request):
    counts = _withdraw_counts()
    latest = (
        WalletWithdraw.objects.filter(status=WalletWithdraw.STATUS_PENDING)
        .order_by("-created_at")
        .values_list("id", flat=True)
        .first()
    )
    return JsonResponse({"counts": counts, "latest_id": latest or 0})


@staff_member_required
def staff_deposit_detail(request, ref_code):
    deposit = get_object_or_404(
        WalletDeposit.objects.select_related("user", "reviewed_by"), ref_code=ref_code
    )
    return render(
        request,
        "order/staff/deposit_detail.html",
        {
            "deposit": deposit,
            "amount_display": format_rial(deposit.amount),
            "paid_at_display": format_jalali_datetime(deposit.paid_at),
            "submitted_display": format_jalali_datetime(deposit.submitted_at),
            "reviewed_display": format_jalali_datetime(deposit.reviewed_at),
            "created_display": format_jalali_datetime(deposit.created_at),
        },
    )


@staff_member_required
@require_POST
def staff_approve_deposit(request, ref_code):
    deposit = get_object_or_404(WalletDeposit, ref_code=ref_code)
    if deposit.status != WalletDeposit.STATUS_PENDING:
        messages.error(request, "فقط درخواست‌های در انتظار تأیید قابل تأیید هستند.")
        return redirect("order:staff_deposit_detail", ref_code=deposit.ref_code)
    try:
        with transaction.atomic():
            deposit = WalletDeposit.objects.select_for_update().get(pk=deposit.pk)
            if deposit.status != WalletDeposit.STATUS_PENDING:
                messages.error(request, "وضعیت این درخواست تغییر کرده است.")
                return redirect("order:staff_deposit_detail", ref_code=deposit.ref_code)
            wallet, _ = Wallet.objects.select_for_update().get_or_create(user=deposit.user)
            credit = int(deposit.amount)
            wallet.balance = int(wallet.balance) + credit
            wallet.save(update_fields=["balance", "updated_at"])
            note = (request.POST.get("admin_note") or "").strip()
            deposit.status = WalletDeposit.STATUS_APPROVED
            deposit.reviewed_at = timezone.now()
            deposit.reviewed_by = request.user
            if note:
                deposit.admin_note = note
            deposit.save(update_fields=["status", "reviewed_at", "reviewed_by", "admin_note"])
    except Exception as exc:
        messages.error(request, f"خطا در تأیید: {exc}")
        return redirect("order:staff_deposit_detail", ref_code=ref_code)
    messages.success(
        request,
        f"واریز {deposit.ref_code} تأیید شد و {format_rial(deposit.amount)} به کیف پول اضافه شد.",
    )
    return redirect("order:staff_deposit_list")


@staff_member_required
@require_POST
def staff_reject_deposit(request, ref_code):
    deposit = get_object_or_404(WalletDeposit, ref_code=ref_code)
    if deposit.status != WalletDeposit.STATUS_PENDING:
        messages.error(request, "فقط درخواست‌های در انتظار تأیید قابل رد هستند.")
        return redirect("order:staff_deposit_detail", ref_code=deposit.ref_code)
    note = (request.POST.get("admin_note") or "").strip()
    deposit.status = WalletDeposit.STATUS_REJECTED
    deposit.reviewed_at = timezone.now()
    deposit.reviewed_by = request.user
    if note:
        deposit.admin_note = note
    deposit.save(update_fields=["status", "reviewed_at", "reviewed_by", "admin_note"])
    messages.success(request, f"واریز {deposit.ref_code} رد شد.")
    return redirect("order:staff_deposit_list")


@staff_member_required
def staff_withdraw_detail(request, ref_code):
    withdraw = get_object_or_404(
        WalletWithdraw.objects.select_related("user", "reviewed_by"), ref_code=ref_code
    )
    return render(
        request,
        "order/staff/withdraw_detail.html",
        {
            "withdraw": withdraw,
            "amount_display": format_rial(withdraw.amount),
            "created_display": format_jalali_datetime(withdraw.created_at),
            "reviewed_display": format_jalali_datetime(withdraw.reviewed_at),
        },
    )


@staff_member_required
@require_POST
def staff_approve_withdraw(request, ref_code):
    withdraw = get_object_or_404(WalletWithdraw, ref_code=ref_code)
    if withdraw.status != WalletWithdraw.STATUS_PENDING:
        messages.error(request, "فقط درخواست‌های در انتظار بررسی قابل تأیید هستند.")
        return redirect("order:staff_withdraw_detail", ref_code=withdraw.ref_code)

    note = (request.POST.get("admin_note") or "").strip()
    withdraw.status = WalletWithdraw.STATUS_APPROVED
    withdraw.reviewed_at = timezone.now()
    withdraw.reviewed_by = request.user
    if note:
        withdraw.admin_note = note
    withdraw.balance_held = False
    withdraw.save(update_fields=["status", "reviewed_at", "reviewed_by", "admin_note", "balance_held"])

    messages.success(
        request,
        f"برداشت {withdraw.ref_code} تأیید شد. فرض بر این است که مبلغ به کارت کاربر منتقل شده است.",
    )
    return redirect("order:staff_deposit_list")


@staff_member_required
@require_POST
def staff_reject_withdraw(request, ref_code):
    withdraw = get_object_or_404(WalletWithdraw, ref_code=ref_code)
    if withdraw.status != WalletWithdraw.STATUS_PENDING:
        messages.error(request, "فقط درخواست‌های در انتظار بررسی قابل رد هستند.")
        return redirect("order:staff_withdraw_detail", ref_code=withdraw.ref_code)

    try:
        with transaction.atomic():
            withdraw = WalletWithdraw.objects.select_for_update().get(pk=withdraw.pk)
            if withdraw.status != WalletWithdraw.STATUS_PENDING:
                messages.error(request, "وضعیت این درخواست تغییر کرده است.")
                return redirect("order:staff_withdraw_detail", ref_code=withdraw.ref_code)

            if withdraw.balance_held:
                wallet, _ = Wallet.objects.select_for_update().get_or_create(user=withdraw.user)
                wallet.balance = int(wallet.balance) + int(withdraw.amount)
                wallet.save(update_fields=["balance", "updated_at"])

            note = (request.POST.get("admin_note") or "").strip()
            withdraw.status = WalletWithdraw.STATUS_REJECTED
            withdraw.reviewed_at = timezone.now()
            withdraw.reviewed_by = request.user
            withdraw.balance_held = False
            if note:
                withdraw.admin_note = note
            withdraw.save(update_fields=["status", "reviewed_at", "reviewed_by", "admin_note", "balance_held"])
    except Exception as exc:
        messages.error(request, f"خطا در رد برداشت: {exc}")
        return redirect("order:staff_withdraw_detail", ref_code=ref_code)

    messages.success(
        request,
        f"برداشت {withdraw.ref_code} رد شد و مبلغ به کیف پول کاربر برگشت.",
    )
    return redirect("order:staff_deposit_list")


@staff_member_required
def staff_user_list(request):
    """لیست کاربران با جستجو (موبایل، نام، کد ملی)."""
    q = (request.GET.get("q") or "").strip()
    qs = User.objects.order_by("-date_joined").select_related("wallet")
    if q:
        qs = qs.filter(
            Q(mobile__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(national_id__icontains=q)
        )
    total_count = User.objects.count()
    users = []
    for u in qs[:200]:
        bal = 0
        try:
            bal = int(u.wallet.balance)
        except Exception:
            bal = 0
        users.append({
            "user": u,
            "balance_display": format_number(bal),
            "joined_display": format_jalali_datetime(u.date_joined),
        })
    ctx = {"users": users, "q": q, "total_count": total_count}
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return render(request, "order/staff/partials/user_results.html", ctx)
    return render(request, "order/staff/user_list.html", ctx)
