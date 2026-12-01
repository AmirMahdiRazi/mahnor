"""مدیریت ادمین‌ها و تأیید درخواست موجودی — فقط صاحب گالری."""
from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from accounts.admin_action_model import AdminActionLog
from accounts.admin_log import log_admin_action
from accounts.forms import normalize_digits, normalize_iran_mobile
from accounts.jalali import format_jalali_datetime, format_number, gregorian_to_jalali
from accounts.models import User, Wallet
from accounts.permissions import owner_required
from accounts.staff_models import BalanceChangeRequest


def _err_text(exc) -> str:
    if hasattr(exc, "messages") and exc.messages:
        return " ".join(str(m) for m in exc.messages)
    return str(exc)


def _normalize_national_id_10(raw: str) -> str:
    digits = "".join(ch for ch in normalize_digits(raw or "") if ch.isdigit())
    if len(digits) != 10:
        raise ValidationError("کد ملی باید دقیقاً ۱۰ رقم باشد.")
    return digits


def _is_jalali_leap(jy: int) -> bool:
    return (jy % 33) in (1, 5, 9, 13, 17, 22, 26, 30)


def _max_day_jalali(jy: int, jm: int) -> int:
    if 1 <= jm <= 6:
        return 31
    if 7 <= jm <= 11:
        return 30
    if jm == 12:
        return 30 if _is_jalali_leap(jy) else 29
    return 0


def _current_jalali_ymd() -> tuple[int, int, int]:
    now = timezone.localtime(timezone.now()).date()
    return gregorian_to_jalali(now)


def _parse_birth_parts(y_raw, m_raw, d_raw, errors: dict) -> str | None:
    y_raw = normalize_digits(str(y_raw or "")).strip()
    m_raw = normalize_digits(str(m_raw or "")).strip()
    d_raw = normalize_digits(str(d_raw or "")).strip()
    if not (y_raw or m_raw or d_raw):
        return None
    if not (y_raw and m_raw and d_raw):
        errors["birth_date"] = "روز، ماه و سال را کامل وارد کنید."
        return None
    if not (y_raw.isdigit() and m_raw.isdigit() and d_raw.isdigit()):
        errors["birth_date"] = "روز، ماه و سال باید عددی باشند."
        return None
    jy, jm, jd = int(y_raw), int(m_raw), int(d_raw)
    cy, cm, cd = _current_jalali_ymd()
    if jy < 1300:
        errors["birth_year"] = "سال تولد خیلی قدیمی است."
    if jy > cy:
        errors["birth_year"] = f"سال تولد نمی‌تواند بعد از {cy} باشد."
    if not (1 <= jm <= 12):
        errors["birth_month"] = "ماه باید بین ۱ تا ۱۲ باشد."
    max_d = _max_day_jalali(jy, jm) if 1 <= jm <= 12 else 31
    if not (1 <= jd <= max_d):
        errors["birth_day"] = (
            f"روز این ماه باید بین ۱ تا {max_d} باشد." if max_d else "روز معتبر نیست."
        )
    if errors:
        return None
    if (jy, jm, jd) > (cy, cm, cd):
        errors["birth_date"] = "تاریخ تولد نمی‌تواند در آینده باشد."
        return None
    return f"{jy:04d}/{jm:02d}/{jd:02d}"


def _unlock_user(user: User, actor):
    if not user.account_locked:
        return
    user.account_locked = False
    user.lock_message_user = ""
    user.lock_message_owner = ""
    user.locked_at = None
    user.locked_by = None
    user.save(
        update_fields=[
            "account_locked",
            "lock_message_user",
            "lock_message_owner",
            "locked_at",
            "locked_by",
        ]
    )
    log_admin_action(
        actor=actor,
        target_user=user,
        action=AdminActionLog.ACTION_UNLOCK_ACCOUNT,
        detail="باز شدن قفل پس از بررسی درخواست موجودی",
        old_value="locked",
        new_value="unlocked",
    )


def _balance_request_counts() -> dict:
    row = BalanceChangeRequest.objects.aggregate(
        pending=Count("id", filter=Q(status=BalanceChangeRequest.STATUS_PENDING)),
        reviewed=Count("id", filter=~Q(status=BalanceChangeRequest.STATUS_PENDING)),
    )
    return {"pending": row["pending"] or 0, "reviewed": row["reviewed"] or 0}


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
        {"rows": rows, "q": q, "owner_section": "admins"},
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
        "birth_year": "",
        "birth_month": "",
        "birth_day": "",
    }

    if request.method == "POST":
        data = {
            "mobile": (request.POST.get("mobile") or "").strip(),
            "first_name": (request.POST.get("first_name") or "").strip(),
            "last_name": (request.POST.get("last_name") or "").strip(),
            "national_id": (request.POST.get("national_id") or "").strip(),
            "birth_year": (request.POST.get("birth_year") or "").strip(),
            "birth_month": (request.POST.get("birth_month") or "").strip(),
            "birth_day": (request.POST.get("birth_day") or "").strip(),
        }
        password = (request.POST.get("password") or "").strip()
        password2 = (request.POST.get("password2") or "").strip()

        try:
            data["mobile"] = normalize_iran_mobile(data["mobile"])
        except Exception as exc:
            errors["mobile"] = _err_text(exc)

        if not data["first_name"]:
            errors["first_name"] = "نام را وارد کنید."
        if not data["last_name"]:
            errors["last_name"] = "نام خانوادگی را وارد کنید."

        try:
            data["national_id"] = _normalize_national_id_10(data["national_id"])
        except ValidationError as exc:
            errors["national_id"] = _err_text(exc)

        birth_date = _parse_birth_parts(
            data["birth_year"], data["birth_month"], data["birth_day"], errors
        )

        if not password:
            errors["password"] = "رمز عبور را وارد کنید."
        elif password != password2:
            errors["password2"] = "تکرار رمز یکسان نیست."

        if data["mobile"] and not errors.get("mobile"):
            if User.objects.filter(mobile=data["mobile"]).exists():
                errors["mobile"] = "این موبایل قبلاً ثبت شده."
        if data.get("national_id") and not errors.get("national_id"):
            if User.objects.filter(national_id=data["national_id"]).exists():
                errors["national_id"] = "این کد ملی قبلاً ثبت شده."

        if not errors:
            user = User(
                mobile=data["mobile"],
                first_name=data["first_name"],
                last_name=data["last_name"],
                national_id=data["national_id"] or None,
                birth_date=birth_date,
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
        {"data": data, "errors": errors, "owner_section": "admins"},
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
    counts = _balance_request_counts()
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
        {
            "rows": rows,
            "tab": tab,
            "counts": counts,
            "owner_section": "balance_requests",
        },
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
        _unlock_user(req.user, request.user)
    messages.success(request, "موجودی اعمال شد و قفل حساب باز شد.")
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
    _unlock_user(req.user, request.user)
    messages.success(request, "درخواست رد شد و قفل حساب باز شد.")
    return redirect("order:staff_balance_requests")
