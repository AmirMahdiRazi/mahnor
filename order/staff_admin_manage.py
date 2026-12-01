"""مدیریت ادمین‌ها و تأیید درخواست موجودی — فقط صاحب گالری."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from accounts.admin_action_model import AdminActionLog
from accounts.admin_log import log_admin_action
from accounts.forms import normalize_iran_mobile, validate_iranian_national_id
from accounts.jalali import format_jalali_datetime, format_number
from accounts.models import User, Wallet
from accounts.permissions import is_gallery_owner, owner_required
from accounts.staff_models import BalanceChangeRequest


@owner_required
def staff_admin_list(request):
    q = (request.GET.get("q") or "").strip()
    qs = User.objects.filter(is_staff=True, is_superuser=False).order_by("-date_joined")
    if q:
        qs = qs.filter(
            Q(mobile__startswith=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(national_id__startswith=q)
        )
    rows = [
        {
            "obj": u,
            "joined": format_jalali_datetime(u.date_joined),
            "active": u.is_active,
        }
        for u in qs[:100]
    ]
    return render(
        request,
        "order/staff/admin_list.html",
        {"rows": rows, "q": q},
    )


@owner_required
@require_http_methods(["GET", "POST"])
def staff_admin_create(request):
    errors: dict[str, str] = {}
    data = {
        "mobile": "",
        "first_name": "",
        "last_name": "",
        "national_id": "",
        "birth_date": "",
    }

    if request.method == "POST":
        data = {
            "mobile": (request.POST.get("mobile") or "").strip(),
            "first_name": (request.POST.get("first_name") or "").strip(),
            "last_name": (request.POST.get("last_name") or "").strip(),
            "national_id": (request.POST.get("national_id") or "").strip(),
            "birth_date": (request.POST.get("birth_date") or "").strip(),
        }
        password = (request.POST.get("password") or "").strip()
        password2 = (request.POST.get("password2") or "").strip()

        try:
            data["mobile"] = normalize_iran_mobile(data["mobile"])
        except Exception as exc:
            errors["mobile"] = str(exc)

        if not data["first_name"]:
            errors["first_name"] = "نام را وارد کنید."
        if not data["last_name"]:
            errors["last_name"] = "نام خانوادگی را وارد کنید."

        try:
            data["national_id"] = validate_iranian_national_id(data["national_id"])
        except Exception as exc:
            errors["national_id"] = str(exc)

        if not password:
            errors["password"] = "رمز عبور را وارد کنید."
        elif password != password2:
            errors["password2"] = "تکرار رمز یکسان نیست."

        if data["mobile"] and User.objects.filter(mobile=data["mobile"]).exists():
            errors["mobile"] = "این موبایل قبلاً ثبت شده."
        if data.get("national_id") and User.objects.filter(
            national_id=data["national_id"]
        ).exists():
            errors["national_id"] = "این کد ملی قبلاً ثبت شده."

        if not errors:
            user = User(
                mobile=data["mobile"],
                first_name=data["first_name"],
                last_name=data["last_name"],
                national_id=data["national_id"] or None,
                birth_date=data["birth_date"] or None,
                is_staff=True,
                is_superuser=False,
                is_active=True,
            )
            try:
                validate_password(password, user)
            except ValidationError as exc:
                errors["password"] = " ".join(exc.messages)

            if not errors:
                user.set_password(password)
                user.save()
                log_admin_action(
                    actor=request.user,
                    target_user=user,
                    action=AdminActionLog.ACTION_CREATE_ADMIN,
                    detail="ساخت ادمین پنل",
                    old_value="",
                    new_value=user.mobile,
                )
                messages.success(request, f"ادمین {user.mobile} ساخته شد.")
                return redirect("order:staff_admin_list")

    return render(
        request,
        "order/staff/admin_create.html",
        {"data": data, "errors": errors},
    )


@owner_required
@require_POST
def staff_admin_toggle_active(request, user_id: int):
    target = get_object_or_404(User, pk=user_id, is_staff=True, is_superuser=False)
    target.is_active = not target.is_active
    target.save(update_fields=["is_active"])
    log_admin_action(
        actor=request.user,
        target_user=target,
        action=AdminActionLog.ACTION_DEACTIVATE_ADMIN
        if not target.is_active
        else AdminActionLog.ACTION_OTHER,
        detail="فعال" if target.is_active else "غیرفعال",
        old_value=str(not target.is_active),
        new_value=str(target.is_active),
    )
    messages.success(
        request,
        f"ادمین {target.mobile} {'فعال' if target.is_active else 'غیرفعال'} شد.",
    )
    return redirect("order:staff_admin_list")


@owner_required
def staff_balance_requests(request):
    tab = request.GET.get("tab", "pending")
    qs = BalanceChangeRequest.objects.select_related("user", "requested_by").order_by(
        "-created_at"
    )
    if tab == "reviewed":
        qs = qs.exclude(status=BalanceChangeRequest.STATUS_PENDING)
    else:
        tab = "pending"
        qs = qs.filter(status=BalanceChangeRequest.STATUS_PENDING)

    rows = []
    for r in qs[:100]:
        rows.append(
            {
                "obj": r,
                "current_display": format_number(r.current_balance),
                "proposed_display": format_number(r.proposed_balance),
                "created_display": format_jalali_datetime(r.created_at),
            }
        )
    return render(
        request,
        "order/staff/balance_requests.html",
        {"rows": rows, "tab": tab},
    )


@owner_required
@require_POST
def staff_balance_request_approve(request, req_id: int):
    req = get_object_or_404(BalanceChangeRequest, pk=req_id)
    if req.status != BalanceChangeRequest.STATUS_PENDING:
        messages.error(request, "این درخواست قبلاً بررسی شده.")
        return redirect("order:staff_balance_requests")

    note = (request.POST.get("owner_note") or "").strip()
    with transaction.atomic():
        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=req.user)
        old = int(wallet.balance)
        new = int(req.proposed_balance)
        wallet.balance = new
        wallet.save(update_fields=["balance", "updated_at"])
        req.status = BalanceChangeRequest.STATUS_APPROVED
        req.owner_note = note
        req.reviewed_by = request.user
        req.reviewed_at = timezone.now()
        req.save()
        log_admin_action(
            actor=request.user,
            target_user=req.user,
            action=AdminActionLog.ACTION_SET_BALANCE,
            detail=note or f"تأیید درخواست ادمین: {req.reason}",
            old_value=str(old),
            new_value=str(new),
        )
    messages.success(request, "موجودی اعمال شد.")
    return redirect("order:staff_balance_requests")


@owner_required
@require_POST
def staff_balance_request_reject(request, req_id: int):
    req = get_object_or_404(BalanceChangeRequest, pk=req_id)
    if req.status != BalanceChangeRequest.STATUS_PENDING:
        messages.error(request, "این درخواست قبلاً بررسی شده.")
        return redirect("order:staff_balance_requests")
    note = (request.POST.get("owner_note") or "").strip()
    req.status = BalanceChangeRequest.STATUS_REJECTED
    req.owner_note = note
    req.reviewed_by = request.user
    req.reviewed_at = timezone.now()
    req.save()
    messages.success(request, "درخواست رد شد.")
    return redirect("order:staff_balance_requests")
