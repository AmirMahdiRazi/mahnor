"""جزئیات کاربر در پنل ادمین: تغییر رمز، موجودی، تاریخچه."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.admin_action_model import AdminActionLog
from accounts.admin_log import log_admin_action
from accounts.jalali import format_jalali_datetime, format_number
from accounts.models import User, Wallet


@staff_member_required
def staff_user_detail(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    wallet, _ = Wallet.objects.get_or_create(user=target)
    logs = (
        AdminActionLog.objects.filter(target_user=target)
        .select_related("actor")
        .order_by("-created_at")[:50]
    )
    log_rows = [
        {
            "action_display": log.get_action_display(),
            "detail": log.detail,
            "old_value": log.old_value,
            "new_value": log.new_value,
            "actor": getattr(log.actor, "mobile", None) or "—",
            "when": format_jalali_datetime(log.created_at),
        }
        for log in logs
    ]
    return render(
        request,
        "order/staff/user_detail.html",
        {
            "target": target,
            "wallet": wallet,
            "balance_display": format_number(wallet.balance),
            "melted_display": f"{wallet.melted_gold:.3f}",
            "logs": log_rows,
        },
    )


@staff_member_required
@require_POST
def staff_user_set_password(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    password = (request.POST.get("password") or "").strip()
    password2 = (request.POST.get("password2") or "").strip()

    if not password:
        messages.error(request, "رمز جدید را وارد کنید.")
        return redirect("order:staff_user_detail", user_id=target.pk)
    if password != password2:
        messages.error(request, "تکرار رمز با رمز یکسان نیست.")
        return redirect("order:staff_user_detail", user_id=target.pk)
    try:
        validate_password(password, target)
    except ValidationError as exc:
        for e in exc.messages:
            messages.error(request, e)
        return redirect("order:staff_user_detail", user_id=target.pk)

    target.set_password(password)
    target.save(update_fields=["password"])
    log_admin_action(
        actor=request.user,
        target_user=target,
        action=AdminActionLog.ACTION_SET_PASSWORD,
        detail="رمز عبور توسط ادمین تنظیم شد",
        old_value="***",
        new_value="***",
    )
    messages.success(request, f"رمز عبور کاربر {target.mobile} تغییر کرد.")
    return redirect("order:staff_user_detail", user_id=target.pk)


@staff_member_required
@require_POST
def staff_user_set_balance(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    raw = (request.POST.get("balance") or "").strip().replace(",", "").replace("٬", "")
    note = (request.POST.get("note") or "").strip()

    if not raw.isdigit():
        messages.error(request, "موجودی باید عدد صحیح (ریال) باشد.")
        return redirect("order:staff_user_detail", user_id=target.pk)

    new_balance = int(raw)
    if new_balance < 0:
        messages.error(request, "موجودی نمی‌تواند منفی باشد.")
        return redirect("order:staff_user_detail", user_id=target.pk)

    with transaction.atomic():
        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=target)
        old = int(wallet.balance)
        wallet.balance = new_balance
        wallet.save(update_fields=["balance", "updated_at"])
        log_admin_action(
            actor=request.user,
            target_user=target,
            action=AdminActionLog.ACTION_SET_BALANCE,
            detail=note or "تغییر دستی موجودی نقدی",
            old_value=str(old),
            new_value=str(new_balance),
        )

    messages.success(
        request,
        f"موجودی {target.mobile} از {old:,} به {new_balance:,} ریال تغییر کرد.",
    )
    return redirect("order:staff_user_detail", user_id=target.pk)
