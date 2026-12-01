"""جزئیات کاربر در پنل ادمین: رمز، موجودی، قفل، درخواست موجودی."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from accounts.admin_action_model import AdminActionLog
from accounts.admin_log import log_admin_action
from accounts.jalali import format_jalali_datetime, format_number
from accounts.models import User, Wallet
from accounts.permissions import is_gallery_owner, is_panel_admin, staff_panel_required
from accounts.staff_models import BalanceChangeRequest


def _actor_name(user) -> str:
    if not user:
        return "—"
    name = f"{(user.first_name or '').strip()} {(user.last_name or '').strip()}".strip()
    return name or getattr(user, "mobile", None) or "—"


def _lock_user(target, actor, msg_user: str, msg_owner: str):
    target.account_locked = True
    target.lock_message_user = msg_user
    target.lock_message_owner = msg_owner
    target.locked_at = timezone.now()
    target.locked_by = actor
    target.save(
        update_fields=[
            "account_locked",
            "lock_message_user",
            "lock_message_owner",
            "locked_at",
            "locked_by",
        ]
    )


def _user_detail_context(request, target, **extra):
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
            "actor": _actor_name(log.actor),
            "when": format_jalali_datetime(log.created_at),
        }
        for log in logs
    ]
    pending_req = (
        BalanceChangeRequest.objects.filter(
            user=target, status=BalanceChangeRequest.STATUS_PENDING
        )
        .order_by("-created_at")
        .first()
    )
    actor = request.user
    is_owner = is_gallery_owner(actor)
    is_admin = is_panel_admin(actor)
    target_is_staff = target.is_staff
    can_set_password = is_owner or (is_admin and not target_is_staff)
    can_set_balance = is_owner and not target_is_staff
    can_request_balance = is_admin and not target_is_staff
    can_lock = (is_owner or is_admin) and not target_is_staff and target.pk != actor.pk

    ctx = {
        "target": target,
        "wallet": wallet,
        "balance_display": format_number(wallet.balance),
        "balance_raw": int(wallet.balance),
        "melted_display": f"{wallet.melted_gold:.3f}",
        "logs": log_rows,
        "password_errors": [],
        "balance_errors": [],
        "lock_errors": [],
        "request_errors": [],
        "is_owner": is_owner,
        "is_panel_admin": is_admin,
        "can_set_password": can_set_password,
        "can_set_balance": can_set_balance,
        "can_request_balance": can_request_balance,
        "can_lock": can_lock,
        "pending_balance_request": pending_req,
        "locked_at_display": format_jalali_datetime(target.locked_at)
        if target.locked_at
        else "",
    }
    ctx.update(extra)
    return ctx


@staff_panel_required
@require_http_methods(["GET", "POST"])
def staff_user_detail(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    return render(
        request, "order/staff/user_detail.html", _user_detail_context(request, target)
    )


@staff_panel_required
@require_POST
def staff_user_set_password(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    actor = request.user

    if target.is_staff and not is_gallery_owner(actor):
        messages.error(request, "فقط صاحب گالری می‌تواند رمز ادمین را تغییر دهد.")
        return redirect("order:staff_user_detail", user_id=target.pk)
    if is_panel_admin(actor) and target.is_staff:
        messages.error(request, "اجازه تغییر این رمز را ندارید.")
        return redirect("order:staff_user_detail", user_id=target.pk)

    password = (request.POST.get("password") or "").strip()
    password2 = (request.POST.get("password2") or "").strip()
    errors: list[str] = []

    if not password:
        errors.append("رمز جدید را وارد کنید.")
    elif password != password2:
        errors.append("تکرار رمز با رمز یکسان نیست.")
    else:
        try:
            validate_password(password, target)
        except ValidationError as exc:
            errors.extend(list(exc.messages))

    if errors:
        return render(
            request,
            "order/staff/user_detail.html",
            _user_detail_context(request, target, password_errors=errors),
        )

    target.set_password(password)
    target.save(update_fields=["password"])
    log_admin_action(
        actor=actor,
        target_user=target,
        action=AdminActionLog.ACTION_SET_PASSWORD,
        detail="رمز عبور توسط پنل تنظیم شد",
        old_value="***",
        new_value="***",
    )
    messages.success(request, f"رمز عبور کاربر {target.mobile} تغییر کرد.")
    return redirect("order:staff_user_detail", user_id=target.pk)


@staff_panel_required
@require_POST
def staff_user_set_balance(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    if not is_gallery_owner(request.user):
        messages.error(request, "فقط صاحب گالری می‌تواند موجودی را مستقیم تغییر دهد.")
        return redirect("order:staff_user_detail", user_id=target.pk)
    if target.is_staff:
        messages.error(request, "موجودی حساب‌های staff قابل تغییر از این بخش نیست.")
        return redirect("order:staff_user_detail", user_id=target.pk)

    raw = (request.POST.get("balance") or "").strip()
    note = (request.POST.get("note") or "").strip()
    digits = raw.replace(",", "").replace("٬", "").replace(" ", "").strip()
    errors: list[str] = []

    if not digits.isdigit():
        errors.append("موجودی باید عدد صحیح به ریال باشد.")
    else:
        new_balance = int(digits)
        if new_balance < 0:
            errors.append("موجودی نمی‌تواند منفی باشد.")

    if errors:
        return render(
            request,
            "order/staff/user_detail.html",
            _user_detail_context(request, target, balance_errors=errors),
        )

    new_balance = int(digits)
    with transaction.atomic():
        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=target)
        old = int(wallet.balance)
        wallet.balance = new_balance
        wallet.save(update_fields=["balance", "updated_at"])
        log_admin_action(
            actor=request.user,
            target_user=target,
            action=AdminActionLog.ACTION_SET_BALANCE,
            detail=note or "تغییر دستی موجودی نقدی (ریال)",
            old_value=str(old),
            new_value=str(new_balance),
        )

    messages.success(
        request,
        f"موجودی {target.mobile} از {old:,} به {new_balance:,} ریال تغییر کرد.",
    )
    return redirect("order:staff_user_detail", user_id=target.pk)


@staff_panel_required
@require_POST
def staff_user_request_balance(request, user_id: int):
    """ادمین: درخواست تغییر موجودی + قفل حساب تا رسیدگی صاحب گالری."""
    target = get_object_or_404(User, pk=user_id)
    if not is_panel_admin(request.user):
        messages.error(request, "این بخش برای ادمین عملیاتی است.")
        return redirect("order:staff_user_detail", user_id=target.pk)
    if target.is_staff:
        messages.error(request, "برای حساب staff درخواست موجودی ثبت نمی‌شود.")
        return redirect("order:staff_user_detail", user_id=target.pk)

    raw = (request.POST.get("proposed_balance") or "").strip()
    reason = (request.POST.get("reason") or "").strip()
    digits = raw.replace(",", "").replace("٬", "").replace(" ", "").strip()
    errors: list[str] = []

    if not reason:
        errors.append("دلیل درخواست برای صاحب گالری الزامی است.")
    if not digits.isdigit():
        errors.append("موجودی پیشنهادی باید عدد صحیح به ریال باشد.")
    else:
        if int(digits) < 0:
            errors.append("موجودی نمی‌تواند منفی باشد.")

    if errors:
        return render(
            request,
            "order/staff/user_detail.html",
            _user_detail_context(request, target, request_errors=errors),
        )

    wallet, _ = Wallet.objects.get_or_create(user=target)
    proposed = int(digits)
    msg_user = (
        "حساب شما به‌دلیل بررسی موجودی موقتاً محدود شده است. "
        "امکان انجام تراکنش تا پایان بررسی وجود ندارد."
    )
    msg_owner = reason

    with transaction.atomic():
        BalanceChangeRequest.objects.create(
            user=target,
            requested_by=request.user,
            current_balance=int(wallet.balance),
            proposed_balance=proposed,
            reason=reason,
            status=BalanceChangeRequest.STATUS_PENDING,
        )
        _lock_user(target, request.user, msg_user, msg_owner)
        log_admin_action(
            actor=request.user,
            target_user=target,
            action=AdminActionLog.ACTION_REQUEST_BALANCE,
            detail=f"{msg_owner}\n────────\n{msg_user}",
            old_value=str(int(wallet.balance)),
            new_value=str(proposed),
        )
        log_admin_action(
            actor=request.user,
            target_user=target,
            action=AdminActionLog.ACTION_LOCK_ACCOUNT,
            detail=f"{msg_owner}\n────────\n{msg_user}",
            old_value="unlocked",
            new_value="locked",
        )

    messages.success(
        request,
        "درخواست ثبت شد و حساب کاربر تا رسیدگی صاحب گالری قفل شد.",
    )
    return redirect("order:staff_user_detail", user_id=target.pk)


@staff_panel_required
@require_POST
def staff_user_lock(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    actor = request.user
    if target.is_staff:
        messages.error(request, "حساب ادمین/صاحب را نمی‌توان از اینجا قفل کرد.")
        return redirect("order:staff_user_detail", user_id=target.pk)
    if target.pk == actor.pk:
        messages.error(request, "نمی‌توانید حساب خود را قفل کنید.")
        return redirect("order:staff_user_detail", user_id=target.pk)

    msg_user = (request.POST.get("lock_message_user") or "").strip()
    msg_owner = (request.POST.get("lock_message_owner") or "").strip()
    errors: list[str] = []
    if not msg_user:
        errors.append("پیام برای کاربر عادی الزامی است.")
    if not msg_owner:
        errors.append("توضیح برای صاحب گالری الزامی است.")

    if errors:
        return render(
            request,
            "order/staff/user_detail.html",
            _user_detail_context(request, target, lock_errors=errors),
        )

    _lock_user(target, actor, msg_user, msg_owner)
    log_admin_action(
        actor=actor,
        target_user=target,
        action=AdminActionLog.ACTION_LOCK_ACCOUNT,
        detail=f"{msg_owner}\n────────\n{msg_user}",
        old_value="unlocked",
        new_value="locked",
    )
    messages.success(request, f"حساب {target.mobile} قفل شد.")
    return redirect("order:staff_user_detail", user_id=target.pk)


@staff_panel_required
@require_POST
def staff_user_unlock(request, user_id: int):
    target = get_object_or_404(User, pk=user_id)
    target.account_locked = False
    target.lock_message_user = ""
    target.lock_message_owner = ""
    target.locked_at = None
    target.locked_by = None
    target.save(
        update_fields=[
            "account_locked",
            "lock_message_user",
            "lock_message_owner",
            "locked_at",
            "locked_by",
        ]
    )
    log_admin_action(
        actor=request.user,
        target_user=target,
        action=AdminActionLog.ACTION_UNLOCK_ACCOUNT,
        detail="باز کردن قفل حساب",
        old_value="locked",
        new_value="unlocked",
    )
    messages.success(request, f"قفل حساب {target.mobile} باز شد.")
    return redirect("order:staff_user_detail", user_id=target.pk)
